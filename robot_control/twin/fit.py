"""Compare a simulated silhouette of the arm with the real arm in a camera image (to place the arm on the mat)."""

from __future__ import annotations

import cv2
import numpy as np

from robot_control.twin.camera import Camera


def white_mask(image_bgr: np.ndarray) -> np.ndarray:
    """Whitish pixels (low saturation, bright): the arm is white, the mat is dark green."""
    hsv = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2HSV)
    return (hsv[..., 1] < 70) & (hsv[..., 2] > 140)


def silhouette_loss(simulated: np.ndarray, real: np.ndarray, exclude: np.ndarray) -> float:
    """1 - intersection over union of two masks, ignoring the `exclude` pixels (tape, markers: white but not the arm)."""
    simulated, real = simulated & ~exclude, real & ~exclude
    union = int((simulated | real).sum())
    return 1.0 - int((simulated & real).sum()) / union if union else 1.0


def undistort(image: np.ndarray, camera: Camera) -> np.ndarray:
    """The image as an ideal pinhole camera (same focal length, no distortion) would have taken it."""
    columns, rows = np.meshgrid(np.arange(camera.width), np.arange(camera.height))
    x = (columns - camera.width / 2) / camera.f
    y = (rows - camera.height / 2) / camera.f
    distortion = 1 + camera.k1 * (x * x + y * y)
    map_x = (camera.f * x * distortion + camera.width / 2).astype(np.float32)
    map_y = (camera.f * y * distortion + camera.height / 2).astype(np.float32)
    return cv2.remap(image, map_x, map_y, cv2.INTER_LINEAR)


def distort(image: np.ndarray, camera: Camera) -> np.ndarray:
    """The picture of an ideal pinhole camera as `camera` (focal length and one radial term) would record it: what the
    simulator renders becomes what the real cameras give."""
    columns, rows = np.meshgrid(np.arange(camera.width), np.arange(camera.height))
    distorted_x = (columns - camera.width / 2) / camera.f
    distorted_y = (rows - camera.height / 2) / camera.f
    x, y = distorted_x.copy(), distorted_y.copy()
    for _ in range(10):  # invert u = f * x * (1 + k1 * r^2) by fixed-point iteration
        factor = 1 + camera.k1 * (x * x + y * y)
        x, y = distorted_x / factor, distorted_y / factor
    map_x = (camera.f * x + camera.width / 2).astype(np.float32)
    map_y = (camera.f * y + camera.height / 2).astype(np.float32)
    return cv2.remap(image, map_x, map_y, cv2.INTER_LINEAR)
