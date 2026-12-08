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
from robot_control.target.conformity import PIECE_TOP_Z, SHAPE_LABEL, analyse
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
MIN_ANGLES = 5                   # pictures out of PICTURES that must give an angle (the centre still needs all of them)
BUMPS = {"hexagon": 6, "star": 5}                                    # vertices / tips around the outline
# Strength of those bumps (|h| / mean radius) below which the angle is refused. Measured 03/12 on the 23/11 recordings
# (pieces ~20 px wide): hexagons 1st percentile 0.0137, round pieces read as hexagons 99th percentile 0.0140; stars
# 1st percentile 0.078, round pieces read as stars 99th percentile 0.012.
MIN_STRENGTH = {"hexagon": 0.015, "star": 0.05}
RESAMPLED_POINTS = 360

Image = npt.NDArray[np.uint8]


class MeasureRefused(Exception):
    pass


@dataclass(frozen=True)
class Detection:
    """One piece in one picture: centre in mat millimetres, angle in degrees (None: no direction, or not certain)."""

    shape: str | None
    centre_mat_mm: tuple[float, float]
    angle_deg: float | None
    angle_strength: float | None = None          # hexagon and star: how clear the bumps of the outline are
    triangle_report: dict | None = None


@dataclass(frozen=True)
class Proposal:
    shape: str
    pose: tuple[int, int, int]
    spread_mm: float
    spread_deg: float
    angle_pictures: int = 0                       # pictures that gave an angle, out of PICTURES
    angle_strength: float | None = None           # median strength of those pictures (hexagon and star)


def contour_angle(shape: str | None, outline: npt.ArrayLike, centre: npt.ArrayLike) -> tuple[float | None, float]:
    """(angle, strength) of a hexagon's vertex or a star's tip, from the whole outline on the mat, modulo the period.

    The distance from the centre to the edge rises and falls BUMPS times around the outline; the phase of that
    harmonic gives the direction of the farthest points. Every point of the outline counts, so a blurred or missed
    corner barely moves it. Same direction as `piece_orientation` (a vertex, a tip), in any unit (only ratios are
    used). The angle is None when the bumps are weaker than MIN_STRENGTH or the outline cannot be used."""
    bumps = BUMPS.get(shape) if shape is not None else None
    points = np.asarray(outline, float)
    middle = np.asarray(centre, float).reshape(-1)
    if (bumps is None or points.ndim != 2 or points.shape[1] != 2 or len(points) < 3 or middle.shape != (2,)
            or not np.isfinite(points).all() or not np.isfinite(middle).all()):
        return None, 0.0
    closed = np.vstack([points, points[:1]])
    steps = np.linalg.norm(np.diff(closed, axis=0), axis=1)
    closed = closed[np.r_[True, steps > 0]]                      # repeated points: no segment of length zero
    steps = steps[steps > 0]
    if len(steps) < 3:
        return None, 0.0
    length = float(steps.sum())
    area = 0.5 * abs(float(np.dot(closed[:-1, 0], closed[1:, 1]) - np.dot(closed[1:, 0], closed[:-1, 1])))
    if not area > 1e-3 * length ** 2:                            # a line or a sliver, not a piece
        return None, 0.0
    along = np.r_[0.0, np.cumsum(steps)]
    t = np.arange(RESAMPLED_POINTS) * length / RESAMPLED_POINTS
    relative = np.c_[np.interp(t, along, closed[:, 0]), np.interp(t, along, closed[:, 1])] - middle
    radius = np.linalg.norm(relative, axis=1)
    mean_radius = float(radius.mean())
    if not mean_radius > 0:
        return None, 0.0
    harmonic = np.mean((radius - mean_radius) * np.exp(1j * bumps * np.arctan2(relative[:, 1], relative[:, 0])))
    strength = float(abs(harmonic) / mean_radius)
    if not (math.isfinite(strength) and strength >= MIN_STRENGTH[str(shape)]):
        return None, strength if math.isfinite(strength) else 0.0
    period = 360.0 / bumps
    return float(np.degrees(np.angle(harmonic)) / bumps) % period, strength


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


def validate_frame(frame: Sequence[Detection], requested: str,
                   origin_mm: tuple[float, float], number: int) -> None:
    """Reject an unusable picture before processing the rest of the batch; no weaker acceptance rule."""
    if len(frame) != 1:
        details = []
        for item in frame[:4]:
            x, y = np.asarray(item.centre_mat_mm) - np.asarray(origin_mm)
            details.append(f"{SHAPE_LABEL.get(item.shape, 'inconnue')} X={x:.0f} Y={y:.0f} mm")
        suffix = ' ; objets : ' + ', '.join(details) if details else ''
        if not frame:
            raise MeasureRefused(f"Aucune pièce reconnue dans le carré de dépôt (image {number}). "
                                 "La pièce peut être masquée ou trop pâle.")
        raise MeasureRefused(f"{len(frame)} objets détectés dans le carré de dépôt (image {number}){suffix}. "
                             "Une ombre ou un contour découpé peut compter comme objet supplémentaire.")
    shape = SHAPES[requested]
    if frame[0].shape != shape:
        raise MeasureRefused(f"La forme reconnue dans le carré est {SHAPE_LABEL.get(frame[0].shape, 'inconnue')}, mais Pierre attend {SHAPE_LABEL.get(shape, shape)} (image {number}).")


