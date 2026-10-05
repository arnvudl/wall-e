from robot_control.hardware.bus import MockBus
from robot_control.modes.check import sweep_motor_and_detect_anomalies


def test_no_failures_when_motor_tracks_commands_and_reaches_both_bounds():
    bus = MockBus(initial_positions={"elbow_flex": 0})

    failures = sweep_motor_and_detect_anomalies(
        bus, motor="elbow_flex", range_min=0, range_max=4000, step=500, sleep=lambda s: None
    )

    assert failures == []


def test_waits_for_the_motor_to_settle_after_each_commanded_step():
    # A real servo needs time to physically reach a goal position: reading
    # back immediately after writing would just see the old position and
    # wrongly report a jump/inversion. The sweep must pause between the two.
    bus = MockBus(initial_positions={"elbow_flex": 0})
    sleep_calls: list[float] = []

    sweep_motor_and_detect_anomalies(
        bus,
        motor="elbow_flex",
        range_min=0,
        range_max=1000,
        step=500,
        settle_time_s=0.3,
        sleep=sleep_calls.append,
    )

    assert sleep_calls == [0.3, 0.3, 0.3]


def test_detects_inversion_when_a_step_moves_backward():
    # Motor 5's cable is reversed: one step in the middle of the sweep moves backward.
    def flaky_backward(motor: str, commanded: int) -> int:
        return 400 if commanded == 1500 else commanded

    bus = MockBus(initial_positions={"wrist_roll": 0}, write_behavior=flaky_backward)

    failures = sweep_motor_and_detect_anomalies(
        bus, motor="wrist_roll", range_min=0, range_max=4000, step=500, sleep=lambda s: None
    )

    assert any("inversion" in f.detail for f in failures)
    assert all(f.motor == "wrist_roll" for f in failures)


def test_detects_jump_when_reading_deviates_far_from_commanded_position():
    def sticky_then_jump(motor: str, commanded: int) -> int:
        return 3500 if commanded == 1500 else commanded

    bus = MockBus(initial_positions={"gripper": 0}, write_behavior=sticky_then_jump)

    failures = sweep_motor_and_detect_anomalies(
        bus, motor="gripper", range_min=0, range_max=4000, step=500, sleep=lambda s: None
    )

    assert any("à-coup" in f.detail for f in failures)


def test_detects_bound_not_reached_when_motor_is_stuck():
    def stuck_past_3000(motor: str, commanded: int) -> int:
        return min(commanded, 3000)

    bus = MockBus(initial_positions={"shoulder_lift": 0}, write_behavior=stuck_past_3000)

    failures = sweep_motor_and_detect_anomalies(
        bus, motor="shoulder_lift", range_min=0, range_max=4000, step=500, sleep=lambda s: None
    )

    assert any("n'a pas atteint" in f.detail for f in failures)


def _recording_bus(initial: int):
    commanded: list[int] = []

    def follow(motor: str, target: int) -> int:
        commanded.append(target)
        return target

    return MockBus(initial_positions={"elbow_flex": initial}, write_behavior=follow), commanded


def test_first_move_is_a_gentle_ramp_from_the_current_position_not_a_jump_to_the_bound():
    bus, commanded = _recording_bus(initial=2000)

    sweep_motor_and_detect_anomalies(
        bus, motor="elbow_flex", range_min=0, range_max=4000, step=500, sleep=lambda s: None
    )

    assert abs(commanded[0] - 2000) <= 500


def test_margin_keeps_every_command_away_from_the_mechanical_stops():
    bus, commanded = _recording_bus(initial=2000)

    failures = sweep_motor_and_detect_anomalies(
        bus, motor="elbow_flex", range_min=0, range_max=4000, step=500, margin=150, sleep=lambda s: None
    )

    assert min(commanded) >= 150
    assert max(commanded) <= 3850
    assert failures == []


def test_small_wiggle_accepts_a_joint_that_lags_behind_its_goal_under_load():
    # A wrist holding the gripper against gravity stops ~100 ticks short of its
    # goal: it responded, in the right direction, so the guard must not block.
    bus = MockBus(initial_positions={"wrist_flex": 3000}, write_behavior=lambda m, c: min(c, 3084))

    failures = sweep_motor_and_detect_anomalies(
        bus, motor="wrist_flex", range_min=2850, range_max=3185, step=100,
        sleep=lambda s: None, load_tolerant=True,
    )

    assert failures == []


def test_small_wiggle_still_fails_when_the_joint_does_not_move_at_all():
    bus = MockBus(initial_positions={"wrist_flex": 3000}, write_behavior=lambda m, c: 3000)

    failures = sweep_motor_and_detect_anomalies(
        bus, motor="wrist_flex", range_min=2850, range_max=3150, step=100,
        sleep=lambda s: None, load_tolerant=True,
    )

    assert len(failures) == 1
    assert "ne bouge pas" in failures[0].detail


def test_small_wiggle_near_a_stop_only_requires_moving_part_of_the_short_window():
    # Folded elbow resting near its calibrated stop: the wiggle window is clipped
    # to a few dozen ticks, so the joint cannot travel the usual 60.
    bus = MockBus(initial_positions={"elbow_flex": 1020}, write_behavior=lambda m, c: c - 20 if c > 1020 else c)

    failures = sweep_motor_and_detect_anomalies(
        bus, motor="elbow_flex", range_min=1000, range_max=1170, step=100,
        sleep=lambda s: None, margin=50, load_tolerant=True,
    )

    assert failures == []


def test_small_wiggle_accepts_a_joint_held_back_by_gravity_in_one_direction():
    # Elbow that only moves ~40 ticks on the wiggle but follows the leader fine.
    bus = MockBus(initial_positions={"elbow_flex": 2000}, write_behavior=lambda m, c: max(2000, min(c, 2043)))

    failures = sweep_motor_and_detect_anomalies(
        bus, motor="elbow_flex", range_min=1850, range_max=2150, step=100,
        sleep=lambda s: None, load_tolerant=True,
    )

    assert failures == []
