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


def test_small_amplitude_check_only_moves_each_joint_a_little_around_where_it_is():
    commanded: list[int] = []

    def follow(motor: str, target: int) -> int:
        commanded.append(target)
        return target

    calibration = {"shoulder_lift": MotorCalibration(homing_offset=0, range_min=0, range_max=4000)}
    bus = MockBus(initial_positions={"shoulder_lift": 2000}, calibration=calibration, write_behavior=follow)

    report = run_check(
        bus,
        reference_calibration=calibration,
        tolerance=20,
        step=50,
        amplitude=150,
        sleep=lambda s: None,
    )

    assert report.passed is True
    assert commanded, "the joint should still be exercised"
    assert min(commanded) >= 1850
    assert max(commanded) <= 2150


def test_small_amplitude_is_clipped_to_the_calibrated_range_near_a_stop():
    commanded: list[int] = []

    def follow(motor: str, target: int) -> int:
        commanded.append(target)
        return target

    calibration = {"gripper": MotorCalibration(homing_offset=0, range_min=1000, range_max=3000)}
    bus = MockBus(initial_positions={"gripper": 1020}, calibration=calibration, write_behavior=follow)

    run_check(
        bus, reference_calibration=calibration, tolerance=20, step=50, amplitude=150, margin=50,
        sleep=lambda s: None,
    )

    assert min(commanded) >= 1050
