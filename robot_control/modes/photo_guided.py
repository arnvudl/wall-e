"""Guided photos to tune the piece conformity: the program says what to put on which of the 9 cases of the feed zone,
one key takes the photo and moves on. Photos go to photos/guide/<series>/case<k>_<time>_<camera>.jpg.

Two guided sets: the four conform pieces (4 series x 9 cases) and the defects (bigger, smaller, another colour: 3 series x 9
cases, a series that is not possible can be skipped). Several pieces at once: `so101 photo --scene`.
The text drawn in the window has no accents: OpenCV's fonts do not draw them.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import numpy as np

from robot_control import config
from robot_control.modes.photo import TILE_WIDTH, build_mosaic
from robot_control.target.conformity import PIECE_TOP_Z

GRID = 3
# The white square of the feed zone seen from the top camera (inner edges x 0.035-0.184, y -0.245 to -0.092), 1 cm inside.
FEED_SQUARE_M = ((0.045, 0.175), (-0.235, -0.102))


@dataclass(frozen=True)
class Series:
    key: str
    title: str        # drawn in the window (no accents)
    what: str         # what to put on the case (French, printed in the terminal)


CONFORMES = [
    Series("conforme_etoile", "ETOILE VERTE conforme", "l'étoile verte"),
    Series("conforme_triangle", "TRIANGLE ROUGE conforme", "le triangle rouge"),
    Series("conforme_hexagone", "HEXAGONE JAUNE conforme", "l'hexagone jaune"),
    Series("conforme_cercle", "CERCLE ORANGE conforme", "le cercle orange"),
]
DEFAUTS = [
    Series("defaut_plus_grand", "PIECE PLUS GRANDE (non conforme)", "une pièce plus grande que la normale"),
    Series("defaut_plus_petit", "PIECE PLUS PETITE (non conforme)", "une pièce plus petite que la normale"),
    Series("defaut_autre_couleur", "PIECE D'UNE AUTRE COULEUR (non conforme)", "une pièce d'une autre couleur"),
]
ETOILE = CONFORMES[:1]       # the model recognises everything well except the green star: only it needs photos
SETS = {"etoile": ETOILE, "conformes": CONFORMES, "defauts": DEFAUTS}


def case_bounds(index: int, area=FEED_SQUARE_M, grid: int = GRID) -> tuple[tuple[float, float], tuple[float, float]]:
    """The x and y range (m, ArUco-0 frame) of case `index` (0-based, row by row) of the grid over the feed zone."""
    row, column = divmod(index, grid)
    (x0, x1), (y0, y1) = area
    xs = np.linspace(x0, x1, grid + 1)
    ys = np.linspace(y0, y1, grid + 1)
    return (float(xs[row]), float(xs[row + 1])), (float(ys[column]), float(ys[column + 1]))


def case_centre(index: int, area=FEED_SQUARE_M, grid: int = GRID) -> tuple[float, float]:
    (x0, x1), (y0, y1) = case_bounds(index, area, grid)
    return (x0 + x1) / 2, (y0 + y1) / 2


class Guide:
    """Where we are in the list: series after series, 9 cases each."""

    def __init__(self, series: list[Series], cases: int = GRID * GRID):
        self.series, self.cases = series, cases
        self.series_index = 0
        self.case = 0
        self.taken = {s.key: 0 for s in series}

    @property
    def done(self) -> bool:
        return self.series_index >= len(self.series)

    @property
    def current(self) -> Series:
        return self.series[self.series_index]

    def photo_taken(self) -> None:
        self.taken[self.current.key] += 1
        self.next_case()

    def next_case(self) -> None:
        self.case += 1
        if self.case >= self.cases:
            self.skip_series()

    def previous_case(self) -> None:
        if self.case > 0:
            self.case -= 1
        elif self.series_index > 0:
            self.series_index -= 1
            self.case = self.cases - 1

    def skip_series(self) -> None:
        self.series_index += 1
        self.case = 0

    def line(self) -> str:
        if self.done:
            return "TERMINE"
        return (f"{self.current.title} - case {self.case + 1}/{self.cases} - serie {self.series_index + 1}/{len(self.series)}"
                f" - {self.taken[self.current.key]} photos")


def guide_paths(base: Path, series: Series, case: int, stamp: str, camera_names: list[str]) -> dict[str, Path]:
    return {name: base / "guide" / series.key / f"case{case + 1}_{stamp}_{name}.jpg" for name in camera_names}


def draw_grid(mosaic: np.ndarray, names: list[str], top_camera, case: int, frame_size: tuple[int, int],
              tile_width: int = TILE_WIDTH) -> np.ndarray:
    """Draw the 9 cases on the top camera's tile of the mosaic and fill the current one."""
    import cv2

    if top_camera is None or "dessus" not in names:
        return mosaic
    width, height = frame_size
    scale = tile_width / width
    offset = names.index("dessus") * tile_width
    overlay = mosaic.copy()
    for index in range(GRID * GRID):
        (x0, x1), (y0, y1) = case_bounds(index)
        corners = np.array([[x0, y0, PIECE_TOP_Z], [x0, y1, PIECE_TOP_Z], [x1, y1, PIECE_TOP_Z], [x1, y0, PIECE_TOP_Z]])
        pixels = top_camera.project(corners) * scale + [offset, 0]
        polygon = np.round(pixels).astype(np.int32)
        if index == case:
            cv2.fillPoly(overlay, [polygon], (0, 255, 0))
        cv2.polylines(mosaic, [polygon], True, (255, 255, 255), 1)
        centre = polygon.mean(0).astype(int)
        cv2.putText(mosaic, str(index + 1), (int(centre[0]) - 6, int(centre[1]) + 6), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                    (255, 255, 255), 2)
    return cv2.addWeighted(overlay, 0.25, mosaic, 0.75, 0)


