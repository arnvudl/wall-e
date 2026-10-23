"""The cell in 3D: description (calibration/twin/scene.json) and the textures drawn from it.

The description is read by the viewer page (three.js) and, later, by the simulator, so that both see the same cell. All
lengths are metres in the twin's world frame (see camera.py); the surface of the mat is z = 0.
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

SCENE_FILE = Path(__file__).resolve().parents[2] / "calibration" / "twin" / "scene.json"


def load_scene(path: Path = SCENE_FILE) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def grid_lines(mat: dict, axis: str) -> list[tuple[float, bool]]:
    """Positions (m) of the printed grid lines along "x" or "y" over the mat, each flagged major (every 5th) or not."""
    index = 0 if axis == "x" else 1
    low, high = mat[axis]
    pitch, major_every = mat["grid_minor"], mat["major_every"]
    origin = mat["grid_origin"][index]
    first = int(np.ceil((low - origin) / pitch - 1e-9))
    last = int(np.floor((high - origin) / pitch + 1e-9))
    return [(origin + k * pitch, k % major_every == 0) for k in range(first, last + 1)]


def mat_texture(mat: dict, px_per_mm: float = 3.0) -> np.ndarray:
    """BGR picture of the mat seen from above: its green and the printed grid (the first image row is the largest y)."""
    width = round((mat["x"][1] - mat["x"][0]) * 1000 * px_per_mm)
    height = round((mat["y"][1] - mat["y"][0]) * 1000 * px_per_mm)
    image = np.empty((height, width, 3), np.uint8)
    image[:] = mat["color"][::-1]

    def column(x):
        return (x - mat["x"][0]) * 1000 * px_per_mm

    def row(y):
        return (mat["y"][1] - y) * 1000 * px_per_mm

    for axis in ("x", "y"):
        for position, major in grid_lines(mat, axis):
            colour = mat["grid_major_color" if major else "grid_minor_color"][::-1]
            thickness = max(1, round(mat["grid_major_width" if major else "grid_minor_width"] * 1000 * px_per_mm))
            if axis == "x":
                c = int(round(column(position)))
                cv2.line(image, (c, 0), (c, height - 1), colour, thickness)
            else:
                r = int(round(row(position)))
                cv2.line(image, (0, r), (width - 1, r), colour, thickness)
    return image


def marker_texture(marker_id: int, size_mm: float, border_mm: float, px_per_mm: float = 8.0) -> np.ndarray:
    """An ArUco marker (4x4, as printed) of `size_mm` inside a white border of `border_mm`, first row = its top."""
    side = round(size_mm * px_per_mm)
    edge = round(border_mm * px_per_mm)
    marker = cv2.aruco.generateImageMarker(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50), marker_id, side)
    padded = cv2.copyMakeBorder(marker, edge, edge, edge, edge, cv2.BORDER_CONSTANT, value=255)
    return cv2.cvtColor(padded, cv2.COLOR_GRAY2BGR)


def write_scene_assets(scene: dict, folder: Path, px_per_mm: float = 3.0) -> None:
    """Draw the textures the page needs: mat.png and marker_<id>.png."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(folder / "mat.png"), mat_texture(scene["mat"], px_per_mm))
    for marker in scene["markers"]:
        cv2.imwrite(str(folder / f"marker_{marker['id']}.png"),
                    marker_texture(marker["id"], marker["size"] * 1000, marker["border"] * 1000))
