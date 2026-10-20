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


def test_complete_cycle_comparison_preserves_every_frame_and_final_partial_chunk():
    from robot_control.simulation.benchmark import compare_cycle

    calls = []
    class Model:
        def predict(self, images, state, task, scale, seed, goal):
            calls.append((int(state[0]), scale))
            return np.repeat(np.arange(state[0], state[0] + 50)[:, None], 6, axis=1)

    manifest = {'cameras': ['globale'], 'samples': [
        {'episode': 0, 'frame': f, 'task': 'circle'} for f in range(0, 312 - 30, 30)],
        'cycles': [{'episode': 0, 'frames': 312}]}
    observations = {'episode_0_demo': np.zeros((312, 6))}
    for i, sample in enumerate(manifest['samples']):
        observations.update({f'{i}_state': np.full(6, sample['frame']),
                             f'{i}_goal': np.zeros(4), f'{i}_globale': np.zeros((2, 2, 3))})
    clips = compare_cycle(Model(), manifest, observations)
    for name in ['habituel', 'reduit', 'stable']:
        np.testing.assert_array_equal(clips[name][:, 0], np.arange(312))
    assert len(calls) == 30


def test_playback_applies_final_frame_and_can_restart_after_completion(tmp_path, monkeypatch):
    from robot_control.simulation import scene
    from robot_control.simulation.server import Dashboard

    class Cell:
        def __init__(self): self.pose = np.zeros(6)
        def state(self): return self.pose.copy()
        def set_pose(self, pose): self.pose = np.array(pose)
        def step(self, pose, seconds): self.set_pose(pose)
        def reset(self): self.pose = np.zeros(6)
        def close(self): pass

    monkeypatch.setattr(scene, 'Cell', Cell)
    trace = np.repeat(np.arange(4)[:, None], 6, axis=1)
    np.savez(tmp_path / 'clips.npz', demo=trace)
    dashboard = Dashboard(tmp_path)
    try:
        dashboard.command({'type': 'pause'})
        for _ in range(4): dashboard.tick()
        assert dashboard.paused
        np.testing.assert_array_equal(dashboard.cell.state(), trace[-1])
        dashboard.command({'type': 'pause'})
        assert dashboard.frame == 0
    finally:
        dashboard.close()


def test_scene_pickup_and_bin_are_separated_and_arm_faces_work_area():
    import xml.etree.ElementTree as ET
    from robot_control.simulation.assets import ASSET_DIR
    from robot_control.simulation.scene import scene_xml

    if not (ASSET_DIR / 'so101_new_calib.xml').exists():
        pytest.skip('Optional CAD assets are not installed')
    root = ET.fromstring(scene_xml())
    base = root.find(".//body[@name='base']")
    np.testing.assert_allclose(np.fromstring(base.get('quat'), sep=' '), [2**-.5, 0, 0, -2**-.5], atol=1e-6)
    circle = np.fromstring(root.find(".//body[@name='piece_circle']").get('pos'), sep=' ')
    assert circle[0] < 0 and circle[1] < .03
    walls = [np.fromstring(g.get('pos'), sep=' ') for g in root.findall('.//geom') if g.get('name', '').startswith('bin_wall')]
    assert min(np.linalg.norm(circle[:2] - wall[:2]) for wall in walls) > .18


def test_local_reference_cycle_physically_lifts_and_deposits_circle():
    from robot_control.simulation.assets import ASSET_DIR
    from robot_control.simulation.benchmark import BANK_DIR
    from robot_control.simulation.scene import Cell

    if not (ASSET_DIR / 'so101_new_calib.xml').exists() or not (BANK_DIR / 'observations.npz').exists():
        pytest.skip('Local CAD and reference episode are optional integration fixtures')
    with np.load(BANK_DIR / 'observations.npz') as bank:
        trace = bank['episode_0_demo']
    cell = Cell()
    try:
        cell.set_pose(trace[0])
        height = 0.
        for pose in trace:
            cell.step(pose)
            height = max(height, cell.data.body('piece_circle').xpos[2])
        position = cell.data.body('piece_circle').xpos
        assert height > .06
        assert np.linalg.norm(position[:2] - [.24, .06]) < .04
        assert .005 < position[2] < .02
    finally:
        cell.close()