def run_guided(cameras: dict[str, int], base: Path, series: list[Series], top_camera=None,
               width: int = config.CAMERA_WIDTH, height: int = config.CAMERA_HEIGHT) -> int:
    import cv2

    from robot_control.hardware.cameras import open_cameras_checked

    print("Ouverture des caméras :")
    captures = open_cameras_checked(cameras, width, height)
    if not any(capture.isOpened() for capture in captures.values()):
        print("Aucune caméra ne s'ouvre : vérifiez les câbles et refaites la configuration des caméras.")
        return 1
    guide = Guide(series)
    print("\nPhotos guidées. Dans la fenêtre :\n"
          "  ESPACE  photographier la pièce posée sur la case verte, puis case suivante\n"
          "  n       passer cette case sans photo      b  revenir à la case d'avant\n"
          "  s       passer toute la série (pièce introuvable)      q  quitter\n")
    announced = None
    try:
        while not guide.done:
            if announced != guide.series_index:
                announced = guide.series_index
                print(f"Série {guide.series_index + 1}/{len(series)} : posez {guide.current.what}, une case après l'autre (case verte).")
            frames = {}
            for name, capture in captures.items():
                ok, frame = capture.read() if capture.isOpened() else (False, None)
                frames[name] = frame if ok else None
            mosaic = build_mosaic(frames)
            names = list(frames)
            first = next((f for f in frames.values() if f is not None), None)
            if first is not None:
                mosaic = draw_grid(mosaic, names, top_camera, guide.case, (first.shape[1], first.shape[0]))
            cv2.putText(mosaic, guide.line(), (8, mosaic.shape[0] - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 200, 255), 2)
            cv2.imshow("Photos guidees", mosaic)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27) or cv2.getWindowProperty("Photos guidees", cv2.WND_PROP_VISIBLE) < 1:
                break
            if key == ord(" "):
                stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
                paths = guide_paths(base, guide.current, guide.case, stamp, names)
                for name, frame in frames.items():
                    if frame is not None:
                        paths[name].parent.mkdir(parents=True, exist_ok=True)
                        cv2.imwrite(str(paths[name]), frame)
                guide.photo_taken()
            elif key == ord("n"):
                guide.next_case()
            elif key == ord("b"):
                guide.previous_case()
            elif key == ord("s"):
                guide.skip_series()
    finally:
        for capture in captures.values():
            capture.release()
        cv2.destroyAllWindows()
    total = sum(guide.taken.values())
    print(f"\nPhotos prises : {total}, dans {base / 'guide'}.")
    for s in series:
        print(f"  {s.key} : {guide.taken[s.key]}")
    return 0
