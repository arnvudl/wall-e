import numpy as np
import pytest


def test_constant_profile_uses_mild_noise_without_requiring_a_target():
    from robot_control.auto.noise import NoiseProfile

    assert NoiseProfile().scale(None) == .55
    assert NoiseProfile(1).scale(None) == 1
    assert NoiseProfile(.5).scale(np.zeros(6)) == .5


def test_progressive_noise_uses_raw_target_joint_error_not_time_or_gripper():
    from robot_control.auto.noise import NoiseProfile

    profile = NoiseProfile(1, .3)
    state = np.zeros(10)
    state[0] = 25
    assert profile.scale(state) == 1
    state[0] = 12.5
    assert profile.scale(state) == pytest.approx(.65)
    state[0] = 5
    assert profile.scale(state) == .3
    state[4:6] = [180, 100]  # Wrist rotation and opening are not part of the four-angle target.
    assert profile.scale(state) == .3
    state[6] = 30  # A different piece/target must recompute proximity, without retaining the old phase.
    assert profile.scale(state) == 1


def test_progressive_noise_rejects_missing_targets_and_invalid_configuration():
    from robot_control.auto.noise import NoiseProfile

    for args in [(float('nan'), None), (1, -.1), (.3, .5)]:
        with pytest.raises(ValueError):
            NoiseProfile(*args)
    for state in [None, np.zeros(6), np.full(10, np.nan), np.zeros(11)]:
        with pytest.raises(ValueError):
            NoiseProfile(1, .3).scale(state)


def test_auto_uses_mild_noise_and_only_enables_progressive_mode_explicitly():
    from robot_control.cli import build_parser

    parser = build_parser()
    args = parser.parse_args(['auto'])
    assert args.noise_scale == .55
    assert args.inference == "async"
    from robot_control.auto.real import DEFAULT_MODEL
    assert DEFAULT_MODEL == "Wall-E-Romo/smolvla_formes_v2_cible_reg_step2000"
    assert args.near_noise_scale is None
    args = parser.parse_args(['auto', '--noise-scale', '1', '--near-noise-scale', '.3'])
    assert args.near_noise_scale == .3


def test_twin_receives_the_same_profile_without_loading_a_model(monkeypatch):
    from types import SimpleNamespace
    from robot_control.modes import auto_mode
    from robot_control.auto import twin_world
    from robot_control.twin import scene

    seen = {}
    def world(*args, **kwargs):
        seen.update(kwargs)
        return SimpleNamespace()
    monkeypatch.setattr(twin_world, 'TwinWorld', world)
    monkeypatch.setattr(scene, 'load_scene', lambda: {})
    monkeypatch.setattr(auto_mode, 'AutoController', lambda *args, **kwargs: None)
    monkeypatch.setattr(auto_mode, '_launch', lambda *args, **kwargs: 0)
    assert auto_mode.run_auto_twin('model', 'circle:0.12:-0.15', 'async', 8765, False, False,
                                  noise_scale=1, near_noise_scale=.3) == 0
    assert seen['noise'] == 1 and seen['near_noise'] == .3
