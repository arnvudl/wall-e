"""fit_arm_pose accepts the optional sag terms theta[11:14] and recovers a known one on a toy arm."""
import numpy as np

from robot_control.twin.grasps import GraspPoint, fit_arm_pose


def toy_forward(theta, state):
    # tip = (x + r cos, y + r sin, sag) where the sag grows with the "reach" r like a gravity torque
    r = state[0]
    return np.array([theta[0] + r, theta[1], theta[11] * 0.1 * r ** 2])


def test_recovers_sag_term():
    states = [np.array([r, 0, 0, 0, 0, 0]) for r in np.linspace(0.1, 0.3, 12)]
    true = np.array([0.1, 0.2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2.0, 0, 0])
    points = [GraspPoint(s, toy_forward(true, s)) for s in states]
    start = np.array([0.1, 0.2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.5, 0.0, 0.0])
    fit = fit_arm_pose(points, toy_forward, start, sag_sigma=100.0)
    assert abs(fit.theta[11] - 2.0) < 0.1
    assert fit.rms_mm < 0.5


def test_old_eleven_parameter_theta_still_works():
    states = [np.array([r, 0, 0, 0, 0, 0]) for r in np.linspace(0.1, 0.3, 5)]
    points = [GraspPoint(s, np.array([0.1 + s[0], 0.2, 0.0])) for s in states]
    fit = fit_arm_pose(points, lambda t, s: np.array([t[0] + s[0], t[1], 0.0]), np.array([0.0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]))
    assert fit.rms_mm < 1.0
