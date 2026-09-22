"""Reads the calibration profile written by LeRobot's `robot.calibrate()` /
`lerobot-calibrate`, so `check` can compare live readings against it."""

from __future__ import annotations

import json
from pathlib import Path

from robot_control.hardware.bus import MotorCalibration


def load_reference_calibration(path: Path) -> dict[str, MotorCalibration]:
    raw = json.loads(path.read_text())
    return {
        motor: MotorCalibration(
            homing_offset=fields["homing_offset"],
            range_min=fields["range_min"],
            range_max=fields["range_max"],
            id=fields.get("id"),
            drive_mode=fields.get("drive_mode"),
        )
        for motor, fields in raw.items()
    }
