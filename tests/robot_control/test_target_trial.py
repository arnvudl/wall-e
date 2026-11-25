"""The v2 trial logic, without the arm: grasp watch, switch to the drop path, target in the state."""

import numpy as np
import pytest

from robot_control.target.drops import DropPath
from robot_control.target.trial import GraspWatch, V2Trial, choose_drop

DROP = DropPath("case_1_1", np.tile(np.array([10.0, -20.0, 30.0, 40.0, 0.0, 0.0]), (20, 1)), 10, np.zeros(3), "X 1")


def _state(opening):
    return np.array([0.0, 0.0, 0.0, 0.0, 0.0, opening])


def test_the_grasp_is_seen_when_the_jaws_stay_blocked_on_the_piece():
    watch = GraspWatch(ticks=3)
    order = _state(0.0)
    assert not any(watch.update(_state(o), order) for o in (30, 20, 14))          # still closing
    seen = [watch.update(_state(14.0), order) for _ in range(8)]
    first = seen.index(True)
    assert 3 <= first <= 6 and all(seen[first:])      # still for a few steps first, then held for good


def test_jaws_closed_on_nothing_are_not_a_grasp():
    watch = GraspWatch(ticks=3)
    assert not any(watch.update(_state(0.5), _state(0.0)) for _ in range(20))


def test_empty_closure_after_opening_returns_to_rest_instead_of_repeating():
    trial = V2Trial(DROP)
    trial.after_model(0, _state(30), _state(30))
    for tick in range(1, 25):
        if trial.phase != "modele":
            break
        trial.after_model(tick, _state(.5), _state(0))
    assert trial.phase == "retour"
    assert trial.outcome == "echec"


def test_initial_closed_gripper_does_not_trigger_a_failed_attempt():
    trial = V2Trial(DROP)
    for tick in range(25):
        trial.after_model(tick, _state(.5), _state(0))
    assert trial.phase == "modele"


def test_the_model_drives_until_the_grasp_then_the_drop_path_plays_to_its_end():
    trial = V2Trial(DROP, target=np.array([1.0, 2.0, 3.0, 4.0]))
    assert trial.model_state(np.arange(6)).tolist() == [0, 1, 2, 3, 4, 5, 1, 2, 3, 4]
    model_order = _state(0.0)
    tick = 0
    while trial.phase == "modele":
        order = trial.after_model(tick, _state(14.0), model_order)
        tick += 1
        assert tick < 50
    assert trial.grasp_tick is not None and trial.phase == "depose"
    assert not np.allclose(order[:5], DROP.orders[0, :5])         # starts from the arm, not from the path's own start
    orders = [trial.next_order() for _ in range(30)]
    assert trial.phase == "fini"
    assert np.allclose(orders[-1], DROP.orders[-1]) and np.allclose(orders[-10], DROP.orders[-1])


def test_a_model_without_target_gets_its_six_values():
    assert V2Trial(DROP).model_state(np.arange(6)).shape == (6,)


def test_the_drop_follows_the_instruction():
    paths = {"poubelle": DROP, "case_1_1": DROP, "case_2_2": DROP}
    assert choose_drop("Trash the defective piece", paths, "case_2_2") is paths["poubelle"]
    assert choose_drop("Pick the green star", paths, "case_2_2") is paths["case_2_2"]
    with pytest.raises(KeyError):
        choose_drop("Pick the green star", paths, "case_9_9")


def test_the_empty_cell_is_the_median_of_a_few_pictures_per_camera(tmp_path):
    from robot_control.target.live_scene import capture_empty_cells, load_empty_cells

    class FakeCamera:
        def __init__(self, value):
            self.value, self.calls = value, 0

        def read(self):
            self.calls += 1
            image = np.full((4, 6, 3), self.value, np.uint8)
            if self.calls == 9:
                image[:] = 255                      # one flash: the median ignores it
            return True, image

        def release(self):
            pass

    written = capture_empty_cells({"dessus": 0, "pc": 1}, tmp_path, frames=6, open_camera=lambda i: FakeCamera(10 + i))
    assert set(written) == {"dessus", "pc"}
    cells = load_empty_cells(tmp_path)
    assert cells["dessus"].max() == 10 and cells["pc"].max() == 11


# ADR-002: one closing per try, a retreat that rises first, gripper thresholds that follow the closed gripper's reading.

