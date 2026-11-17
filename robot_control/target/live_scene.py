"""What a v2 trial needs from the scene, read once from the first pictures of the trial.

- The empty cell of each camera: pictures taken at the start of the session with no piece on the mat
  (`so101 vide`, robot_control_data/vide/<view>.png). The cameras must not move afterwards.
- The target: the piece of the colour the instruction names, seen from above (the only piece for "Trash the defective
  piece"); its target posture through the translator ĝ.
- What to erase: the other pieces further than a few millimetres from the target, in the three views, with the same
  code as the training copies (masked_dataset.regions_for). The side cameras' pose is fitted on the markers first.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from robot_control.target.masked_dataset import SIDE_VIEWS, fit_side_camera, regions_for
from robot_control.target.masking import BOX_MAX_SHARE, away_from_arm, bounding_box, erasable, erase, erase_in_box, pieces_in_top_view

PROJECT = Path(__file__).resolve().parents[2]
EMPTY_DIR = PROJECT / "robot_control_data" / "vide"
TARGET_MATCH_M = 0.03


@dataclass
class LiveScene:
    target_xy: np.ndarray
    target_posture: np.ndarray
    regions: dict
    firsts: dict
    empties: dict
    pieces: int
    erased: int

    def __post_init__(self):
        # The box of each region is found once per scene, not at every prediction.
        self.boxes = {}
        for view, region in self.regions.items():
            box = bounding_box(region) if region is not None else None
            if box is not None and (box[1] - box[0]) * (box[3] - box[2]) <= BOX_MAX_SHARE * region.size:
                self.boxes[view] = box

    def erase(self, view: str, image: np.ndarray) -> np.ndarray:
        region = self.regions.get(view)
        if region is None or not region.any():
            return image
        box = self.boxes.get(view)
        if box is not None and image.shape[:2] == region.shape:
            return erase_in_box(image, region, self.firsts[view], self.empties[view], box)
        return erase(image, region, self.firsts[view], self.empties[view])


MIN_COLOUR_SHARE = 0.2


def colour_share(piece, image_bgr: np.ndarray, colour) -> float:
    """Share of the piece's pixels (from above) inside the colour range(s) of the instruction."""
    hsv = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2HSV)
    inside = np.zeros(hsv.shape[:2], np.uint8)
    cv2.fillPoly(inside, [np.round(piece.outline_px).astype(np.int32)], 1)
    ranges = colour if isinstance(colour, list) else [colour]
    match = np.zeros(hsv.shape[:2], np.uint8)
    for low, high in ranges:
        match |= cv2.inRange(hsv, low, high)
    count = int(inside.sum())
    return float((match.astype(bool) & inside.astype(bool)).sum()) / count if count else 0.0


def load_empty_cells(folder: Path = EMPTY_DIR) -> dict[str, np.ndarray]:
    cells = {}
    for path in Path(folder).glob("*.png"):
        cells[path.stem] = cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB)
    return cells


def read_scene(firsts: dict, empties: dict, task: str, translator, cameras: dict, layout: dict, top_view_bgr,
               base_xy, tip_xy, colour_of, find_colour, target_xy=None, refit_side: bool = True) -> LiveScene:
    """`find_colour(image_bgr, camera, colour) -> xy or None` (twin.grasps.piece_position); `colour_of(task)`."""
    top = cameras["dessus"]
    pieces = pieces_in_top_view(firsts["dessus"], empties["dessus"], top) if "dessus" in empties else []
    pieces = away_from_arm(pieces, base_xy, tip_xy)
    colour = colour_of(task)
    if target_xy is not None:
        pass                                    # the automatic mode already knows which piece it wants
    elif colour is not None:
        image_bgr = cv2.cvtColor(firsts["dessus"], cv2.COLOR_RGB2BGR)
        best = max(pieces, key=lambda p: colour_share(p, image_bgr, colour), default=None)
        if best is not None and colour_share(best, image_bgr, colour) >= MIN_COLOUR_SHARE:
            target_xy = best.centre_m           # the piece found against the empty cell whose colour fits best
        else:
            target_xy = find_colour(image_bgr, top, colour)
    elif len(pieces) == 1:
        target_xy = pieces[0].centre_m
    if target_xy is None:
        raise LookupError("Pièce cible introuvable dans la vue du dessus : vérifiez la pièce et la consigne.")
    target_xy = np.asarray(target_xy, float)[:2]
    if not translator.covers(target_xy):
        raise LookupError(f"Pièce en ({target_xy[0]:.3f} ; {target_xy[1]:.3f}) m, hors de la zone apprise par le traducteur "
                          f"{np.round(translator.area, 3).tolist()} : rapprochez-la de la zone de prise.")
    near = [p for p in pieces if np.linalg.norm(p.centre_m - target_xy) <= TARGET_MATCH_M]
    keep = [min(near, key=lambda p: np.linalg.norm(p.centre_m - target_xy))] if near else []
    # Same rule as the training copies (masking.erasable): far from the target by more than 8 px from above. The
    # pieces are all still in place at the first picture, so the "still there at the end" test passes for each of them.
    erase_these = erasable(pieces, keep, firsts["dessus"], empties["dessus"]) if keep else []
    fitted = dict(cameras)
    for view in SIDE_VIEWS if refit_side else ():
        if view in firsts and view in fitted:
            fitted[view], _ = fit_side_camera(firsts[view], fitted[view], layout, top_view_bgr)
    views = [v for v in firsts if v in empties]
    regions = regions_for(views, firsts, empties, fitted, erase_these, keep) if erase_these else {}
    return LiveScene(target_xy, translator.predict(target_xy)[0], regions, firsts, empties, len(pieces), len(erase_these))


def capture_empty_cells(cameras: dict[str, int], folder: Path = EMPTY_DIR, frames: int = 15, open_camera=None) -> dict[str, Path]:
    """Pictures of the empty cell, one per camera (median of a few frames, so that noise and flicker go): taken at the
    start of the session, with no piece on the mat and the arm at rest. Nothing moves the arm."""
    if open_camera is None:
        from robot_control.hardware.cameras import open_camera
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    written = {}
    for name, index in cameras.items():
        capture = open_camera(index)
        images = []
        for _ in range(frames + 5):
            ok, image = capture.read()
            if ok:
                images.append(image)
        capture.release()
        if len(images) < 5:
            raise RuntimeError(f"Caméra {name} (index {index}) : pas d'image.")
        path = folder / f"{name}.png"
        cv2.imwrite(str(path), np.median(np.stack(images[5:]), 0).astype(np.uint8))
        written[name] = path
    return written
