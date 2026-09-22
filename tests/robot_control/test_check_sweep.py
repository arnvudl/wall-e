from robot_control.hardware.bus import MockBus
from robot_control.modes.check import sweep_motor_and_detect_anomalies


def test_no_failures_when_motor_tracks_commands_and_reaches_both_bounds():
    bus = MockBus(initial_positions={"elbow_flex": 0})

    failures = sweep_motor_and_detect_anomalies(
        bus, motor="elbow_flex", range_min=0, range_max=4000, step=500
    )

    assert failures == []


def test_detects_inversion_when_a_step_moves_backward():
    # Motor 5's cable is reversed: one step in the middle of the sweep moves backward.
    def flaky_backward(motor: str, commanded: int) -> int:
        return 400 if commanded == 1500 else commanded

    bus = MockBus(initial_positions={"wrist_roll": 0}, write_behavior=flaky_backward)

    failures = sweep_motor_and_detect_anomalies(
        bus, motor="wrist_roll", range_min=0, range_max=4000, step=500
    )

    assert any("inversion" in f.detail for f in failures)
    assert all(f.motor == "wrist_roll" for f in failures)


def test_detects_jump_when_reading_deviates_far_from_commanded_position():
    def sticky_then_jump(motor: str, commanded: int) -> int:
        return 3500 if commanded == 1500 else commanded

    bus = MockBus(initial_positions={"gripper": 0}, write_behavior=sticky_then_jump)

    failures = sweep_motor_and_detect_anomalies(
        bus, motor="gripper", range_min=0, range_max=4000, step=500
    )

    assert any("à-coup" in f.detail for f in failures)


def test_detects_bound_not_reached_when_motor_is_stuck():
    def stuck_past_3000(motor: str, commanded: int) -> int:
        return min(commanded, 3000)

    bus = MockBus(initial_positions={"shoulder_lift": 0}, write_behavior=stuck_past_3000)

    failures = sweep_motor_and_detect_anomalies(
        bus, motor="shoulder_lift", range_min=0, range_max=4000, step=500
    )

    assert any("n'a pas atteint" in f.detail for f in failures)
