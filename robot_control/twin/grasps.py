"""Place the arm in the twin from the moments when it holds a piece.

When the gripper closes on a piece, its tip is on the piece: at the pick, where the piece stood at the start of the
episode, and at the release, where it lies at the end. Both positions are seen from the top camera. Each such moment is a
3D point that the arm's forward kinematics must reproduce, which fixes the base pose, the zero of each joint and the
tool point, without relying on how the arm looks.

theta = [x, y, yaw_deg, offset_pan, offset_lift, offset_elbow, offset_wrist_flex, offset_wrist_roll (degrees),
         tool_x, tool_y, tool_z (metres, in the frame of the gripper site)]
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
from scipy.optimize import least_squares

GRIPPER_COLUMN = 5
# Blocked on a piece the gripper reads between these openings (percent): 11.9 for the star held across, 7 to 8 for a star
# caught by one point (6 of the 10 MULTI_STAR_V2 grasps), up to 14.4 for the circle; the idle closed gripper reads 0.5.
# It must have stopped moving, the order must be "closing" (the leader is not always squeezed to the end: 6 to 9 % in
# MULTI_HEX 1 and MULTI_TRIANGLE 5 and 8, the piece held at 13 to 15 %) and the gripper blocked short of it (eq. 23).
HOLD_OPENING_RANGE, HOLD_ORDER_MAX, HOLD_STILL_DEG = (5.0, 20.0), 10.0, 0.5
HOLD_BLOCKED = 3.0
MIN_HOLD_FRAMES = 8


def grasp_frames(state: np.ndarray, action: np.ndarray) -> tuple[int, int] | None:
    """(pick frame, release frame) of an episode, a few frames inside the hold, or None if the gripper never held."""
    opening, order = state[:, GRIPPER_COLUMN], action[:, GRIPPER_COLUMN]
    still = np.zeros(len(opening), bool)
    still[3:] = np.abs(opening[3:] - opening[:-3]) < HOLD_STILL_DEG
    held = np.where((opening > HOLD_OPENING_RANGE[0]) & (opening < HOLD_OPENING_RANGE[1]) & (order < HOLD_ORDER_MAX)
                    & (opening - order > HOLD_BLOCKED) & still)[0]
    if len(held) < MIN_HOLD_FRAMES:
        return None
    runs = [r for r in np.split(held, np.where(np.diff(held) > 3)[0] + 1) if len(r) >= 5]
    if not runs:
        return None
    return int(runs[0][3]), int(runs[-1][-3])


@dataclass(frozen=True)
class GraspPoint:
    state: np.ndarray   # the six joint values at that moment (LeRobot units)
    target: np.ndarray  # where the tool point must be (metres, world frame)


@dataclass(frozen=True)
class PoseFit:
    theta: np.ndarray
    rms_mm: float
    rms_before_mm: float


def fit_arm_pose(
    points: list[GraspPoint],
    forward: Callable[[np.ndarray, np.ndarray], np.ndarray],
    start: np.ndarray,
    offset_sigma_deg: float = 8.0,
    tool_sigma_m: float = 0.03,
    point_sigma_m: float = 0.005,
    sag_sigma: float = 3.0,
) -> PoseFit:
    """Least squares on theta so that `forward(theta, state)` meets each target. Joint offsets and tool point are
    pulled gently towards zero (they are corrections, not free parameters). Optional theta[11:14]: sag, degrees per N.m of gravity torque."""
    start = np.asarray(start, float)

    def residuals(theta, with_prior=True):
        out = [(forward(theta, p.state) - p.target) / point_sigma_m for p in points]
        out = np.concatenate(out) if out else np.zeros(0)
        if with_prior:
            out = np.concatenate([out, theta[3:8] / offset_sigma_deg, theta[8:11] / tool_sigma_m, theta[11:] / sag_sigma])
        return out

    def rms_mm(theta):
        return float(np.sqrt((residuals(theta, False) ** 2).mean()) * point_sigma_m * 1000)

    solution = least_squares(residuals, start, loss="soft_l1", f_scale=2.0, x_scale="jac")
    return PoseFit(solution.x, rms_mm(solution.x), rms_mm(start))


# HSV ranges (OpenCV: H 0-179) of the piece colours, found on the v2 recordings.
ORANGE = ((5, 150, 150), (22, 255, 255))
YELLOW = ((20, 100, 150), (38, 255, 255))
GREEN = ((70, 90, 115), (95, 255, 255))
RED = [((0, 120, 120), (6, 255, 255)), ((172, 120, 120), (179, 255, 255))]   # red wraps around the hue circle
# The shape of each v2 dataset and the colour of its piece (a dataset holds one shape).
DATASET_PIECES = {"CERCLE_V2": ("circle", ORANGE), "HEX_V2": ("hexagon", YELLOW), "STAR_V2": ("star", GREEN), "TRIANGLE_V2": ("triangle", RED)}
PIECE_CENTRE_Z = 0.0067  # metres: the pieces are about 13 mm high
# A piece seen from above: this many pixels, roughly round, on the mat and away from the arm base.
PIECE_AREA_PX = (120, 1500)
MAT_BOUNDS = ((0.0, 0.6), (-0.42, -0.05))


def piece_position(image_bgr: np.ndarray, camera, colour, z: float) -> np.ndarray | None:
    """World (x, y) of the largest piece of that colour in the top image, taking its centre at height z, or None."""
    import cv2

    hsv = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2HSV)
    ranges = colour if isinstance(colour, list) else [colour]
    mask = np.zeros(hsv.shape[:2], np.uint8)
    for low, high in ranges:
        mask |= cv2.inRange(hsv, low, high)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    count, _, stats, centres = cv2.connectedComponentsWithStats(mask)
    best = None
    for i in range(1, count):
        area, width, height = stats[i, cv2.CC_STAT_AREA], stats[i, cv2.CC_STAT_WIDTH], stats[i, cv2.CC_STAT_HEIGHT]
        if not PIECE_AREA_PX[0] < area < PIECE_AREA_PX[1] or max(width, height) > 2.0 * min(width, height):
            continue
        xy = camera.backproject_to_plane(centres[i][None], z=z)[0, :2]
        if not (MAT_BOUNDS[0][0] < xy[0] < MAT_BOUNDS[0][1] and MAT_BOUNDS[1][0] < xy[1] < MAT_BOUNDS[1][1]):
            continue
        if best is None or area > best[0]:
            best = (area, xy)
    return None if best is None else best[1]
