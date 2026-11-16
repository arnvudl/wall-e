"""Target posture for the v2 training: the translator ĝ and what each episode becomes."""

import numpy as np
import pytest

from robot_control.target.plan import (
    EpisodeTarget, assign_targets, augmented_state, cut_length, grasp_posture, piece_position, predicted_episodes)
from robot_control.target.translator import Translator, spatial_groups, unseen_area_errors


def _pairs(count=200, seed=1):
    rng = np.random.default_rng(seed)
    positions = np.c_[rng.uniform(0.02, 0.2, count), rng.uniform(-0.25, -0.08, count)]
    x, y = positions[:, 0], positions[:, 1]
    postures = np.c_[100 * np.arctan2(y + 0.03, x - 0.27), 300 * x - 50 * y, -200 * x + 80 * y ** 2, 40 + 30 * x]
    return positions, postures


def test_the_translator_learns_a_smooth_map_and_keeps_it_in_a_file(tmp_path):
    positions, postures = _pairs()
    translator = Translator.fit(positions, postures, degree=3)
    errors = np.abs(translator.predict(positions) - postures)
    assert errors.mean() < 0.2 and errors.max() < 2.0   # the base angle (an arctangent) is the hardest
    translator.save(tmp_path / "t.json", extra={"saisies": 200})
    again = Translator.load(tmp_path / "t.json")
    assert np.allclose(again.predict(positions[:5]), translator.predict(positions[:5]))


def test_too_few_grasps_for_the_degree_is_refused():
    positions, postures = _pairs(count=6)
    with pytest.raises(ValueError):
        Translator.fit(positions, postures, degree=3)


def test_hiding_whole_areas_measures_the_error_on_unseen_positions():
    positions, postures = _pairs()
    groups = spatial_groups(positions, count=6)
    assert len(np.unique(groups)) == 6
    errors = unseen_area_errors(positions, postures, groups, degree=3)
    assert errors.shape == (4,) and np.all(errors < 3.0)


def test_the_true_target_is_the_posture_of_the_four_position_joints_at_the_grasp():
    states = np.arange(60, dtype=float).reshape(10, 6)
    assert grasp_posture(states, 3).tolist() == [18, 19, 20, 21]


def test_an_episode_is_cut_a_little_after_the_grasp():
    assert cut_length(pick=100, length=300, margin=10) == 111
    assert cut_length(pick=295, length=300, margin=10) == 300


def test_the_camera_position_is_kept_only_when_the_gripper_closed_there():
    xy, source = piece_position((0.10, -0.15), (0.11, -0.16, 0.02))
    assert source == "camera" and xy.tolist() == [0.10, -0.15]
    xy, source = piece_position((0.30, -0.15), (0.11, -0.16, 0.02))
    assert source == "pince" and xy.tolist() == [0.11, -0.16]
    assert piece_position(None, (0.11, -0.16))[1] == "pince"


def test_a_fixed_share_of_episodes_gets_the_predicted_posture_always_the_same():
    chosen = predicted_episodes(range(100), share=0.25, seed=0)
    assert len(chosen) == 25 and chosen == predicted_episodes(range(100), share=0.25, seed=0)
    assert chosen != predicted_episodes(range(100), share=0.25, seed=1)


def test_targets_are_the_true_posture_or_the_translator_s():
    positions, postures = _pairs(count=40)
    translator = Translator.fit(positions, postures, degree=2)
    targets = [EpisodeTarget(k, 50, 61, postures[k], positions[k], "camera") for k in range(40)]
    assign_targets(targets, translator, share=0.5)
    predicted = [t for t in targets if t.predicted]
    assert len(predicted) == 20
    assert all(np.allclose(t.target, translator.predict(t.position)[0]) for t in predicted)
    assert all(np.array_equal(t.target, t.true_posture) for t in targets if not t.predicted)


def test_the_state_gets_the_target_on_every_frame():
    state = augmented_state(np.zeros((5, 6)), [1, 2, 3, 4])
    assert state.shape == (5, 10) and state.dtype == np.float32
    assert state[:, 6:].tolist() == [[1, 2, 3, 4]] * 5


def test_the_degree_is_chosen_on_unseen_areas():
    from robot_control.target.translator import choose_degree

    positions, postures = _pairs()
    degree, errors = choose_degree(positions, postures)
    assert degree in (2, 3) and set(errors) == {2, 3}
    assert errors[degree][:3].mean() <= min(e[:3].mean() for e in errors.values())


def test_the_translator_knows_where_it_learnt():
    positions, postures = _pairs()
    translator = Translator.fit(positions, postures, degree=2)
    assert translator.covers([0.1, -0.15]) and translator.covers([0.21, -0.07])        # inside, and 1 cm out
    assert not translator.covers([0.30, -0.15]) and not translator.covers([0.1, -0.35])
