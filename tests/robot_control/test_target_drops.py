"""Replayed drop paths taken from the demonstrations."""

import numpy as np

from robot_control.target.drops import (
    DropPath, blend_from, cell_centres, choose_paths, extract_drop, largest_step, load_paths, save_paths)

ZONE = {"x": [0.4, 0.5], "y": [-0.2, -0.1]}


def test_a_path_runs_from_the_grasp_to_a_little_after_the_release():
    actions = np.arange(100 * 6, dtype=float).reshape(100, 6)
    orders, release = extract_drop(actions, pick=20, release=60, after=10)
    assert len(orders) == 51 and release == 40
    assert orders[0].tolist() == actions[20].tolist() and orders[release].tolist() == actions[60].tolist()
    assert len(extract_drop(actions, 20, 95, after=10)[0]) == 80


def test_the_path_starts_from_the_arm_and_rejoins_itself():
    orders = np.zeros((40, 6))
    orders[:, 5] = 1.0
    state = np.array([10, -20, 5, 0, 3, 14.0])
    blended = blend_from(state, orders, frames=10)
    assert blended[0, :5].tolist() == [10, -20, 5, 0, 3]
    assert np.allclose(blended[5, :5], [5, -10, 2.5, 0, 1.5])
    assert np.allclose(blended[10:], orders[10:])
    assert np.all(blended[:, 5] == 1.0)          # the gripper follows the path, never the arm's state


def test_cells_are_numbered_from_the_top_left():
    centres = cell_centres(ZONE, rows=2, columns=2)
    assert list(centres) == ["case_1_1", "case_1_2", "case_2_1", "case_2_2"]
    assert np.allclose(centres["case_1_1"], [0.425, -0.125]) and np.allclose(centres["case_2_2"], [0.475, -0.175])


def test_each_cell_gets_the_smooth_demo_that_releases_closest_to_it():
    smooth = np.zeros((30, 6))
    jumpy = smooth.copy()
    jumpy[10, 0] = 30.0
    candidates = [
        DropPath("", smooth, 10, np.array([0.43, -0.13, 0.0]), "A 1"),
        DropPath("", jumpy, 10, np.array([0.475, -0.175, 0.0]), "A 2"),     # right on cell 2_2, but jumps
        DropPath("", smooth, 10, np.array([0.47, -0.17, 0.0]), "A 3"),
    ]
    assert largest_step(jumpy) == 30.0
    chosen = choose_paths(candidates, cell_centres(ZONE, 2, 2))
    assert chosen["case_1_1"].source == "A 1" and chosen["case_2_2"].source == "A 3"
    assert chosen["case_2_2"].name == "case_2_2"


def test_paths_are_kept_in_small_files(tmp_path):
    path = DropPath("case_1_1", np.ones((5, 6)), 2, np.array([0.4, -0.1, 0.01]), "HEX_V2 3")
    save_paths({"case_1_1": path}, tmp_path, extra={"note": "x"})
    again = load_paths(tmp_path)["case_1_1"]
    assert again.orders.shape == (5, 6) and again.release == 2 and again.source == "HEX_V2 3"


def test_carry_lift_raises_the_piece_between_grasp_and_release_and_leaves_the_release_alone():
    import pytest

    from robot_control.rerun_view.kinematics import ArmKinematics, URDF_FILE
    from robot_control.target.drops import load_paths, raise_path

    paths = load_paths()
    if "case_2_2" not in paths:
        pytest.skip("drop paths not installed")
    if not URDF_FILE.is_file():
        pytest.skip("SO-101 URDF not installed")
    kinematics = ArmKinematics.from_file()
    path = paths["case_2_2"]
    lifted = raise_path(path.orders, path.release, 0.03, kinematics)
    before, after = kinematics.tool_points(path.orders[: path.release + 1]), kinematics.tool_points(lifted[: path.release + 1])
    middle = path.release // 2
    assert after[middle, 2] - before[middle, 2] == pytest.approx(0.03, abs=0.004)       # 3 cm higher while carrying
    assert np.linalg.norm(after[middle, :2] - before[middle, :2]) < 0.006                 # and not sideways
    assert np.allclose(lifted[path.release:], path.orders[path.release:])                 # the release and the way back are untouched
    assert np.abs(lifted - path.orders).max() < 12.01                                     # a small joint move
    assert np.array_equal(raise_path(path.orders, path.release, 0.0, kinematics), path.orders)     # 0 = recorded path


def test_the_target_posture_can_be_lowered_without_moving_sideways():
    from pathlib import Path

    import pytest

    from robot_control.rerun_view.kinematics import ArmKinematics
    from robot_control.target.drops import lower_posture
    from robot_control.target.translator import Translator

    translator_file = Path("calibration/traducteur_v2.json")
    if not translator_file.exists():
        pytest.skip("translator not installed")
    kinematics = ArmKinematics.from_file()
    state = np.array([0.0, -50.0, 60.0, 40.0, 90.0, 0.5])
    for xy in ((0.11, -0.17), (0.06, -0.12), (0.16, -0.21)):
        target = Translator.load(translator_file).predict(np.array([xy]))[0]
        lowered = lower_posture(target, state, 0.010, kinematics)
        before = kinematics.tool_point(np.array([*target, state[4], state[5]]))
        after = kinematics.tool_point(np.array([*lowered, state[4], state[5]]))
        assert before[2] - after[2] == pytest.approx(0.010, abs=0.0015)                  # 10 mm lower
        assert np.linalg.norm(after[:2] - before[:2]) < 0.002                             # and not sideways
        assert lowered[0] == target[0] and lowered[3] == target[3]                        # only shoulder_lift and elbow_flex change
        assert np.abs(lowered - target).max() < 12.01
    assert np.array_equal(lower_posture(target, state, 0.0, kinematics), target)         # 0 = as the translator gives it
