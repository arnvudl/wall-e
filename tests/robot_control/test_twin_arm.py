import math

import pytest

from robot_control.twin.arm import JOINTS, GRIPPER_LIMITS_RAD, joints_to_radians


def test_the_six_joints_are_the_motors_of_the_arm_in_order():
    assert JOINTS == ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper")


def test_arm_joints_go_from_degrees_to_radians():
    values = joints_to_radians([90.0, -45.0, 0.0, 180.0, 10.0, 50.0])
    assert values["shoulder_pan"] == pytest.approx(math.pi / 2)
    assert values["shoulder_lift"] == pytest.approx(-math.pi / 4)
    assert values["wrist_flex"] == pytest.approx(math.pi)


def test_the_gripper_is_a_percentage_of_its_travel():
    lower, upper = GRIPPER_LIMITS_RAD
    assert joints_to_radians([0, 0, 0, 0, 0, 0.0])["gripper"] == pytest.approx(lower)
    assert joints_to_radians([0, 0, 0, 0, 0, 100.0])["gripper"] == pytest.approx(upper)
    assert joints_to_radians([0, 0, 0, 0, 0, 50.0])["gripper"] == pytest.approx((lower + upper) / 2)


def test_a_wrong_number_of_values_is_refused():
    with pytest.raises(ValueError):
        joints_to_radians([0.0] * 5)
