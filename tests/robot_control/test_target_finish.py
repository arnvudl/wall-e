"""v4: the model approaches, the end of the grasp is computed (target/finish.py), without the arm."""

import json

import numpy as np
import pytest

from robot_control.target.drops import DropPath
from robot_control.target.finish import (CLOSE_RAMP_TICKS, CLOSE_TICKS, FINISH_MAX_GAP_DEG, GraspFinish, finish_target_for)
from robot_control.target.trial import V2Trial

DROP = DropPath("case_1_1", np.tile(np.array([10.0, -20.0, 30.0, 40.0, 0.0, 0.0]), (20, 1)), 10, np.zeros(3), "X 1")
ARM = np.array([20.0, 10.0, 30.0, 60.0, 5.0])


class LinearArm:
    """Tool point straight from three joints (1 degree = 1 mm): enough for the rise above the piece."""

    def tool_point(self, state):
        state = np.asarray(state, float)
        return np.array([state[1], state[2], state[3]]) / 1000.0


def _state(opening, joints=ARM):
    return np.r_[joints, opening]


def _model_until_closing(trial, closing_order=12.0):
    """The model opens the gripper over the piece, then starts to close it."""
    trial.after_model(0, _state(30.0), _state(30.0))
    return trial.after_model(1, _state(28.0), _state(closing_order))


def test_explicit_off_the_model_closes_the_gripper_itself():
    trial = V2Trial(DROP, target=ARM[:4], finish_mode="off")
    order = _model_until_closing(trial)
    assert trial.phase == "modele" and order[5] == 12.0


def test_firm_grip_holds_the_arm_where_the_model_brought_it_and_closes_fully():
    trial = V2Trial(DROP, target=ARM[:4])
    order = _model_until_closing(trial)
    assert trial.phase == "fin" and trial.finisher.mode == "serrage"
    orders = [order] + [trial.finish_step(2 + k, _state(28.0)) for k in range(CLOSE_RAMP_TICKS + 1)]
    assert all(np.allclose(o[:5], ARM) for o in orders)            # the arm does not move
    assert orders[-1][5] == 0.0                                      # fully closed after the ramp ...
    assert all(a[5] >= b[5] for a, b in zip(orders, orders[1:]))     # ... without ever opening


def test_firm_grip_on_the_piece_goes_to_the_drop():
    trial = V2Trial(DROP, target=ARM[:4], finish_mode="serrage")
    _model_until_closing(trial)
    tick = 2
    while trial.phase == "fin":
        trial.finish_step(tick, _state(14.0))                       # the jaws stop on the piece
        tick += 1
        assert tick < 40
    assert trial.phase == "depose" and trial.outcome == "depose" and trial.grasp_tick is not None


def test_firm_grip_on_nothing_is_a_miss_with_the_safe_retreat():
    trial = V2Trial(DROP, target=ARM[:4], finish_mode="serrage")
    _model_until_closing(trial)
    tick = 2
    while trial.phase == "fin":
        opening = max(0.5, 28.0 - 4.0 * (tick - 2))
        trial.finish_step(tick, _state(opening))
        tick += 1
        assert tick < 60
    assert trial.phase == "retour" and trial.outcome == "echec"
    assert "rien" in trial.reason


def test_a_gripper_that_never_closes_ends_the_try_instead_of_waiting():
    trial = V2Trial(DROP, target=ARM[:4], finish_mode="serrage")
    _model_until_closing(trial)
    for tick in range(2, 2 + CLOSE_RAMP_TICKS + CLOSE_TICKS + 5):
        if trial.phase != "fin":
            break
        trial.finish_step(tick, _state(25.0))                       # blocked wide open (not a piece held)
    assert trial.phase == "retour" and "non tenue" in trial.reason


def test_geometric_finish_rises_moves_above_the_computed_posture_then_goes_down():
    target = ARM[:4] + np.array([3.0, -4.0, 5.0, 2.0])
    finish = GraspFinish(_state(26.0), _state(26.0), target, LinearArm())
    assert finish.mode == "geometrie"
    path = finish.path
    tips = np.array([LinearArm().tool_point(p)[2] for p in path])
    assert tips.max() > LinearArm().tool_point(_state(26.0))[2] + 0.015      # it rises about 2 cm first
    assert np.allclose(path[-1][:4], target, atol=1e-6)                       # and ends on the computed posture
    assert np.isclose(path[-1][4], ARM[4]) and path[-1][5] >= 25.0             # roll kept, gripper open while it moves


def test_the_settle_corrects_a_servo_that_stops_short_of_its_order():
    target = ARM[:4] + np.array([2.0, 2.0, 2.0, 2.0])
    finish = GraspFinish(_state(26.0), _state(26.0), target, LinearArm())
    state = _state(26.0).copy()
    for _ in range(len(finish.path) + 40):
        order = finish.order(state)
        state = order.copy()
        state[1:3] -= 1.5                                           # lift and elbow sag 1.5 degrees under their order
        if finish.closing:
            break
    assert finish.closing                                           # the settle ended, the grip started
    assert np.max(np.abs(state[:4] - target)) <= 1.0                # the measured joints are on the computed posture


