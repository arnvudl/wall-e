"""The SO-101 arm as the twin sees it: LeRobot joint values -> angles of the URDF (`so101_new_calib.urdf`).

LeRobot (`use_degrees=True`) gives the five arm joints in degrees from the middle of their range, which is the
zero of the "new calibration" URDF, and the gripper as a percentage (0 to 100) of its travel.
"""

from __future__ import annotations

import math

JOINTS = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper")
# Limits of the `gripper` joint in the URDF (radians), lower = closed.
GRIPPER_LIMITS_RAD = (-0.174533, 1.74533)


def joints_to_radians(values) -> dict[str, float]:
    """Six LeRobot values (five in degrees, gripper 0-100) -> URDF joint name -> radians."""
    values = list(values)
    if len(values) != len(JOINTS):
        raise ValueError(f"Il faut {len(JOINTS)} valeurs, reçu {len(values)}.")
    angles = {name: math.radians(value) for name, value in zip(JOINTS[:-1], values[:-1])}
    lower, upper = GRIPPER_LIMITS_RAD
    angles["gripper"] = lower + (upper - lower) * values[-1] / 100.0
    return angles
