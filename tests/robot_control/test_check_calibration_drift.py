from robot_control.hardware.bus import MotorCalibration
from robot_control.modes.check import compare_to_reference_calibration


def test_no_failures_when_live_calibration_matches_reference_within_tolerance():
    reference = {"shoulder_pan": MotorCalibration(homing_offset=100, range_min=0, range_max=4000)}
    live = {"shoulder_pan": MotorCalibration(homing_offset=105, range_min=3, range_max=3998)}

    failures = compare_to_reference_calibration(live, reference, tolerance=20)

    assert failures == []


def test_failure_when_homing_offset_drifts_beyond_tolerance():
    reference = {"wrist_roll": MotorCalibration(homing_offset=100, range_min=0, range_max=4000)}
    live = {"wrist_roll": MotorCalibration(homing_offset=142, range_min=0, range_max=4000)}

    failures = compare_to_reference_calibration(live, reference, tolerance=20)

    assert len(failures) == 1
    assert failures[0].motor == "wrist_roll"
    assert "142" in failures[0].detail
    assert "100" in failures[0].detail
