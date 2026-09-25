from robot_control.hardware.chain import ExpectedMotor, diagnose_chain

EXPECTED = [
    ExpectedMotor("shoulder_pan", 1, 777),
    ExpectedMotor("shoulder_lift", 2, 777),
    ExpectedMotor("elbow_flex", 3, 777),
    ExpectedMotor("wrist_flex", 4, 777),
    ExpectedMotor("wrist_roll", 5, 777),
    ExpectedMotor("gripper", 6, 777),
]


def _all_found():
    return {m.id: 777 for m in EXPECTED}


def test_chain_is_ok_when_every_motor_answers_with_the_right_model():
    diagnosis = diagnose_chain(EXPECTED, _all_found())

    assert diagnosis.ok is True
    assert [s.found for s in diagnosis.statuses] == [True] * 6


def test_no_motor_answering_points_to_power_or_usb():
    diagnosis = diagnose_chain(EXPECTED, {})

    assert diagnosis.ok is False
    advice = " ".join(diagnosis.advice)
    assert "alimentation" in advice
    assert "USB" in advice


def test_missing_tail_of_the_chain_points_to_a_cable_break_after_the_last_found_motor():
    found = {1: 777, 2: 777, 3: 777}

    diagnosis = diagnose_chain(EXPECTED, found)

    advice = " ".join(diagnosis.advice)
    assert "elbow_flex" in advice
    assert "wrist_flex" in advice
    assert "câble" in advice


def test_missing_motors_between_found_ones_point_to_unconfigured_ids():
    # Same shape as the real failure: only motors 1 and 6 answered.
    found = {1: 777, 6: 777}

    diagnosis = diagnose_chain(EXPECTED, found)

    assert [s.name for s in diagnosis.statuses if not s.found] == [
        "shoulder_lift",
        "elbow_flex",
        "wrist_flex",
        "wrist_roll",
    ]
    assert "so101 motors" in " ".join(diagnosis.advice)
    assert "--setup" in " ".join(diagnosis.advice)


def test_wrong_model_number_is_reported():
    found = _all_found()
    found[3] = 1000

    diagnosis = diagnose_chain(EXPECTED, found)

    assert diagnosis.ok is False
    assert "elbow_flex" in " ".join(diagnosis.advice)
    assert "modèle" in " ".join(diagnosis.advice)
