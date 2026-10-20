import numpy as np
import pytest

from robot_control.simulation.core import JointMapping, load_clips, motion_metrics, validate_noise_scale


def test_arm_angles_round_trip_and_gripper_uses_its_own_range():
    mapping = JointMapping(np.array([[-2, 2]] * 5 + [[-.17, 1.74]]))
    state = np.array([20., -30., 40., 10., -15., 25.])
    q = mapping.to_sim(state)
    np.testing.assert_allclose(q[:5], np.deg2rad(state[:5]))
    assert q[5] == pytest.approx(-.17 + .25 * 1.91)
    np.testing.assert_allclose(mapping.to_robot(q), state)


def test_commands_are_clipped_and_invalid_values_are_rejected():
    mapping = JointMapping(np.array([[-1, 1]] * 6))
    assert mapping.to_sim([180, 0, 0, 0, 0, 100])[0] == 1
    with pytest.raises(ValueError):
        mapping.to_sim([0, 0, 0, 0, float('nan'), 20])
    with pytest.raises(ValueError):
        mapping.to_sim([0, 0])


def test_noise_scale_is_explicit_and_finite():
    assert validate_noise_scale(0) == 0
    assert validate_noise_scale(.5) == .5
    for value in [-1, 2, float('nan')]:
        with pytest.raises(ValueError):
            validate_noise_scale(value)


def test_clip_bank_is_portable_and_rejects_malformed_trajectories(tmp_path):
    path = tmp_path / 'clips.npz'
    np.savez(path, demo=np.zeros((50, 6)), habituel=np.ones((50, 6)))
    clips = load_clips(path)
    assert set(clips) == {'demo', 'habituel'}
    np.savez(path, demo=np.full((10, 6), np.nan))
    with pytest.raises(ValueError):
        load_clips(path)


def test_reversal_metrics_ignore_tiny_quantization_noise():
    trace = np.zeros((5, 6))
    trace[:, 0] = [0, 2, 0, 2, 0]
    trace[:, 1] = [0, .1, 0, .1, 0]
    result = motion_metrics(trace)
    assert result['reversals'][0] == 3
    assert result['reversals'][1] == 0


def test_simulation_cli_never_requires_real_robot_ids():
    from robot_control.cli import build_parser

    args = build_parser().parse_args(['sim', '--headless', '--frames', '2'])
    assert args.mode == 'sim'
    assert args.frames == 2


def test_browser_commands_reject_unbounded_or_unknown_inputs():
    from robot_control.simulation.server import validate_command

    assert validate_command({'type': 'pause'}) == {'type': 'pause'}
    for command in [{'type': 'jog', 'joint': 9, 'delta': 1},
                    {'type': 'jog', 'joint': 1, 'delta': 1000},
                    {'type': 'jog', 'joint': 1, 'delta': float('nan')},
                    {'type': 'delete'}]:
        with pytest.raises(ValueError):
            validate_command(command)


def test_dashboard_rejects_external_origins_and_rebound_hostnames():
    from email.message import Message
    from robot_control.simulation.server import handler_for

    handler = object.__new__(handler_for(None, 8765))
    handler.headers = Message()
    handler.headers['Host'] = '127.0.0.1:8765'
    handler.headers['Origin'] = 'http://127.0.0.1:8765'
    assert handler._local()
    handler.headers.replace_header('Origin', 'https://unrelated.example')
    assert not handler._local()
    handler.headers.replace_header('Origin', 'http://127.0.0.1:8765')
    handler.headers.replace_header('Host', 'rebound.example:8765')
    assert not handler._local()
