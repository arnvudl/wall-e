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
