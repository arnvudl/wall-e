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
