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
DIFFERENCE = 25                    # colour levels: a pixel unlike the empty cell (the green star on the green mat: ~30)
MAT_BOUNDS_M = ((-0.04, 0.57), (-0.405, 0.043))   # the mat (calibration/twin/scene.json): nothing else is a piece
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


LIGHT_SCALE = 8            # the lighting map is estimated on a picture 8 times smaller
LIGHT_MEDIAN = 9           # ... with a median over 9 of those pixels (72 px): wider than a piece, so a piece is not taken for lighting
LIGHT_SMOOTH = 2.0         # ... then smoothed (sigma, in small pixels)


def match_brightness(frame: np.ndarray, empty: np.ndarray) -> np.ndarray:
    """The picture with the lighting of the empty cell's photo, channel by channel and place by place.

    The ratio picture / empty photo is, away from the pieces, the lighting: darker or lighter room, a window on one side, a spot, a warm
    or cool lamp, an exposure change. It is estimated on a small picture with a median wider than a piece (so a piece or a shadow of
    the arm is not mistaken for lighting) and smoothed; dividing the picture by it brings the mat back to what the empty photo shows.
    Measured on the 25 local pictures with six lighting changes: 22-25 pieces found of 25, against 0-24 with a single global gain."""
    height, width = frame.shape[:2]
    f, e = frame.astype(np.float32) + 1.0, empty.astype(np.float32) + 1.0
    small = cv2.resize(f / e, (max(1, width // LIGHT_SCALE), max(1, height // LIGHT_SCALE)), interpolation=cv2.INTER_AREA)
    channels = []
    for c in range(3):
        level = cv2.medianBlur((np.clip(small[..., c], 0.2, 3.0) * 80).astype(np.uint8), LIGHT_MEDIAN).astype(np.float32) / 80.0
        channels.append(cv2.GaussianBlur(level, (0, 0), LIGHT_SMOOTH))
    lighting = cv2.resize(np.stack(channels, 2), (width, height), interpolation=cv2.INTER_LINEAR)
    if np.abs(lighting - 1.0).max() < 0.03:
        return frame                                          # same light as the empty photo: nothing to correct
    return np.clip(f / np.clip(lighting, 0.4, 2.5) - 1.0, 0, 255).astype(np.uint8)


def pieces_in_top_view(frame: np.ndarray, empty: np.ndarray, top_camera, area=PIECE_AREA_PX,
                       difference: float = DIFFERENCE, bounds=MAT_BOUNDS_M, max_aspect: float | None = 2.5,
                       match_light: bool = False) -> list[Piece]:
    """The pieces lying on the mat at that frame (what differs from the empty cell, at the size of a piece).
    `match_light`: first bring the picture to the empty cell's brightness (the live detection; the training data keep it off)."""
    if match_light:
        frame = match_brightness(frame, empty)
    changed = (np.abs(frame.astype(np.int16) - empty.astype(np.int16)).max(2) > difference).astype(np.uint8)
    changed = cv2.morphologyEx(changed, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    changed = cv2.morphologyEx(changed, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    contours, _ = cv2.findContours(changed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    pieces = []
    for contour in contours:
        size = cv2.contourArea(contour)
        x, y, w, h = cv2.boundingRect(contour)
        if not area[0] < size < area[1] or (max_aspect is not None and max(w, h) > max_aspect * min(w, h)):
            continue
        outline = contour.reshape(-1, 2).astype(float)
        centre = top_camera.backproject_to_plane(outline.mean(0)[None], z=PIECE_HEIGHT_M)[0, :2]
        if bounds is None or (bounds[0][0] < centre[0] < bounds[0][1] and bounds[1][0] < centre[1] < bounds[1][1]):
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


BOX_MAX_SHARE = 0.6        # a region whose box covers more than this share of the picture is erased the usual way (no gain)


def bounding_box(region: np.ndarray):
    """(y0, y1, x0, x1) of the True pixels of a region (end excluded), or None when it is empty."""
    rows, columns = np.flatnonzero(region.any(1)), np.flatnonzero(region.any(0))
    if len(rows) == 0:
        return None
    return int(rows[0]), int(rows[-1]) + 1, int(columns[0]), int(columns[-1]) + 1


def erase_in_box(frame: np.ndarray, region: np.ndarray, piece_look: np.ndarray, empty: np.ndarray, box,
                 same: float = SAME_AS_PIECE) -> np.ndarray:
    """Same result as `erase`, computed only inside the region's bounding box (the rest of the picture is copied as it is)."""
    y0, y1, x0, x1 = box
    out = frame.copy()
    window = (slice(y0, y1), slice(x0, x1))
    unchanged = np.abs(frame[window].astype(np.int16) - piece_look[window].astype(np.int16)).max(2) <= same
    replace = region[window] & unchanged
    patch = out[window]
    patch[replace] = empty[window][replace]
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


def changed_pixels(frame: np.ndarray, empty: np.ndarray, difference: float = DIFFERENCE) -> np.ndarray:
    changed = (np.abs(frame.astype(np.int16) - empty.astype(np.int16)).max(2) > difference).astype(np.uint8)
    return cv2.morphologyEx(changed, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)).astype(bool)


def refine_region(projected: np.ndarray, frame: np.ndarray, empty: np.ndarray, reach: int = 25, touch: int = 6) -> np.ndarray:
    """The piece as the camera really shows it: the changed pixels (unlike the empty cell) connected to where the
    calibration projects it, no further than `reach` pixels. The calibration only says which blob is that piece; the
    picture gives its exact outline, so a small calibration error leaves nothing behind."""
    changed = changed_pixels(frame, empty)
    near = cv2.dilate(projected.astype(np.uint8), np.ones((2 * reach + 1, 2 * reach + 1), np.uint8)).astype(bool)
    touching = cv2.dilate(projected.astype(np.uint8), np.ones((2 * touch + 1, 2 * touch + 1), np.uint8)).astype(bool)
    count, labels = cv2.connectedComponents((changed & near).astype(np.uint8))
    keep = np.zeros_like(projected, bool)
    for label in range(1, count):
        blob = labels == label
        if (blob & touching).any():
            keep |= blob
    keep = cv2.dilate(keep.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool) & near
    return keep | projected


def gone_at_the_end(pieces: list[Piece], last_frame: np.ndarray, empty: np.ndarray, gone: float = 0.3) -> list[Piece]:
    """The pieces no longer where they were at the end of the episode: the one that was taken (now in the exchange zone).
    A piece counts as gone when less than `gone` of its outline still differs from the empty cell."""
    changed = changed_pixels(last_frame, empty)
    taken = []
    for piece in pieces:
        mask = np.zeros(changed.shape, np.uint8)
        cv2.fillPoly(mask, [np.round(piece.outline_px).astype(np.int32)], 1)
        inside = mask.astype(bool)
        if inside.any() and (changed & inside).sum() / inside.sum() < gone:
            taken.append(piece)
    return taken


def _outline_mask(piece: Piece, shape) -> np.ndarray:
    mask = np.zeros(shape, np.uint8)
    cv2.fillPoly(mask, [np.round(piece.outline_px).astype(np.int32)], 1)
    return mask.astype(bool)


def erasable(pieces: list[Piece], taken: list[Piece], last_frame: np.ndarray, empty: np.ndarray,
             gap_px: float = 8.0, still: float = 0.7) -> list[Piece]:
    """Eq. (20): the pieces that may be erased. None if the taken piece is unknown. A piece is kept when it is not
    entirely still there at the end (it was moved, or it is glued to the taken one in a single blob) or when it lies
    closer than `gap_px` (about 6 mm from above) to the taken piece: there the target posture tells the pieces apart."""
    if not taken:
        return []
    changed = changed_pixels(last_frame, empty)
    target = np.zeros(changed.shape, bool)
    for piece in taken:
        target |= _outline_mask(piece, changed.shape)
    distance = cv2.distanceTransform((~target).astype(np.uint8), cv2.DIST_L2, 3)
    kept = []
    for piece in pieces:
        if any(piece is t for t in taken):
            continue
        inside = _outline_mask(piece, changed.shape)
        if not inside.any() or (changed & inside).sum() / inside.sum() < still:
            continue
        if distance[inside].min() <= gap_px:
            continue
        kept.append(piece)
    return kept


def protect(region: np.ndarray, target_region: np.ndarray, guard: int = 6) -> np.ndarray:
    """Never erase around the target in a view."""
    around = cv2.dilate(target_region.astype(np.uint8), np.ones((2 * guard + 1, 2 * guard + 1), np.uint8)).astype(bool)
    return region & ~around