def _open_then_close(trial, ticks=10, opening=0.5):
    trial.after_model(0, _state(30), _state(30))                   # the gripper opened on the approach
    for tick in range(1, ticks + 1):
        trial.after_model(tick, _state(opening), _state(5))


def test_a_reopening_after_one_closing_ends_the_try_instead_of_a_second_grasp_on_the_spot():
    trial = V2Trial(DROP, retreat_lift_m=0)
    _open_then_close(trial, opening=25)                            # closed on an edge, gripper still wide: no hold
    assert trial.phase == "modele"
    trial.after_model(20, _state(25), _state(40))                  # the model opens again to try once more
    assert trial.phase == "retour" and trial.outcome == "echec"
    assert "rouverte" in trial.reason


def test_without_the_one_closing_rule_the_model_may_close_again():
    trial = V2Trial(DROP, retreat_lift_m=0, max_grips=None)
    _open_then_close(trial, opening=25)
    trial.after_model(20, _state(25), _state(40))
    assert trial.phase == "modele"


def test_a_short_dip_of_the_order_is_not_a_closing():
    trial = V2Trial(DROP, retreat_lift_m=0)
    trial.after_model(0, _state(30), _state(30))
    for tick in range(1, 4):                                       # 0.1 s below 10 %: noise of the model, not a grasp
        trial.after_model(tick, _state(30), _state(5))
    trial.after_model(5, _state(30), _state(40))
    assert trial.phase == "modele"


@pytest.mark.parametrize("zero", [6.0, 9.0])
def test_a_gripper_that_reads_high_when_closed_is_not_taken_for_a_piece(zero):
    watch = GraspWatch(ticks=3, zero=zero)
    assert not any(watch.update(_state(zero), _state(0.0)) for _ in range(20))
    plain = GraspWatch(ticks=3)
    assert any(plain.update(_state(zero), _state(0.0)) for _ in range(20))   # the old fixed thresholds were fooled


def test_a_closed_gripper_reading_high_still_ends_an_empty_try():
    trial = V2Trial(DROP, retreat_lift_m=0, gripper_zero=6.0)
    trial.after_model(0, _state(30), _state(30))
    for tick in range(1, 20):
        if trial.phase != "modele":
            break
        trial.after_model(tick, _state(6.5), _state(0))
    assert trial.phase == "retour" and trial.reason == "pince fermée sur rien"


def _grasp_posture(kinematics, xy, z=0.015):
    from scipy.optimize import least_squares

    seed = np.array([0.0, -20.0, 20.0, 70.0, 25.0, 0.5])
    wanted = np.r_[xy, z]
    solution = least_squares(lambda q: (kinematics.tool_point(np.r_[q, seed[4:]]) - wanted) * 1000, seed[:4])
    return np.r_[solution.x, seed[4:]]


@pytest.mark.parametrize("xy", [(0.05, -0.10), (0.05, -0.22), (0.17, -0.22), (0.11, -0.16), (0.17, -0.10)])
def test_the_retreat_rises_straight_up_then_goes_to_rest(xy):
    from robot_control.rerun_view.kinematics import ArmKinematics
    from robot_control.target.trial import REST, RETREAT_OPEN_TICKS, retreat_path

    kinematics = ArmKinematics.from_file()
    start = _grasp_posture(kinematics, xy)
    path = retreat_path(start, "echec", 0.06, kinematics)
    tips = kinematics.tool_points(path)
    rise = tips[RETREAT_OPEN_TICKS:RETREAT_OPEN_TICKS + 30]
    assert np.allclose(path[-1], REST)
    assert path[RETREAT_OPEN_TICKS, 5] >= 30                        # opened before rising
    assert tips[:, 2].min() >= tips[0, 2] - 0.002                   # never lower than where it missed
    assert np.max(np.linalg.norm(rise[:, :2] - tips[0, :2], axis=1)) < 0.005    # no sideways sweep while low
    assert rise[-1, 2] - tips[0, 2] >= 0.03                          # at least half the rise near the base


def test_a_stop_keeps_the_gripper_closed_and_without_kinematics_goes_straight_to_rest():
    from robot_control.target.trial import REST, RETURN_TICKS, retreat_path

    start = np.array([10.0, 0, 30, 40, 0, 12.0])                   # holding a piece
    path = retreat_path(start, "arret", 0.06, None)
    assert len(path) == RETURN_TICKS and np.all(path[:, 5] <= 12.0) and np.allclose(path[-1], REST)
