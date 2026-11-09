import numpy as np

from robot_control.twin.grasps import GraspPoint, fit_arm_pose, grasp_frames


def series(hold_frames=30, width=14.5):
    """Gripper state / action of one pick and place: closed and idle, opens, closes on the piece, holds, opens to release."""
    action = np.r_[np.zeros(20), np.full(10, 28.0), np.zeros(hold_frames), np.full(10, 28.0), np.zeros(15)]
    state = np.r_[np.full(20, 0.5), np.full(10, 28.0), np.full(hold_frames, width), np.full(10, 28.0), np.full(15, 0.5)]
    rows = np.zeros((len(action), 6))
    rows[:, 5] = state
    actions = rows.copy(); actions[:, 5] = action
    return rows, actions


def test_the_pick_and_the_release_are_found_inside_the_hold():
    state, action = series()
    pick, release = grasp_frames(state, action)
    assert 30 <= pick < release < 60            # the piece is held from frame 30 to 59
    assert release - pick >= 15


def test_every_piece_shape_is_held_at_its_own_width():
    for width in (11.9, 13.0, 13.9, 14.4):
        state, action = series(width=width)
        assert grasp_frames(state, action) is not None


def test_the_gripper_closing_through_the_holding_range_is_not_a_hold():
    state, action = series(hold_frames=0)
    closing = np.linspace(28.0, 0.5, 12)               # the order is already "closed", the gripper is still moving
    state[30:42, 5] = closing
    action[30:42, 5] = 0.0
    assert grasp_frames(state, action) is None


def test_an_episode_without_a_grasp_gives_nothing():
    state, action = series(hold_frames=2)
    assert grasp_frames(state, action) is None
    state, action = series()
    state[:, 5] = 0.5                           # the gripper never blocked on anything
    assert grasp_frames(state, action) is None


def toy_forward(theta, state):
    """A two-link planar arm on a base that stands at (x, y) and looks along `yaw`; joint zero offsets and a tool offset."""
    x, y, yaw = theta[0], theta[1], np.radians(theta[2])
    a, b = np.radians(np.asarray(state[:2], float) + theta[3:5])
    reach = 0.15 * np.cos(a) + 0.12 * np.cos(a + b) + theta[8]
    height = 0.15 * np.sin(a) + 0.12 * np.sin(a + b) + theta[9]
    return np.array([x + reach * np.cos(yaw), y + reach * np.sin(yaw), 0.05 + height])


def test_base_and_joint_offsets_are_recovered_from_grasp_points():
    truth = np.zeros(11); truth[:5] = (0.28, 0.02, -96.0, 4.0, -9.0); truth[8:10] = (0.004, -0.003)
    rng = np.random.default_rng(1)
    points = []
    for _ in range(40):
        state = np.r_[rng.uniform(-60, 60, 2), np.zeros(4)]
        points.append(GraspPoint(state=state, target=toy_forward(truth, state) + rng.normal(0, 0.001, 3)))
    start = np.zeros(11); start[:3] = (0.30, 0.0, -90.0)

    fit = fit_arm_pose(points, toy_forward, start)

    # The base position along the arm's heading cannot be told apart from a tool offset in the same direction (the two
    # add up), so only the sum is checked tightly.
    assert np.allclose(fit.theta[:2], truth[:2], atol=0.007)
    assert np.allclose(fit.theta[3:5], truth[3:5], atol=1.0)       # degrees
    assert fit.rms_mm < 3.0 and fit.rms_before_mm > 20.0


def test_a_coloured_piece_is_located_on_the_table_from_the_top_camera():
    import cv2

    from robot_control.twin.camera import Camera
    from robot_control.twin.grasps import ORANGE, piece_position
    from tests.robot_control.test_twin_camera import look_at

    rvec, tvec = look_at((0.18, -0.19, 0.86), (0.18, -0.19, 0.0), up=(0.0, 1.0, 0.0))
    camera = Camera(f=639.0, k1=0.03, rvec=rvec, tvec=tvec)
    world = np.array([[0.12, -0.20, 0.0067]])
    u, v = camera.project(world)[0]
    image = np.full((360, 640, 3), (60, 90, 30), np.uint8)                       # dark green mat (BGR)
    cv2.circle(image, (int(round(u)), int(round(v))), 14, (20, 140, 255), -1)    # orange disc
    cv2.circle(image, (20, 20), 14, (20, 140, 255), -1)                          # another orange thing, off the mat

    found = piece_position(image, camera, ORANGE, z=0.0067)

    assert found is not None and np.allclose(found, world[0, :2], atol=0.002)
    assert piece_position(np.full((360, 640, 3), (60, 90, 30), np.uint8), camera, ORANGE, z=0.0067) is None


def test_red_is_found_on_both_sides_of_the_hue_circle():
    import cv2

    from robot_control.twin.camera import Camera
    from robot_control.twin.grasps import RED, piece_position
    from tests.robot_control.test_twin_camera import look_at

    rvec, tvec = look_at((0.18, -0.19, 0.86), (0.18, -0.19, 0.0), up=(0.0, 1.0, 0.0))
    camera = Camera(f=639.0, k1=0.0, rvec=rvec, tvec=tvec)
    for bgr in ((30, 30, 220), (60, 20, 220)):                   # red leaning to orange, red leaning to magenta
        world = np.array([[0.2, -0.2, 0.0067]])
        u, v = camera.project(world)[0]
        image = np.full((360, 640, 3), (60, 90, 30), np.uint8)
        cv2.circle(image, (int(round(u)), int(round(v))), 12, bgr, -1)
        assert piece_position(image, camera, RED, z=0.0067) is not None


def test_a_star_caught_by_one_point_is_held_too():
    from robot_control.twin.grasps import grasp_frames

    frames = 120
    state, action = np.zeros((frames, 6)), np.zeros((frames, 6))
    action[:, 5] = 30.0
    state[:, 5] = 30.0
    action[40:90, 5] = 0.0
    state[43:90, 5] = 7.5                 # blocked at 7.5 % by the point of the star
    state[40:43, 5] = [20.0, 12.0, 8.0]
    assert grasp_frames(state, action) is not None
    state[43:90, 5] = 0.5                 # closed on nothing
    assert grasp_frames(state, action) is None


def test_a_leader_not_squeezed_to_the_end_still_holds_the_piece():
    from robot_control.twin.grasps import grasp_frames

    state, action = np.full((120, 6), 25.0), np.full((120, 6), 25.0)
    action[40:90, 5] = 7.0                # the operator stops squeezing at 7 %
    state[40:90, 5] = 14.0                # the piece blocks the jaws at 14 %
    assert grasp_frames(state, action) is not None
    state[40:90, 5] = 7.5                 # jaws where they were told to go: nothing between them
    assert grasp_frames(state, action) is None
