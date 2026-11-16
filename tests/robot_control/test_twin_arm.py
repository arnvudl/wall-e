import math

import pytest

from robot_control.twin.arm import GRIPPER_CLOSED_DEG, GRIPPER_DEG_PER_PERCENT, JOINTS, joints_to_radians


def test_the_six_joints_are_the_motors_of_the_arm_in_order():
    assert JOINTS == ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper")


def test_arm_joints_go_from_degrees_to_radians():
    values = joints_to_radians([90.0, -45.0, 0.0, 180.0, 10.0, 50.0])
    assert values["shoulder_pan"] == pytest.approx(math.pi / 2)
    assert values["shoulder_lift"] == pytest.approx(-math.pi / 4)
    assert values["wrist_flex"] == pytest.approx(math.pi)


def test_the_gripper_opens_by_the_degrees_of_its_calibrated_travel():
    closed = joints_to_radians([0, 0, 0, 0, 0, 0.0])["gripper"]
    wider = joints_to_radians([0, 0, 0, 0, 0, 10.0])["gripper"]
    assert closed == pytest.approx(math.radians(GRIPPER_CLOSED_DEG))
    assert math.degrees(wider - closed) == pytest.approx(10 * GRIPPER_DEG_PER_PERCENT)


def test_the_circle_piece_is_held_where_the_jaws_are_29_mm_apart():
    """Measured on the model: the jaws are 29 mm apart at about 11 degrees; the circle (29 mm) is held at 14.4 %."""
    held = math.degrees(joints_to_radians([0, 0, 0, 0, 0, 14.4])["gripper"])
    assert held == pytest.approx(11.0, abs=1.5)


def test_a_wrong_number_of_values_is_refused():
    with pytest.raises(ValueError):
        joints_to_radians([0.0] * 5)
