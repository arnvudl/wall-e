import json

from robot_control.hardware.bus import MotorCalibration
from robot_control.hardware.calibration_store import load_reference_calibration


def test_load_reference_calibration_parses_lerobot_calibration_json(tmp_path):
    calibration_path = tmp_path / "my_awesome_follower_arm.json"
    calibration_path.write_text(
        json.dumps(
            {
                "shoulder_pan": {
                    "id": 1,
                    "drive_mode": 0,
                    "homing_offset": 10,
                    "range_min": 0,
                    "range_max": 4000,
                },
                "gripper": {
                    "id": 6,
                    "drive_mode": 0,
                    "homing_offset": -5,
                    "range_min": 1500,
                    "range_max": 3200,
                },
            }
        )
    )

    calibration = load_reference_calibration(calibration_path)

    assert calibration["shoulder_pan"] == MotorCalibration(
        homing_offset=10, range_min=0, range_max=4000, id=1, drive_mode=0
    )
    assert calibration["gripper"].range_max == 3200
