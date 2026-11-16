"""The `photo` mode: live view of all cameras at once, one key press saves one
photo per camera into a folder named after the piece (e.g. photos/triangle_bon).

Not exercised against real cameras yet — see docs/v1.md.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import numpy as np

from robot_control import config

# The four conform pieces are etoile (green), triangle (red), hexagone (yellow), cercle (orange). A defect is told apart
# by what is wrong with it: smaller, bigger, another colour, a longer or a shorter edge.
SHAPES = ["etoile", "triangle", "hexagone", "cercle"]
STATES = ["conforme", "plus_petit", "plus_grand", "autre_couleur", "bord_plus_long", "bord_plus_court"]
TILE_WIDTH = 480


def photo_paths(base: Path, shape: str, state: str, timestamp: str, camera_names: list[str]) -> dict[str, Path]:
    folder = base / f"{shape}_{state}"
    return {name: folder / f"{timestamp}_{name}.jpg" for name in camera_names}


def scene_paths(base: Path, timestamp: str, camera_names: list[str]) -> dict[str, Path]:
    """Photos with several pieces at once: no label folder, boxes are drawn later."""
    return {name: base / "scene" / f"{timestamp}_{name}.jpg" for name in camera_names}


def next_value(values: list[str], current: str) -> str:
    return values[(values.index(current) + 1) % len(values)]


def build_mosaic(frames: dict[str, np.ndarray | None], tile_width: int = TILE_WIDTH) -> np.ndarray:
    """Put every camera frame side by side, scaled to the same width. A camera
    without a frame shows as a black tile."""
    import cv2

    tile_height = 0
    for frame in frames.values():
        if frame is not None:
            tile_height = int(frame.shape[0] * tile_width / frame.shape[1])
            break
    tile_height = tile_height or tile_width * 3 // 4

    tiles = []
    for name, frame in frames.items():
        if frame is None:
            tile = np.zeros((tile_height, tile_width, 3), dtype=np.uint8)
        else:
            tile = cv2.resize(frame, (tile_width, tile_height))
        cv2.putText(tile, name, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        tiles.append(tile)
    return np.hstack(tiles)


def count_photos(base: Path, shape: str, state: str) -> int:
    folder = base / f"{shape}_{state}"
    return len(list(folder.glob("*_*.jpg"))) if folder.exists() else 0


def run_photo(cameras: dict[str, int], base: Path, width: int = config.CAMERA_WIDTH, height: int = config.CAMERA_HEIGHT, initial_state: str = "conforme",
              scene_mode: bool = False) -> int:
    import cv2

    from robot_control.hardware.cameras import open_camera

    captures = {}
    for name, index in cameras.items():
        captures[name] = open_camera(index, width, height)
    if not any(capture.isOpened() for capture in captures.values()):
        print("Aucune caméra ne s'ouvre : vérifiez les câbles et refaites la configuration des caméras.")
        return 1

    shape, state = SHAPES[0], (initial_state if initial_state in STATES else STATES[0])
    scene = scene_mode
    print(
        "\nMode photo — dans la fenêtre :\n"
        "  ESPACE  prendre une photo par caméra\n"
        "  m       basculer PIÈCE SEULE (rangée par forme/état) <-> SCÈNE (plusieurs pièces, à annoter)\n"
        "  f       forme suivante (étoile verte, triangle rouge, hexagone jaune, cercle orange)\n"
        "  e       état suivant (conforme, plus petit, plus grand, autre couleur, bord plus long, bord plus court)\n"
        "  q       quitter (Échap ou la croix de la fenêtre aussi)\n"
    )
    message = ""
    try:
        while True:
            frames = {}
            for name, capture in captures.items():
                ok, frame = capture.read() if capture.isOpened() else (False, None)
                frames[name] = frame if ok else None

            mosaic = build_mosaic(frames)
            if scene:
                label = f"SCENE (plusieurs pieces)  ({len(list((base / 'scene').glob('*.jpg')))} photos)  {message}"
            else:
                label = f"{shape} / {state}  ({count_photos(base, shape, state)} photos)  {message}"
            cv2.putText(mosaic, label, (8, mosaic.shape[0] - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 200, 255), 2)
            cv2.imshow("Mode photo", mosaic)

            key = cv2.waitKey(1) & 0xFF
            closed = cv2.getWindowProperty("Mode photo", cv2.WND_PROP_VISIBLE) < 1
            if key in (ord("q"), 27) or closed:
                break
            if key == ord("m"):
                scene = not scene
            elif key == ord("f"):
                shape = next_value(SHAPES, shape)
            elif key == ord("e"):
                state = next_value(STATES, state)
            elif key == ord(" "):
                stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
                if scene:
                    paths = scene_paths(base, stamp, list(frames))
                else:
                    paths = photo_paths(base, shape, state, stamp, list(frames))
                saved = 0
                for name, frame in frames.items():
                    if frame is None:
                        continue
                    paths[name].parent.mkdir(parents=True, exist_ok=True)
                    cv2.imwrite(str(paths[name]), frame)
                    saved += 1
                message = f"-> {saved} photo(s) enregistrée(s)"
    finally:
        for capture in captures.values():
            capture.release()
        cv2.destroyAllWindows()
    return 0