def pose_from_detections(frames: Sequence[Sequence[Detection]], requested: str,
                         origin_mm: tuple[float, float]) -> Proposal:
    """`frames`: what each picture shows in Romo's square. `requested`: Romo's name of the shape (ETOILE, ROND...)."""
    shape = SHAPES[requested]
    if len(frames) != PICTURES:
        raise MeasureRefused(f"{len(frames)} images au lieu de {PICTURES}")
    for number, frame in enumerate(frames, start=1):
        validate_frame(frame, requested, origin_mm, number)
    centres = np.array([frame[0].centre_mat_mm for frame in frames], float)
    centre = np.median(centres, axis=0)
    spread = float(np.linalg.norm(centres - centre, axis=1).max())
    if not spread <= MAX_SPREAD_MM:
        raise MeasureRefused(f"Position pas encore stable : variation de {spread:.1f} mm entre les images (maximum {MAX_SPREAD_MM:g} mm).")
    angle, spread_deg, angle_pictures, strength = 0, 0.0, 0, None
    if shape in PERIOD_DEG:
        found = [frame[0] for frame in frames if frame[0].angle_deg is not None and math.isfinite(frame[0].angle_deg)]
        known = [float(d.angle_deg) for d in found if d.angle_deg is not None]
        angle_pictures = len(known)
        if angle_pictures < MIN_ANGLES:
            reference = {"triangle": "la pointe principale du triangle", "star": "les pointes de l’étoile",
                         "hexagon": "les côtés de l’hexagone"}[shape]
            raise MeasureRefused(f"Orientation non mesurable : impossible de distinguer {reference} "
                                 f"({angle_pictures}/{PICTURES} images exploitables, {MIN_ANGLES} nécessaires).")
        strengths = [d.angle_strength for d in found if d.angle_strength is not None]
        strength = float(np.median(strengths)) if strengths else None
        period = PERIOD_DEG[shape]
        mean, spread_deg = _direction(known, period)
        if spread_deg > MAX_SPREAD_DEG:
            raise MeasureRefused(f"Orientation pas encore stable : variation de {spread_deg:.0f}° entre les images (maximum {MAX_SPREAD_DEG:g}°).")
        if shape == "hexagon":
            mean += period / 2                       # decided 30/11: a flat side is the reference, not a vertex
        angle = round(mean) % int(period)
        if shape == "triangle":
            angle = (angle + 180) % 360 - 180
    x, y = (round(float(v)) for v in centre - np.asarray(origin_mm))
    if not valid_pose((x, y, angle)):
        raise MeasureRefused(f"pièce hors du carré : X={x} mm, Y={y} mm")
    return Proposal(requested, (x, y, angle), spread, spread_deg, angle_pictures, strength)


def command_line(proposal: Proposal, corrected: bool = False) -> str:
    """The line the operator reads, checks and types in the dialogue window."""
    return " ".join(["corrigee" if corrected else "posee", *map(str, proposal.pose)])


def angle_note(proposal: Proposal) -> str:
    """What the operator reads next to the command to judge the angle before typing it."""
    shape = SHAPES[proposal.shape]
    if shape not in PERIOD_DEG:
        return "pas d'angle (rond)"
    note = f"angle lu sur {proposal.angle_pictures}/{PICTURES} images, écart {proposal.spread_deg:.0f}°"
    if proposal.angle_strength is not None and shape in MIN_STRENGTH:
        note += f", netteté {proposal.angle_strength:.3f} (seuil {MIN_STRENGTH[shape]:.3f})"
    return note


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
        raise MeasureRefused(f"Impossible de situer le carré : seulement {len(ids)} repère(s) ArUco visible(s), {MIN_MARKERS} nécessaires. Le bras ou un objet peut masquer les repères.")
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
        strength: float | None = None
        triangle_report=None
        if piece.shape in BUMPS:                 # the whole outline, not a count of corners (too few pixels for that)
            angle, strength = contour_angle(piece.shape, outline, centre)
        elif piece.shape == 'triangle':
            from robot_control.target.triangle_scores import score_triangle
            pixel_outline=np.asarray(piece.outline_px,np.float32).reshape(-1,1,2)
            _,fitted=cv2.minEnclosingTriangle(pixel_outline)
            corners=camera.backproject_to_plane(fitted.reshape(-1,2),z=PIECE_TOP_Z)[:,:2]*1000
            triangle_report=score_triangle(corners)
            chosen=triangle_report['chosen']
            angle=None if chosen is None else triangle_report['candidates'][chosen-1]['angle_deg']
        else:
            angle = piece_orientation(piece, np.asarray(centre), outline)["yaw_deg"]
        detections.append(Detection(piece.shape, (centre[0] * 1000, centre[1] * 1000),
                                    None if angle is None else float(angle), strength,triangle_report))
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
