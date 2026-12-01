"""Where the piece is, seen by the top camera, in Romo's frame (origin: the red dot, +X right, +Y up in the top view,
millimetres). It only computes and reads the camera: nothing is sent to Romo, the operator types the command.

Any doubt is a refusal (`MeasureRefused`): never a fallback value.
"""

from __future__ import annotations

import json
import math
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import numpy.typing as npt

from robot_control.link.protocol import SHAPES, valid_pose
from robot_control.target.conformity import PIECE_TOP_Z, analyse
from robot_control.twin.calibration import detect_markers, marker_corners_world
from robot_control.twin.camera import Camera

PROJECT = Path(__file__).resolve().parents[2]
ORIGIN_FILE = PROJECT / "calibration" / "link" / "romo_frame.json"
PICTURES = 7
STALE_READS = 10                 # pictures already waiting in the driver are thrown away
BETWEEN_PICTURES_S = 0.1
SQUARE_MM = 100.0
SEARCH_MARGIN_MM = 5.0
MIN_MARKERS = 3
MAX_REPROJECTION_PX = 2.0
MAX_SPREAD_MM = 2.0
MAX_SPREAD_DEG = 5.0
PERIOD_DEG = {"triangle": 360.0, "star": 72.0, "hexagon": 60.0}      # a circle has no direction

Image = npt.NDArray[np.uint8]


class MeasureRefused(Exception):
    pass


@dataclass(frozen=True)
class Detection:
    """One piece in one picture: centre in mat millimetres, angle in degrees (None: no direction, or not certain)."""

    shape: str | None
    centre_mat_mm: tuple[float, float]
    angle_deg: float | None


@dataclass(frozen=True)
class Proposal:
    shape: str
    pose: tuple[int, int, int]
    spread_mm: float
    spread_deg: float


def check_resolution(actual: tuple[int, int], expected: tuple[int, int]) -> None:
    if actual != expected:
        raise MeasureRefused(f"résolution {actual[0]}x{actual[1]} au lieu de {expected[0]}x{expected[1]} (celle du calibrage)")


def load_origin(path: Path = ORIGIN_FILE) -> tuple[float, float]:
    """The red dot in mat millimetres."""
    try:
        values = json.loads(Path(path).read_text(encoding="utf-8"))["origin_mat_mm"]
        x, y = values
        if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in (x, y)):
            raise ValueError("pas deux nombres")
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise MeasureRefused(f"zéro de Romo absent ou illisible ({path}) : {error}") from error
    return float(x), float(y)


def _direction(angles: Sequence[float], period: float) -> tuple[float, float]:
    """(mean, largest gap) of angles that repeat every `period` degrees, averaged on the circle."""
    turns = np.exp(2j * np.pi * np.asarray(angles, float) / period)
    mean = float(np.angle(turns.mean()) * period / (2 * np.pi))
    gaps = np.abs(np.angle(turns * np.exp(-2j * np.pi * mean / period))) * period / (2 * np.pi)
    return mean % period, float(gaps.max())


def pose_from_detections(frames: Sequence[Sequence[Detection]], requested: str,
                         origin_mm: tuple[float, float]) -> Proposal:
    """`frames`: what each picture shows in Romo's square. `requested`: Romo's name of the shape (ETOILE, ROND...)."""
    shape = SHAPES[requested]
    if len(frames) != PICTURES:
        raise MeasureRefused(f"{len(frames)} images au lieu de {PICTURES}")
    for number, frame in enumerate(frames, start=1):
        if len(frame) != 1:
            raise MeasureRefused(f"image {number} : {len(frame)} pièce(s) dans le carré au lieu d'une seule")
        if frame[0].shape != shape:
            raise MeasureRefused(f"image {number} : forme vue {frame[0].shape}, forme demandée {shape}")
    centres = np.array([frame[0].centre_mat_mm for frame in frames], float)
    centre = np.median(centres, axis=0)
    spread = float(np.linalg.norm(centres - centre, axis=1).max())
    if not spread <= MAX_SPREAD_MM:
        raise MeasureRefused(f"les images ne concordent pas : {spread:.1f} mm d'écart")
    angle, spread_deg = 0, 0.0
    if shape in PERIOD_DEG:
        angles = [frame[0].angle_deg for frame in frames]
        known = [a for a in angles if a is not None and math.isfinite(a)]
        if len(known) != PICTURES:
            raise MeasureRefused("angle incertain (pointe ou sommets pas nets)")
        period = PERIOD_DEG[shape]
        mean, spread_deg = _direction(known, period)
        if spread_deg > MAX_SPREAD_DEG:
            raise MeasureRefused(f"les angles ne concordent pas : {spread_deg:.0f} degrés d'écart")
        if shape == "hexagon":
            mean += period / 2                       # decided 30/11: a flat side is the reference, not a vertex
        angle = round(mean) % int(period)
        if shape == "triangle":
            angle = (angle + 180) % 360 - 180
    x, y = (round(float(v)) for v in centre - np.asarray(origin_mm))
    if not valid_pose((x, y, angle)):
        raise MeasureRefused(f"pièce hors du carré : X={x} mm, Y={y} mm")
    return Proposal(requested, (x, y, angle), spread, spread_deg)


