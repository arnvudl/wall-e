import numpy as np
import pytest

from robot_control.twin.dynamics import GraspTracker, Servo, in_zone


def test_a_servo_goes_towards_the_order_without_overshooting():
    servo = Servo(np.zeros(6))
    order = np.array([30.0, -20.0, 10.0, 5.0, 0.0, 20.0])
    states = [servo.step(order).copy() for _ in range(60)]
    assert np.allclose(states[-1], order, atol=0.1)                       # it gets there
    gaps = np.abs(np.array(states) - order)
    assert (np.diff(gaps, axis=0) <= 1e-9).all()                          # and never gets further away: first order, no overshoot


def test_a_servo_lags_behind_a_moving_order_like_the_real_one():
    servo = Servo(np.zeros(6))
    follower = []
    for t in range(60):
        order = np.full(6, 2.0 * t)                                       # a steady 2 degrees per frame
        follower.append(servo.step(order)[1])
    lag_frames = (2.0 * 59 - follower[-1]) / 2.0
    assert 2.0 < lag_frames < 6.0                                         # the real arm trails by about 3 to 4 frames (measured)


def test_the_pan_and_roll_servos_wait_one_frame_before_reacting():
    servo = Servo(np.zeros(6))
    first = servo.step(np.full(6, 10.0)).copy()
    assert first[0] == 0.0 and first[4] == 0.0                            # delay of one frame (fitted on the recordings)
    assert first[1] > 0.0 and first[2] > 0.0


def test_the_gripper_cannot_close_further_than_the_piece_it_holds():
    servo = Servo(np.array([0, 0, 0, 0, 0, 25.0]))
    for _ in range(80):
        servo.step(np.array([0, 0, 0, 0, 0, 0.0]), gripper_floor=14.4)
    assert servo.state[5] == pytest.approx(14.4, abs=1e-6)


def piece_at(x, y):
    return np.array([x, y, 0.0067])


def test_the_gripper_takes_a_piece_when_it_closes_on_it():
    grasp = GraspTracker(shape="circle")
    tip = np.array([0.20, -0.15, 0.012])
    assert not grasp.update(tip, opening=25.0, order=25.0, piece_xy=(0.2, -0.15)).holding       # open: nothing yet
    state = grasp.update(tip, opening=14.6, order=0.0, piece_xy=(0.2, -0.15))
    assert state.holding and state.gripper_floor == pytest.approx(14.4, abs=0.1)


def test_the_gripper_does_not_take_a_piece_that_is_far_away():
    grasp = GraspTracker(shape="circle")
    state = grasp.update(np.array([0.30, -0.15, 0.012]), opening=14.6, order=0.0, piece_xy=(0.2, -0.15))
    assert not state.holding


def test_a_held_piece_follows_the_tip_and_falls_when_the_gripper_opens():
    grasp = GraspTracker(shape="circle")
    grasp.update(np.array([0.2, -0.15, 0.012]), opening=14.6, order=0.0, piece_xy=(0.2, -0.15))
    carried = grasp.update(np.array([0.4, -0.12, 0.05]), opening=14.6, order=0.0, piece_xy=(0.2, -0.15))
    assert carried.holding and carried.piece_xy == pytest.approx((0.4, -0.12)) and carried.piece_z > 0.02
    dropped = grasp.update(np.array([0.4, -0.12, 0.05]), opening=25.0, order=25.0, piece_xy=carried.piece_xy)
    assert not dropped.holding and dropped.piece_z == 0.0 and dropped.piece_xy == pytest.approx((0.4, -0.12))


def test_the_exchange_zone_is_the_inside_of_the_right_square():
    assert in_zone((0.48, -0.12), {"x": [0.435, 0.540], "y": [-0.176, -0.071]})
    assert not in_zone((0.40, -0.12), {"x": [0.435, 0.540], "y": [-0.176, -0.071]})


def test_an_empty_closed_gripper_does_not_take_a_piece_it_is_passing_over():
    grasp = GraspTracker(shape="circle")
    state = grasp.update(np.array([0.2, -0.15, 0.012]), opening=0.5, order=0.0, piece_xy=(0.2, -0.15))
    assert not state.holding                                           # a 29 mm piece cannot be inside a closed gripper


def test_the_exchange_zone_of_the_cell_is_the_one_bounded_by_the_printed_lines():
    from robot_control.twin.scene import load_scene

    zone = load_scene()["zones"]["exchange"]
    assert in_zone((0.49, -0.14), zone)
    assert not in_zone((0.49, -0.07), zone)         # the tape square drawn there reaches up to -0.071 but the zone stops at the line


def test_the_gripper_takes_the_piece_as_it_crosses_the_pieces_width_while_still_closing():
    grasp = GraspTracker(shape="circle")
    tip = np.array([0.2, -0.15, 0.012])
    # the operator is still closing (order 12): the jaws, free in the simulator, reach the piece's width and must stop on it
    assert grasp.update(tip, opening=22.0, order=12.0, piece_xy=(0.2, -0.15)).holding is False
    assert grasp.update(tip, opening=15.3, order=12.0, piece_xy=(0.2, -0.15)).holding is True


def test_a_gripper_that_is_opening_does_not_take_the_piece():
    grasp = GraspTracker(shape="circle")
    state = grasp.update(np.array([0.2, -0.15, 0.012]), opening=15.0, order=28.0, piece_xy=(0.2, -0.15))
    assert not state.holding
