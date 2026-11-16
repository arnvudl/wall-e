import threading
import time

import numpy as np
import pytest

from robot_control.auto.chunker import LiveChunker


def chunk_of(value: float, n: int = 10) -> np.ndarray:
    return np.full((n, 6), value)


def test_sync_computes_inline_when_empty_and_plays_in_order():
    calls = []

    def predict(frame):
        calls.append(frame)
        return chunk_of(len(calls))

    chunker = LiveChunker(predict, "sync", chunk=10)
    orders = [chunker.act(lambda: "obs") for _ in range(12)]
    assert [o[0] for o in orders[:10]] == [1.0] * 10      # first chunk, played to the end
    assert orders[10][0] == 2.0 and len(calls) == 2       # empty queue: a second chunk, asked inline


def test_async_returns_none_until_the_chunk_arrives_then_blends():
    gate = threading.Event()

    def predict(frame):
        gate.wait(2)
        return chunk_of(5.0)

    chunker = LiveChunker(predict, "async", chunk=10, threshold=0.7)
    assert chunker.act(lambda: "obs") is None             # asked, still computing
    gate.set()
    for _ in range(100):
        order = chunker.act(lambda: "obs")
        if order is not None:
            break
        time.sleep(0.01)
    assert order is not None and order[0] == 5.0


def test_async_asks_for_the_next_chunk_before_the_queue_is_empty():
    asked = []

    def predict(frame):
        asked.append(frame)
        return chunk_of(1.0)

    chunker = LiveChunker(predict, "async", chunk=10, threshold=0.7)
    for _ in range(300):
        chunker.act(lambda: "obs")
        time.sleep(0.002)
    assert len(asked) >= 3


def test_reset_discards_a_result_still_being_computed():
    gate = threading.Event()

    def predict(frame):
        gate.wait(2)
        return chunk_of(9.0)

    chunker = LiveChunker(predict, "async", chunk=10)
    chunker.act(lambda: "old")
    chunker.reset()                                       # new piece
    gate.set()
    time.sleep(0.1)
    assert chunker.queue == {} and chunker._result is None


def test_an_error_in_the_thread_is_raised_in_the_control_loop():
    def predict(frame):
        raise RuntimeError("cuda out of memory")

    chunker = LiveChunker(predict, "async", chunk=10)
    chunker.act(lambda: "obs")
    time.sleep(0.1)
    with pytest.raises(RuntimeError):
        chunker.act(lambda: "obs")


@pytest.mark.parametrize('executed,first,expected', [(50, 15, 50), (100, 15, None), (0, 0, 0)])
def test_late_chunks_never_rewind_even_when_queue_is_empty(executed, first, expected):
    chunker = LiveChunker(lambda frame: chunk_of(0, 50))
    chunker.executed = executed
    chunker._busy = True  # Keep the test independent of worker timing.
    chunker._result = (first, np.repeat(np.arange(first, first + 50)[:, None], 6, axis=1))
    order = chunker.act(lambda: None)
    if expected is None:
        assert order is None
        assert chunker.executed == executed
    else:
        assert order[0] == expected
        assert chunker.executed == expected + 1


def test_flow_noise_is_scaled_once_and_normal_mode_keeps_native_sampling():
    from types import SimpleNamespace
    from robot_control.modes.async_inference import flow_noise, validate_noise_scale

    calls = []
    def sample(shape, device):
        calls.append((shape, device))
        return np.ones(shape)
    policy = SimpleNamespace(config=SimpleNamespace(chunk_size=50, max_action_dim=32),
                             model=SimpleNamespace(sample_noise=sample))
    assert flow_noise(policy, 'cpu', 1) is None
    assert calls == []
    np.testing.assert_allclose(flow_noise(policy, 'cpu', .3), np.full((1, 50, 32), .3))
    assert calls == [((1, 50, 32), 'cpu')]
    for invalid in [-.1, 1.1, float('nan'), float('inf')]:
        with pytest.raises(ValueError):
            validate_noise_scale(invalid)


