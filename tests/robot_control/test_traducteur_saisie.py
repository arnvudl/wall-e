import importlib.util
from pathlib import Path

import numpy as np

_spec = importlib.util.spec_from_file_location("traducteur_saisie", Path(__file__).parents[2] / "scripts" / "traducteur_saisie.py")
tr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tr)


def test_grasp_is_the_first_frame_where_the_closed_gripper_is_blocked_by_the_piece():
    state = np.zeros((6, 6)); action = np.zeros((6, 6))
    action[:, 5] = [25, 25, 5, 5, 5, 25]      # commanded: open, then closed, then open
    state[:, 5] = [25, 25, 3, 12, 12, 25]     # measured: closes freely once, then blocked at 12
    assert tr.grasp_frame(state, action) == 3


def test_no_grasp_when_the_gripper_never_holds_anything():
    state = np.zeros((4, 6)); action = np.zeros((4, 6))
    assert tr.grasp_frame(state, action) is None


def test_polynomial_translator_recovers_a_smooth_mapping_on_unseen_points():
    rng = np.random.default_rng(0)
    uv = rng.uniform([430, 140], [640, 310], size=(200, 2))
    q = np.stack([np.degrees(np.arctan2(uv[:, 1] - 480, uv[:, 0] - 320)), 0.1 * uv[:, 1], -0.05 * uv[:, 0], 0 * uv[:, 0], 0 * uv[:, 0]], axis=1)
    model = tr.fit_poly(uv[:150], q[:150], 3)
    err = np.abs(tr.predict(model, uv[150:], 3) - q[150:]).mean(axis=0)
    assert err[0] < 0.5 and err[1] < 0.1


_t8spec = importlib.util.spec_from_file_location("t8_propositions", Path(__file__).parents[2] / "scripts" / "t8_propositions.py")
t8 = importlib.util.module_from_spec(_t8spec)
_t8spec.loader.exec_module(t8)


def test_progress_rewards_the_chunk_that_gets_closest_to_the_target():
    q0 = np.zeros(6)
    target = np.array([30.0, 0, 0, 0])
    toward = np.zeros((1, 3, 6)); toward[0, :, 0] = [10, 20, 30]
    away = np.zeros((1, 3, 6)); away[0, :, 0] = [-10, -20, -30]
    assert t8.progress(toward, q0, target)[0] == 30
    assert t8.progress(away, q0, target)[0] < 0      # moving away is a negative progress


def test_destinations_and_multimodality():
    rho = np.array([[5.0, 0.0, 3.0, -1.0], [1.0, 4.0, 2.0, -2.0]])   # 2 pièces, 4 propositions
    dest = t8.destinations(rho)
    assert dest.tolist() == [0, 1, 0, -1]
    assert t8.multimodality(dest, 2) == 1 / 3