def test_geometric_finish_is_refused_when_the_model_is_far_from_the_computed_posture():
    target = ARM[:4] + np.array([FINISH_MAX_GAP_DEG + 5.0, 0, 0, 0])
    finish = GraspFinish(_state(26.0), _state(26.0), target, LinearArm())
    assert finish.mode == "serrage" and "refusée" in finish.note and len(finish.path) == 0


def test_geometric_finish_in_the_trial_uses_the_target_and_notes_it(monkeypatch):
    import robot_control.target.trial as trial_module

    monkeypatch.setattr(trial_module, "_kinematics", lambda: LinearArm())
    trial = V2Trial(DROP, finish_mode="geometrie", finish_target=ARM[:4] + 1.0)
    _model_until_closing(trial)
    assert trial.phase == "fin" and trial.finisher.mode == "geometrie" and "géométrie" in trial.finish_note


class FakeTranslator:
    def __init__(self, covered=True):
        self.covered = covered

    def covers(self, xy):
        return self.covered

    def predict(self, xy):
        return np.array([[1.0, 2.0, 3.0, 4.0]])


def test_the_computed_posture_is_used_only_beyond_200_mm_and_inside_the_translator_area():
    near, note = finish_target_for((0.15, 0.0), FakeTranslator(), (0.0, 0.0))
    assert near is None and "150 mm" in note
    outside, note = finish_target_for((0.30, 0.0), FakeTranslator(covered=False), (0.0, 0.0))
    assert outside is None and "hors" in note
    far, note = finish_target_for((0.30, 0.0), FakeTranslator(), (0.0, 0.0))
    assert far.tolist() == [1.0, 2.0, 3.0, 4.0]


def test_the_page_setting_is_firm_grip_by_default_and_only_takes_the_three_modes():
    from robot_control.auto.runtime import EXTRA_DEFAULTS, validate_settings

    assert EXTRA_DEFAULTS["finish"] == "serrage"
    base = {"noise_scale": 0.55, "near_noise_scale": None, "num_steps": 10, "inference": "async"}
    assert validate_settings(base)["finish"] == "serrage"
    assert validate_settings({**base, "finish": "off"})["finish"] == "off"
    assert validate_settings({**base, "finish": "geometrie"})["finish"] == "geometrie"
    with pytest.raises(ValueError):
        validate_settings({**base, "finish": "toujours"})


def test_the_session_falls_back_to_the_firm_grip_when_the_computed_posture_is_unavailable(tmp_path, monkeypatch):
    from robot_control.auto.chunker import LiveChunker
    from robot_control.auto.session import Bridge, SessionLoop
    import robot_control.target.ik_translator as ik

    def broken(kind=None):
        raise FileNotFoundError("traducteur_v3.json manque")

    monkeypatch.setattr(ik, "load_translator", broken)
    control = tmp_path / "control.json"
    control.write_text(json.dumps({"run": True}))
    lines = []
    chunker = LiveChunker(lambda frame: np.tile(np.array([1.0, 2, 3, 4, 5, 6]), (50, 1)), "sync", chunk=50)
    loop = SessionLoop(Bridge(), lambda *args, **kwargs: (V2Trial(DROP), "scene"), chunker, wants_target=False,
                       control_file=control, log=lines.append, finish_ticks=2)
    loop.finish_mode = "geometrie"
    trial = V2Trial(DROP)
    loop._prepare_finish(trial, (0.3, -0.1))
    assert trial.finish_mode == "geometrie" and trial.finish_target is None
    assert "serrage seul" in trial.finish_note and any("v4" in line for line in lines)


# Review of 25/11: v4 takes over only near the target posture, and never closes on an unreached posture.

def test_firm_grip_does_not_take_over_far_from_the_target_posture():
    trial = V2Trial(DROP, target=ARM[:4] + np.array([60.0, 0, 0, 0]), finish_mode="serrage")
    order = _model_until_closing(trial)
    assert trial.phase == "modele" and order[5] == 12.0            # the model goes on with its own orders


def test_firm_grip_does_not_take_over_without_any_target_posture():
    trial = V2Trial(DROP, finish_mode="serrage")
    order = _model_until_closing(trial)
    assert trial.phase == "modele" and order[5] == 12.0
    assert "pas de posture cible" in trial.finish_note


def test_geometric_finish_never_closes_on_a_posture_it_did_not_reach():
    target = ARM[:4] + np.array([2.0, 2.0, 2.0, 2.0])
    trial = V2Trial(DROP, target=ARM[:4], finish_mode="geometrie", finish_target=target, retreat_lift_m=0)
    trial.after_model(0, _state(30.0), _state(30.0))
    trial.finisher = GraspFinish(_state(28.0), _state(28.0), target, LinearArm())
    trial.phase = "fin"
    stuck = _state(28.0, ARM)                                       # the joints stay 2 degrees away (10 in the review)
    stuck[1] += 10.0
    orders = []
    for tick in range(2, 200):
        if trial.phase != "fin":
            break
        orders.append(trial.finish_step(tick, stuck))
    assert trial.phase == "retour" and "posture non atteinte" in trial.reason
    assert min(o[5] for o in orders) >= 25.0                        # the gripper was never closed
