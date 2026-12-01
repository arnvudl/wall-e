"""Firm grip for the new fingers: a gentle close, the "held" range measured per PC and per pair of fingers, one page setting.
Without the arm."""

import itertools
import json

import numpy as np
import pytest

from robot_control.auto.runtime import EXTRA_DEFAULTS, validate_settings
from robot_control.link.fingers import Fingers, FingersRefused, load_fingers, suggest
from robot_control.target.drops import DropPath
from robot_control.target.finish import CLOSE_RAMP_TICKS, STABILIZE_TICKS, ClosePlan, GraspFinish, close_plan
from robot_control.target.trial import GraspWatch, V2Trial

ARM = np.array([20.0, 10.0, 30.0, 60.0, 5.0])
DROP = DropPath("case_1_1", np.tile(np.array([10.0, -20.0, 30.0, 40.0, 0.0, 0.0]), (20, 1)), 10, np.zeros(3), "X 1")


def state(opening):
    return np.r_[ARM, opening]


def orders(finish, opening, count):
    return [finish.order(state(opening)) for _ in range(count)]


def test_without_a_fingers_file_and_with_the_default_time_the_close_is_exactly_todays_ramp():
    assert close_plan(Fingers.default(), 0.2) == ClosePlan(slow_from=20.0, close_s=0.2)
    finish = GraspFinish(state(26.0), state(26.0), None, None, plan=close_plan(Fingers.default(), 0.2))
    gripper = [o[5] for o in orders(finish, 26.0, CLOSE_RAMP_TICKS + 3)]
    wanted = [(1 - min(1.0, k / CLOSE_RAMP_TICKS)) * 26.0 for k in range(1, CLOSE_RAMP_TICKS + 4)]
    assert np.allclose(gripper, wanted)
    assert finish.watch_ready                                 # the grasp watch is asked at every tick, as on main


def test_a_trial_decides_exactly_as_before_with_the_defaults():
    trial = V2Trial(DROP, target=ARM[:4], finish_mode="serrage")
    trial.after_model(0, state(30.0), state(30.0))
    trial.after_model(1, state(28.0), state(12.0))
    tick = 2
    while trial.phase == "fin":
        trial.finish_step(tick, state(14.0))                   # blocked on a piece
        tick += 1
        assert tick < 40
    assert trial.phase == "depose" and trial.grasp_tick is not None and 8 <= tick <= 14


def test_a_gentle_close_is_quick_then_slow_and_never_opens_again():
    plan = ClosePlan(slow_from=16.0, close_s=1.5)
    finish = GraspFinish(state(26.0), state(26.0), None, None, plan=plan)
    gripper = [o[5] for o in orders(finish, 26.0, 120)]
    assert gripper[-1] == 0.0 and all(a >= b for a, b in itertools.pairwise(gripper))
    inside = [g for g in gripper if g < 16.0]
    assert len(inside) >= 44                                  # about 1.5 s of orders under the contact zone
    assert max(a - b for a, b in zip(gripper[-60:], gripper[-59:])) <= 0.4
    assert all(np.allclose(o[:5], ARM) for o in orders(GraspFinish(state(26.0), state(26.0), None, None, plan=plan), 26.0, 20))


def test_a_gripper_already_under_the_contact_zone_closes_slowly_from_where_it_is():
    finish = GraspFinish(state(10.0), state(10.0), None, None, plan=ClosePlan(16.0, 1.0))
    gripper = [o[5] for o in orders(finish, 10.0, 40)]
    assert gripper[0] <= 10.0 and max(a - b for a, b in itertools.pairwise(gripper)) <= 0.5


def make_trial(close_s=3.0):
    trial = V2Trial(DROP, target=ARM[:4], finish_mode="serrage", close_s=close_s)
    trial.after_model(0, state(30.0), state(30.0))
    trial.after_model(1, state(28.0), state(12.0))
    return trial


def test_a_slow_close_on_nothing_is_never_taken_for_a_piece_held():
    trial = make_trial()
    reading, tick = 28.0, 2
    while trial.phase == "fin" and tick < 400:
        order = trial.finish_step(tick, state(reading))
        reading += (float(order[5]) - reading) * 0.3            # the motor follows its order with a lag, nothing in between
        tick += 1
    assert trial.phase == "retour" and trial.outcome == "echec"
    assert trial.grasp_tick is None


def test_the_watch_is_only_asked_once_the_order_is_fully_closed_and_has_settled():
    trial = make_trial(close_s=1.0)
    finish_ticks = 0
    for tick in range(2, 400):
        if trial.phase != "fin":
            break
        trial.finish_step(tick, state(11.0))                   # a piece holds the jaws at 11 %
        finish_ticks += 1
    assert trial.phase == "depose"
    assert finish_ticks >= 30 + STABILIZE_TICKS               # not before the slow close is over


def test_three_seconds_of_closing_do_not_trigger_the_empty_or_timeout_aborts():
    trial = make_trial(close_s=3.0)
    for tick in range(2, 2 + 3 * 30 + STABILIZE_TICKS + 12):
        trial.finish_step(tick, state(11.0))
        assert trial.phase in ("fin", "depose"), tick
    assert trial.phase == "depose"


GOOD = {"active": "plats-L", "pairs": {"plats-L": {"closed_reading": 1.0, "held": {"ROND": [7, 11], "HEXAGONE": [9, 13]}},
                                       "plats-S": {"closed_reading": 1.0, "held": {"ROND": [5, 8]}}}}


def write(tmp_path, content):
    path = tmp_path / "fingers.json"
    if content is not None:
        path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
    return path