def test_auto_noise_option_is_explicit_and_rejects_invalid_values():
    from robot_control.cli import build_parser

    parser = build_parser()
    assert parser.parse_args(['auto']).noise_scale == .55
    assert parser.parse_args(['auto', '--noise-scale', '1']).noise_scale == 1
    for invalid in ['nan', '-1', '2']:
        with pytest.raises(SystemExit):
            parser.parse_args(['auto', '--noise-scale', invalid])


def test_session_predictor_passes_scaled_noise_to_policy(monkeypatch, tmp_path):
    from types import SimpleNamespace
    import torch
    from lerobot.policies import utils
    from scripts.rollout_v2 import chunk_predictor

    calls = []
    def predict(observation, noise=None):
        calls.append(noise)
        return torch.zeros((1, 4, 2))
    policy = SimpleNamespace(config=SimpleNamespace(chunk_size=4, max_action_dim=8, use_amp=False),
        model=SimpleNamespace(sample_noise=lambda shape, device: torch.ones(shape, device=device)),
        predict_action_chunk=predict)
    engine = SimpleNamespace(_device=torch.device('cpu'), _policy=policy, _robot_type='so101_follower',
        _preprocessor=lambda observation: observation, _postprocessor=lambda actions: actions,
        _dataset_features={}, _ordered_action_keys=['base', 'gripper'])
    monkeypatch.setattr(utils, 'prepare_observation_for_inference', lambda observation, *args: observation)
    monkeypatch.setattr(utils, 'make_robot_action', lambda action, features: {'base': action[0], 'gripper': action[1]})
    frame = {'__task': 'Pick the orange circle'}
    assert chunk_predictor(engine, .3)(frame).shape == (4, 2)
    torch.testing.assert_close(calls[-1], torch.full((1, 4, 8), .3))
    chunk_predictor(engine, 1)(frame)
    assert calls[-1] is None
    progressive_frame = {**frame, 'observation.state': np.zeros(10)}
    chunk_predictor(engine, 1, near_noise_scale=.3)(progressive_frame)
    torch.testing.assert_close(calls[-1], torch.full((1, 4, 8), .3))
    progressive_frame['observation.state'][0] = 25
    chunk_predictor(engine, 1, near_noise_scale=.3)(progressive_frame)
    assert calls[-1] is None
    assert frame['__task'] == 'Pick the orange circle'
    from robot_control.auto.runtime import RuntimeTuning, request_settings
    tuning = RuntimeTuning(tmp_path, {'noise_scale': .8, 'near_noise_scale': None, 'num_steps': 10, 'inference': 'async'})
    live_predict = chunk_predictor(engine, runtime=tuning)
    live_predict(frame)
    torch.testing.assert_close(calls[-1], torch.full((1, 4, 8), .8))
    snap = tuning.snapshot()
    request_settings(tmp_path, {**snap['settings'], 'noise_scale': .5, 'num_steps': 20}, snap['revision'], snap['session_id'])
    live_predict(frame)
    torch.testing.assert_close(calls[-1], torch.full((1, 4, 8), .5))
    assert policy.config.num_steps == 20
    assert tuning.status()['prediction_revision'] == 1


def test_auto_session_command_forwards_noise_without_starting_hardware(monkeypatch):
    import torch
    from robot_control.modes.auto_mode import run_auto_real
    from robot_control.target import live_scene

    monkeypatch.setattr(torch.cuda, 'is_available', lambda: True)
    monkeypatch.setattr(live_scene, 'load_empty_cells', lambda: dict.fromkeys(['dessus', 'pc', 'paysage'], 'image'))
    commands = []
    result = run_auto_real('COM7', 'test_follower', {'dessus': 0, 'pc': 1, 'paysage': 2}, None,
        'Wall-E-Romo/smolvla_formes_v2_cible_reg', 8765, False, False, False, None,
        call=lambda argv: (commands.append(argv) or 0), noise_scale=.5, near_noise_scale=.3)
    assert result == 0
    assert commands[0][commands[0].index('--noise-scale') + 1] == '0.5'
    assert commands[0][commands[0].index('--near-noise-scale') + 1] == '0.3'