def command_line(proposal: Proposal, corrected: bool = False) -> str:
    """The line the operator reads, checks and types in the dialogue window."""
    return " ".join(["corrigee" if corrected else "posee", *map(str, proposal.pose)])


def camera_from_picture(picture_bgr: Image, nominal: Camera, layout: dict[int, tuple[float, float, float]]) -> Camera:
    """The camera's pose now, from the ArUco markers of the mat (focal length and distortion of the calibration), so
    that a camera that moved a little does not shift the measure."""
    found = detect_markers(picture_bgr)
    if len(found) < len(layout):                  # the markers are small at 640 x 360: try again, enlarged
        large = cv2.resize(picture_bgr, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
        for marker, corners in detect_markers(large).items():
            found.setdefault(marker, (corners + 0.5) / 3 - 0.5)
    ids = sorted(set(found) & set(layout))
    if len(ids) < MIN_MARKERS:
        raise MeasureRefused(f"{len(ids)} repère(s) du tapis visible(s), il en faut {MIN_MARKERS}")
    world = marker_corners_world(layout)
    points = np.concatenate([world[i] for i in ids])
    pixels = np.concatenate([np.asarray(found[i], float) for i in ids])
    matrix = np.array([[nominal.f, 0, nominal.width / 2], [0, nominal.f, nominal.height / 2], [0, 0, 1.0]])
    distortion = np.array([nominal.k1, 0.0, 0.0, 0.0])
    ok, rvec, tvec = cv2.solvePnP(points, pixels, matrix, distortion, flags=cv2.SOLVEPNP_ITERATIVE)
    if not ok:
        raise MeasureRefused("pose de la caméra impossible à calculer")
    camera = Camera(nominal.f, nominal.k1, rvec.ravel(), tvec.ravel(), nominal.width, nominal.height)
    error = float(np.sqrt(((camera.project(points) - pixels) ** 2).sum(1).mean()))
    if not error <= MAX_REPROJECTION_PX or camera.centre[2] <= 0.3:
        raise MeasureRefused(f"repères mal placés dans l'image (écart {error:.1f} px) : caméra ou tapis à vérifier")
    return camera


def _area_centre(points: npt.NDArray[Any]) -> tuple[float, float] | None:
    moments = cv2.moments(np.asarray(points, np.float32).reshape(-1, 1, 2))
    if abs(moments["m00"]) <= 1e-12:
        return None
    return float(moments["m10"] / moments["m00"]), float(moments["m01"] / moments["m00"])


def detect_pieces(picture_bgr: Image, empty_rgb: Image, camera: Camera,
                  origin_mm: tuple[float, float]) -> list[Detection]:
    """The pieces seen in Romo's square. Positions are taken at the height of the pieces' top face."""
    from robot_control.auto.delivery import piece_orientation

    if picture_bgr.shape != empty_rgb.shape:
        raise MeasureRefused("la photo du tapis vide n'a pas la même taille que l'image (so101 vide)")
    low = (np.asarray(origin_mm) - SEARCH_MARGIN_MM) / 1000
    high = (np.asarray(origin_mm) + SQUARE_MM + SEARCH_MARGIN_MM) / 1000
    region = ((float(low[0]), float(high[0])), (float(low[1]), float(high[1])))
    picture_rgb = cv2.cvtColor(picture_bgr, cv2.COLOR_BGR2RGB)
    pieces = analyse(picture_rgb, empty_rgb, camera, bounds=None, regions=[region], ignore_shapes=frozenset())
    detections = []
    for piece in pieces:
        outline = camera.backproject_to_plane(np.asarray(piece.outline_px), z=PIECE_TOP_Z)[:, :2]
        centre = _area_centre(outline)
        if centre is None or not np.isfinite(outline).all():
            raise MeasureRefused("contour de pièce inexploitable")
        angle = piece_orientation(piece, np.asarray(centre), outline)["yaw_deg"]
        detections.append(Detection(piece.shape, (centre[0] * 1000, centre[1] * 1000),
                                    None if angle is None else float(angle)))
    return detections


def grab(index: int, open_capture: Callable[[int], Any] | None = None,
         wait: Callable[[float], None] = time.sleep) -> list[Image]:
    """PICTURES new pictures of the camera `index`; the stale ones are thrown away first."""
    if open_capture is None:
        from robot_control.hardware.cameras import open_camera

        open_capture = open_camera
    capture = open_capture(index)
    try:
        pictures: list[Image] = []
        for number in range(STALE_READS + PICTURES):
            ok, picture = capture.read()
            if not ok or picture is None or picture.max() == 0:
                raise MeasureRefused(f"la caméra {index} ne donne pas d'image (câble, cellule encore ouverte ?)")
            if number >= STALE_READS:
                pictures.append(picture.copy())
                wait(BETWEEN_PICTURES_S)
        return pictures
    finally:
        capture.release()
