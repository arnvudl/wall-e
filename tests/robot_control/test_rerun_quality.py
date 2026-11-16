"""Checks of a recorded episode before training: frames lost, no grasp, sudden jumps of the leader, idle time."""

import numpy as np

from robot_control.rerun_view.quality import episode_report, flags

FPS = 30


def _episode(frames=300, still_start=0, jump_at=None):
    actions = np.zeros((frames, 6))
    moving = np.linspace(0, 40, frames - still_start)
    actions[still_start:, 0] = moving
    if jump_at is not None:
        actions[jump_at:, 1] += 45.0
    return actions.copy(), actions.copy(), np.arange(frames) / FPS


def test_a_clean_episode_has_no_flag():
    states, actions, times = _episode()
    report = episode_report(states, actions, times, FPS, grasp=lambda s, a: (100, 200))
    assert report["images_perdues"] == 0
    assert report["duree_s"] == 10.0
    assert report["prise"] and report["prise_s"] == 100 / FPS and report["depot_s"] == 200 / FPS
    assert flags(report, typical_duration=10.0) == []


def test_lost_frames_are_counted_from_the_gaps_in_time():
    states, actions, times = _episode()
    times = np.delete(times, [50, 51, 52, 120])
    states, actions = np.delete(states, [50, 51, 52, 120], 0), np.delete(actions, [50, 51, 52, 120], 0)
    report = episode_report(states, actions, times, FPS, grasp=lambda s, a: (10, 20))
    assert report["images_perdues"] == 4
    assert "images perdues" in flags(report, 10.0)


def test_an_episode_without_grasp_is_flagged():
    report = episode_report(*_episode(), FPS, grasp=lambda s, a: None)
    assert not report["prise"] and report["prise_s"] is None
    assert "pas de prise" in flags(report, 10.0)


def test_a_jump_of_the_leader_is_flagged():
    report = episode_report(*_episode(jump_at=150), FPS, grasp=lambda s, a: (10, 20))
    assert report["saut_max_deg"] == 45.0
    assert "saut d'ordre" in flags(report, 10.0)


def test_waiting_before_moving_is_measured():
    report = episode_report(*_episode(still_start=150), FPS, grasp=lambda s, a: (200, 250))
    assert abs(report["attente_debut_s"] - 150 / FPS) < 0.2
    assert "attente au début" in flags(report, 10.0)


def test_an_episode_much_longer_or_shorter_than_usual_is_flagged():
    report = episode_report(*_episode(), FPS, grasp=lambda s, a: (10, 20))
    assert "trop long" in flags(report, typical_duration=5.0)
    assert "trop court" in flags(report, typical_duration=25.0)
