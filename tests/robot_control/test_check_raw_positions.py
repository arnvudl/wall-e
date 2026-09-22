from robot_control.modes.check import check_raw_positions


def test_no_failures_when_all_positions_are_within_encoder_range():
    positions = {"shoulder_pan": 0, "elbow_flex": 2048, "gripper": 4095}

    failures = check_raw_positions(positions, resolution=4096)

    assert failures == []


def test_failure_when_a_position_is_outside_the_encoder_range():
    positions = {"shoulder_pan": 2048, "wrist_roll": 4200}

    failures = check_raw_positions(positions, resolution=4096)

    assert len(failures) == 1
    assert failures[0].motor == "wrist_roll"
