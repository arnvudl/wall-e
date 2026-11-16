"""Pinhole camera with one radial distortion term, in the world frame of the mat.

World frame: metres, origin at the centre of ArUco marker 0, x to the right and y up in the top view,
z up from the table (the mat is the plane z = 0).

Pixel model (the same one the calibration fits):
    x, y = Xc / Zc, Yc / Zc                      (camera frame, z along the optical axis)
    u = f * x * (1 + k1 * (x^2 + y^2)) + width / 2
    v = f * y * (1 + k1 * (x^2 + y^2)) + height / 2
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

IMAGE_WIDTH, IMAGE_HEIGHT = 640, 360


@dataclass(frozen=True, eq=False)
class Camera:
    f: float
    k1: float
    rvec: np.ndarray  # world -> camera rotation (Rodrigues vector)
    tvec: np.ndarray  # world -> camera translation
    width: int = IMAGE_WIDTH
    height: int = IMAGE_HEIGHT

    @property
    def rotation(self) -> np.ndarray:
        return cv2.Rodrigues(np.asarray(self.rvec, float))[0]

    @property
    def centre(self) -> np.ndarray:
        return -self.rotation.T @ np.asarray(self.tvec, float)

    def project(self, points: np.ndarray) -> np.ndarray:
        """World points (N x 3) -> pixels (N x 2)."""
        camera_points = np.asarray(points, float) @ self.rotation.T + np.asarray(self.tvec, float)
        x = camera_points[:, 0] / camera_points[:, 2]
        y = camera_points[:, 1] / camera_points[:, 2]
        distortion = 1 + self.k1 * (x * x + y * y)
        return np.stack([self.f * x * distortion + self.width / 2, self.f * y * distortion + self.height / 2], 1)

    def rays(self, pixels: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Pixels (N x 2) -> world origin (3,) and unit directions (N x 3) of the viewing rays."""
        pixels = np.asarray(pixels, float)
        x = (pixels[:, 0] - self.width / 2) / self.f
        y = (pixels[:, 1] - self.height / 2) / self.f
        undistorted_x, undistorted_y = x.copy(), y.copy()
        for _ in range(10):  # invert the distortion by fixed-point iteration
            distortion = 1 + self.k1 * (undistorted_x**2 + undistorted_y**2)
            undistorted_x, undistorted_y = x / distortion, y / distortion
        directions = np.stack([undistorted_x, undistorted_y, np.ones_like(x)], 1) @ self.rotation
        return self.centre, directions / np.linalg.norm(directions, axis=1, keepdims=True)

    def backproject_to_plane(self, pixels: np.ndarray, z: float = 0.0) -> np.ndarray:
        """Where the viewing rays of the pixels meet the horizontal plane at height z (metres)."""
        origin, directions = self.rays(pixels)
        distance = (z - origin[2]) / directions[:, 2]
        return origin + directions * distance[:, None]

    def to_dict(self) -> dict:
        return {
            "f": float(self.f),
            "k1": float(self.k1),
            "rvec": [float(v) for v in np.asarray(self.rvec).ravel()],
            "tvec": [float(v) for v in np.asarray(self.tvec).ravel()],
            "width": int(self.width),
            "height": int(self.height),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Camera":
        return cls(
            f=data["f"],
            k1=data["k1"],
            rvec=np.array(data["rvec"], float),
            tvec=np.array(data["tvec"], float),
            width=data.get("width", IMAGE_WIDTH),
            height=data.get("height", IMAGE_HEIGHT),
        )


def triangulate(observations: list[tuple[Camera, np.ndarray]]) -> np.ndarray:
    """The 3D point closest (least squares) to the viewing rays of one pixel in each of several cameras."""
    if len(observations) < 2:
        raise ValueError("Il faut au moins deux caméras pour trianguler.")
    lhs, rhs = [], []
    for camera, pixel in observations:
        origin, directions = camera.rays(np.asarray(pixel, float)[None])
        projector = np.eye(3) - np.outer(directions[0], directions[0])
        lhs.append(projector)
        rhs.append(projector @ origin)
    return np.linalg.lstsq(np.vstack(lhs), np.concatenate(rhs), rcond=None)[0]
