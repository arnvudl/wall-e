"""Real backgrounds for the simulated cameras.

A fixed camera sees the same room, mat and box in every frame of the recordings; only the arm, the piece and a hand
move. The per-pixel median over many frames, taken where the moving things are not, is a photo of the empty cell (wall,
cables, printed protractors, the cardboard of the box, the noise and compression of that camera). The simulator then draws
only what moves (the arm and the piece) over it, so the picture the model gets looks like the pictures it was trained on.
"""

from __future__ import annotations

import warnings

import cv2
import numpy as np


def build_plate(samples: list[tuple[np.ndarray, np.ndarray]], min_samples: int = 8, grow_px: int = 5) -> tuple[np.ndarray, np.ndarray]:
    """(image, covered) pairs -> (plate, known): the median colour of each pixel over the frames where it was not
    `covered` (the mask is grown by `grow_px` to leave out blurred edges), and whether enough frames saw it."""
    images = np.stack([image for image, _ in samples]).astype(np.float32)
    kernel = np.ones((2 * grow_px + 1, 2 * grow_px + 1), np.uint8)
    covered = np.stack([cv2.dilate(mask.astype(np.uint8), kernel) > 0 for _, mask in samples])
    visible = ~covered
    masked = np.where(visible[..., None], images, np.nan)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)       # pixels never seen: all-NaN, handled by `known`
        plate = np.nanmedian(masked, axis=0)
    known = visible.sum(0) >= min_samples
    return np.nan_to_num(plate).round().astype(np.uint8), known


def composite(simulated: np.ndarray, dynamic: np.ndarray, plate: np.ndarray, known: np.ndarray) -> np.ndarray:
    """The simulated pixels where something moves (`dynamic`) or where the plate knows nothing, the real plate elsewhere."""
    use_simulation = dynamic | ~known
    return np.where(use_simulation[..., None], simulated, plate)
