"""The SO-101 arm as the twin sees it: LeRobot joint values -> angles of the URDF (`so101_new_calib.urdf`).

LeRobot (`use_degrees=True`) gives the five arm joints in degrees from the middle of their recorded range, which is
only roughly the zero of the "new calibration" URDF: `scripts/fit_arm_pose.py` measures the difference (calibration/twin/
arm_base.json) and the page adds it. The gripper is a percentage of the travel recorded at calibration.
"""

from __future__ import annotations

import math

JOINTS = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper")
# Gripper: the calibration of this arm records 132 degrees between closed and fully open (1504 motor steps out of 4096),
# i.e. 1.32 degrees per percent. On the 3D model the jaws are 29 mm apart at about 11 degrees (the circle piece is 29 mm
# wide and is held at 14.4 %), which puts the closed jaws at -8 degrees (they touch at about -10 degrees).
GRIPPER_DEG_PER_PERCENT = 1.322
GRIPPER_CLOSED_DEG = -8.0


def joints_to_radians(values) -> dict[str, float]:
    """Six LeRobot values (five in degrees, gripper 0-100) -> URDF joint name -> radians."""
    values = list(values)
    if len(values) != len(JOINTS):
        raise ValueError(f"Il faut {len(JOINTS)} valeurs, reçu {len(values)}.")
    angles = {name: math.radians(value) for name, value in zip(JOINTS[:-1], values[:-1])}
    angles["gripper"] = math.radians(GRIPPER_CLOSED_DEG + GRIPPER_DEG_PER_PERCENT * values[-1])
    return angles