@pytest.mark.parametrize("content", [
    None, "", "{}", "[1]", {"active": "x", "pairs": {}}, {"active": "plats-L"},
    {"active": "a", "pairs": {"a": {"closed_reading": 1, "held": {"ROND": [9, 3]}}}},          # min >= max
    {"active": "a", "pairs": {"a": {"closed_reading": 1, "held": {"ROND": [-1, 5]}}}},
    {"active": "a", "pairs": {"a": {"closed_reading": 1, "held": {"ROND": [3, 9]}}}},           # min within 3 points of the empty reading
    {"active": "a", "pairs": {"a": {"closed_reading": 1, "held": {"CARRE": [5, 9]}}}},
    {"active": "a", "pairs": {"a": {"closed_reading": True, "held": {"ROND": [5, 9]}}}},
])
def test_a_missing_or_invalid_fingers_file_is_refused_and_the_old_rule_stays(tmp_path, content):
    with pytest.raises(FingersRefused):
        load_fingers(write(tmp_path, content))
    assert Fingers.default().held == {}


def test_each_pair_of_fingers_has_its_own_ranges(tmp_path):
    path = write(tmp_path, GOOD)
    assert load_fingers(path).name == "plats-L" and load_fingers(path).held["ROND"] == (7.0, 11.0)
    other = json.loads(path.read_text())
    other["active"] = "plats-S"
    path.write_text(json.dumps(other))
    assert load_fingers(path).held == {"ROND": (5.0, 8.0)}


def test_a_file_from_another_pc_is_ignored_when_the_empty_reading_differs(tmp_path):
    path = write(tmp_path, GOOD)
    assert load_fingers(path, closed_reading_now=2.5).name == "plats-L"
    with pytest.raises(FingersRefused):
        load_fingers(path, closed_reading_now=9.0)


def test_the_hold_range_of_a_shape_replaces_the_old_range():
    fingers = Fingers(1.0, {"ROND": (7.0, 11.0)}, "plats-L")
    watch = GraspWatch(ticks=3, fingers=fingers, shape="ROND")
    assert any(watch.update(state(9.0), state(0.0)) for _ in range(8))
    watch = GraspWatch(ticks=3, fingers=fingers, shape="ROND")
    assert not any(watch.update(state(14.0), state(0.0)) for _ in range(12))        # inside the old range, outside this one


def test_a_shape_without_a_measured_range_uses_the_current_rule():
    watch = GraspWatch(ticks=3, fingers=Fingers(1.0, {"ROND": (7.0, 11.0)}, "x"), shape="ETOILE")
    assert any(watch.update(state(14.0), state(0.0)) for _ in range(12))


def test_the_report_proposes_ranges_from_confirmed_grasps_only_and_never_writes():
    events = [{"fingers": "plats-L", "shape": "circle", "held_opening": h, "outcome": "prise", "camera": "pièce partie"}
              for h in (8.0, 9.0, 10.0)]
    events += [{"fingers": "plats-L", "shape": "circle", "held_opening": 30.0, "outcome": "ratee", "camera": None},
               {"fingers": "plats-L", "shape": "circle", "held_opening": 3.0, "outcome": "prise",
                "camera": "pièce restée à sa place"},                                     # a false grasp: left out
               {"fingers": "plats-S", "shape": "star", "held_opening": 12.0, "outcome": "prise", "camera": None}]
    result = suggest(events, closed_reading=1.0)
    rond = result[("plats-L", "ROND")]
    assert rond["n"] == 3 and rond["proposal"] == (6.5, 11.5) and not rond["refused"]
    assert result[("plats-S", "ETOILE")]["n"] == 1


def test_a_proposal_too_close_to_the_empty_reading_is_refused():
    events = [{"fingers": "a", "shape": "circle", "held_opening": h, "outcome": "prise", "camera": None} for h in (2.0, 3.0)]
    assert suggest(events, closed_reading=1.0)[("a", "ROND")]["refused"]


@pytest.mark.parametrize("value, ok", [(0.2, True), (1.0, True), (3.0, True), (0.1, False), (3.5, False), (float("nan"), False),
                                       (True, False), ("1", False)])
def test_the_close_time_setting_is_bounded_and_defaults_to_todays_value(value, ok):
    base = {"noise_scale": 0.55, "near_noise_scale": None, "num_steps": 10, "inference": "async"}
    assert EXTRA_DEFAULTS["close_s"] == 0.2 and validate_settings(base)["close_s"] == 0.2
    if ok:
        assert validate_settings({**base, "close_s": value})["close_s"] == value
    else:
        with pytest.raises(ValueError):
            validate_settings({**base, "close_s": value})


def test_the_session_applies_the_setting_and_loads_the_pair_of_this_pc(tmp_path, monkeypatch):
    from robot_control.auto import session as session_module
    from robot_control.link import fingers as fingers_module
    from tests.robot_control.test_session import Piece, erase, frame, make_loop

    path = write(tmp_path, GOOD)
    monkeypatch.setattr(fingers_module, "FINGERS_FILE", path)
    monkeypatch.setattr(session_module, "FINGERS_FILE", path, raising=False)
    lines = []
    loop, _, _ = make_loop(tmp_path)
    loop.log = lines.append
    loop.close_s = 1.5
    for _ in range(5):
        loop.step(frame((0, -100, 90, 60, 20, 1.0)), erase)
    piece = Piece()
    piece.shape = "circle"
    loop.bridge.submit(piece, "case_1_1")
    loop.step(frame((0, -100, 90, 60, 20, 1.0)), erase)
    assert loop.trial.close_s == 1.5 and loop.trial.fingers.name == "plats-L" and loop.trial.watch.low == 7.0
    assert any("plats-L" in line for line in lines)
