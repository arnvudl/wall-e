"""Erasing pieces from the three views of a recorded episode (report, eq. 14, 20), from the dataset files alone.

- The empty cell, per camera: the per-pixel median of the episodes filmed without moving that camera (a block). The
  pieces are somewhere else in every episode, the arm rests at the same place: the median keeps the mat and the arm.
- The pieces, in the top view: what differs from the empty cell at the first frame, at the size of a piece.
- The same pieces in the side views: their outline seen from above, raised to the height of a piece, through the
  calibrated cameras (twin/calibration.py). No detector is needed for the side views.
- Erasing: inside a piece's region, the pixels that still look like the piece at the first frame become the empty
  cell; the pixels that changed (the arm passing over it) are kept. Nothing is drawn over the arm.

Read-only on the recordings: the erased pictures are new images.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

PIECE_HEIGHT_M = 0.0135
PIECE_AREA_PX = (120, 2500)        # a piece in the top view (640 x 360)
DIFFERENCE = 40                    # grey levels: a pixel unlike the empty cell
BLOCK_SHIFT_PX = 1.5               # a camera that moved more than this starts a new block
SAME_AS_PIECE = 30                 # grey levels: a pixel still showing the piece (not the arm over it)
MARGIN_PX = 3


def _grey(image: np.ndarray) -> np.ndarray:
    return cv2.GaussianBlur(cv2.cvtColor(image, cv2.COLOR_RGB2GRAY).astype(np.float32), (5, 5), 0)


def camera_shift(reference: np.ndarray, image: np.ndarray) -> float:
    """How far (pixels) the picture moved, by phase correlation: pieces and small changes barely count."""
    window = cv2.createHanningWindow(reference.shape[1::-1], cv2.CV_32F)
    (dx, dy), _ = cv2.phaseCorrelate(_grey(reference), _grey(image), window)
    return float(np.hypot(dx, dy))


def camera_blocks(first_frames: list[np.ndarray], threshold: float = BLOCK_SHIFT_PX) -> list[int]:
    """Block number of each episode for one camera: a new block when the camera moved since the block began."""
    blocks, start = [], None
    for frame in first_frames:
        if start is None or camera_shift(start, frame) > threshold:
            start = frame
            blocks.append(blocks[-1] + 1 if blocks else 0)
        else:
            blocks.append(blocks[-1])
    return blocks


def empty_cell(images: list[np.ndarray]) -> np.ndarray:
    return np.median(np.stack(images), axis=0).astype(np.uint8)


@dataclass
class Piece:
    outline_px: np.ndarray   # (N, 2) outline in the top view
    centre_m: np.ndarray     # (2,) on the mat, world frame


def pieces_in_top_view(frame: np.ndarray, empty: np.ndarray, top_camera, area=PIECE_AREA_PX,
                       difference: float = DIFFERENCE) -> list[Piece]:
    """The pieces lying on the mat at that frame (what differs from the empty cell, at the size of a piece)."""
    changed = (np.abs(frame.astype(np.int16) - empty.astype(np.int16)).max(2) > difference).astype(np.uint8)
    changed = cv2.morphologyEx(changed, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    changed = cv2.morphologyEx(changed, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    contours, _ = cv2.findContours(changed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    pieces = []
    for contour in contours:
        size = cv2.contourArea(contour)
        x, y, w, h = cv2.boundingRect(contour)
        if not area[0] < size < area[1] or max(w, h) > 2.5 * min(w, h):
            continue
        outline = contour.reshape(-1, 2).astype(float)
        centre = top_camera.backproject_to_plane(outline.mean(0)[None], z=PIECE_HEIGHT_M)[0, :2]
        pieces.append(Piece(outline, centre))
    return pieces


def piece_region(piece: Piece, top_camera, camera, shape: tuple[int, int], height: float = PIECE_HEIGHT_M,
                 margin: int = MARGIN_PX) -> np.ndarray:
    """Pixels of `camera` covered by the piece: its top outline (seen from above at its top face) and the same outline on
    the mat, projected, filled, slightly enlarged."""
    top = top_camera.backproject_to_plane(piece.outline_px, z=height)
    bottom = np.c_[top[:, :2], np.zeros(len(top))]
    pixels = camera.project(np.vstack([top, bottom]))
    mask = np.zeros(shape, np.uint8)
    hull = cv2.convexHull(np.round(pixels).astype(np.int32))
    cv2.fillConvexPoly(mask, hull, 1)
    if margin:
        mask = cv2.dilate(mask, np.ones((2 * margin + 1, 2 * margin + 1), np.uint8))
    return mask.astype(bool)


def erase(frame: np.ndarray, region: np.ndarray, piece_look: np.ndarray, empty: np.ndarray,
          same: float = SAME_AS_PIECE) -> np.ndarray:
    """Inside `region`, the pixels that still look as at the first frame (`piece_look`) become the empty cell."""
    unchanged = np.abs(frame.astype(np.int16) - piece_look.astype(np.int16)).max(2) <= same
    out = frame.copy()
    replace = region & unchanged
    out[replace] = empty[replace]
    return out


def away_from_arm(pieces: list[Piece], base_xy, tip_xy, clearance: float = 0.04) -> list[Piece]:
    """Leave out what lies along the arm seen from above (from its foot to the gripper tip): parts of the arm that
    differ from the empty cell are not pieces."""
    base, tip = np.asarray(base_xy, float)[:2], np.asarray(tip_xy, float)[:2]
    axis = tip - base
    kept = []
    for piece in pieces:
        t = np.clip(np.dot(piece.centre_m - base, axis) / max(np.dot(axis, axis), 1e-9), 0.0, 1.0)
        if np.linalg.norm(piece.centre_m - (base + t * axis)) > clearance:
            kept.append(piece)
    return kept
