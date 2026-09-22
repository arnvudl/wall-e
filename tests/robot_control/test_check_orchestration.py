from robot_control.hardware.bus import MockBus, MotorCalibration
from robot_control.modes.check import run_check


def _nominal_bus():
    calibration = {
        "shoulder_pan": MotorCalibration(homing_offset=0, range_min=0, range_max=4000),
    }
    return MockBus(initial_positions={"shoulder_pan": 0}, calibration=calibration)


def test_report_passes_when_everything_is_within_tolerance():
    bus = _nominal_bus()
    reference_calibration = bus.read_calibration()

    report = run_check(
        bus, reference_calibration=reference_calibration, tolerance=20, step=500, sleep=lambda s: None
    )

    assert report.passed is True
    assert report.failures == []


def test_report_fails_and_lists_the_reason_when_raw_position_is_out_of_range():
    bus = MockBus(
        initial_positions={"shoulder_pan": 5000},
        calibration={"shoulder_pan": MotorCalibration(homing_offset=0, range_min=0, range_max=4000)},
    )
    reference_calibration = bus.read_calibration()

    report = run_check(
        bus, reference_calibration=reference_calibration, tolerance=20, step=500, sleep=lambda s: None
    )

    assert report.passed is False
    assert any(f.motor == "shoulder_pan" for f in report.failures)
