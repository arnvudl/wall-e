import json

import pytest


INITIAL = {'noise_scale': .8, 'erase': True, 'crosscheck': True, 'carry_lift': 3.0, 'triangle_aim': 0.0, 'stars': True, 'triangle_roll': False, 'gripper_speed': 1.0, 'gripper_force': 100.0, 'near_noise_scale': None, 'num_steps': 10, 'inference': 'async', 'speed': 1.0, 'horizon': 50, 'threshold': 0.7,
           'trash_speed': 0.7, 'exchange_speed': 0.6, 'max_attempts': 2, 'grasp_timeout': 30.0, 'tolerance': 0.2,
           'cases': {'star': 'case_1_1', 'triangle': 'case_1_2', 'hexagon': 'case_2_1', 'circle': 'case_2_2'},
           'drop_dx_mm': 0.0, 'drop_dy_mm': 0.0, 'grasp_lower': 0.0, 'dive_from_mm': 200.0, 'dive_per_100mm': 0.0,
           'one_grip': True, 'retreat_lift': 6.0, 'grasp_check': True, 'stiff_arm': False, 'close_s': 0.2, 'finish': 'serrage'}


def test_windows_reader_lock_is_retried_without_losing_the_state(tmp_path, monkeypatch):
    from robot_control.auto import state

    original = state.os.replace
    attempts = []
    def replace(source, destination):
        attempts.append(source)
        if len(attempts) <= 2:
            raise PermissionError('Reader temporarily holds the destination')
        original(source, destination)
    monkeypatch.setattr(state.os, 'replace', replace)
    state.write_json(tmp_path / 'state.json', {'value': 42})
    assert json.loads((tmp_path / 'state.json').read_text()) == {'value': 42}
    assert len(attempts) == 3


def test_settings_validate_the_whole_request_without_partial_application():
    from robot_control.auto.runtime import validate_settings

    assert validate_settings(INITIAL) == INITIAL
    for patch in [{'noise_scale': float('nan')}, {'noise_scale': True}, {'num_steps': 0},
                  {'num_steps': 10.5}, {'near_noise_scale': .9}, {'inference': 'other'}, {'model': 'new-model'}]:
        with pytest.raises(ValueError):
            validate_settings({**INITIAL, **patch})
    with pytest.raises(ValueError):
        validate_settings({**INITIAL, 'near_noise_scale': .3}, supports_target=False)


def test_requested_prediction_and_piece_settings_have_separate_acknowledgements(tmp_path):
    from robot_control.auto.runtime import RuntimeTuning, request_settings

    tuning = RuntimeTuning(tmp_path, INITIAL, supports_target=True)
    first = tuning.snapshot()
    assert tuning.begin_piece() == 'async'
    wanted = {**INITIAL, 'noise_scale': .5, 'inference': 'sync', 'num_steps': 20}
    request_settings(tmp_path, wanted, first['revision'], first['session_id'])
    before = tuning.status()
    assert before['active']['noise_scale'] == .8 and before['active']['inference'] == 'async'
    computed = tuning.snapshot()
    tuning.mark_prediction(computed, .5)
    after = tuning.status()
    assert after['active']['noise_scale'] == .5 and after['active']['num_steps'] == 20
    assert after['active']['inference'] == 'async'
    assert after['pending_piece']
    from robot_control.auto.state import AutoState
    state = AutoState(tmp_path)
    state.set(settings={'model': 'current-model'})
    state.set(runtime=after)
    assert state.data['settings'] == {'model': 'current-model', **after['active']}
    assert tuning.begin_piece() == 'sync'
    assert not tuning.status()['pending_piece']
    history = [json.loads(line) for line in (tmp_path / 'settings-history.jsonl').read_text().splitlines()]
    assert history[-1]['settings'] == wanted
    assert not (tmp_path / 'control.json').exists()  # Tuning must never issue Marche.


def test_stale_tabs_invalid_requests_and_unknown_sessions_cannot_change_settings(tmp_path):
    from robot_control.auto.runtime import RuntimeTuning, request_settings

    tuning = RuntimeTuning(tmp_path, INITIAL)
    first = tuning.snapshot()
    request_settings(tmp_path, {**INITIAL, 'noise_scale': 1}, 0, first['session_id'])
    for revision, session in [(0, first['session_id']), (1, 'previous-session')]:
        with pytest.raises(ValueError):
            request_settings(tmp_path, INITIAL, revision, session)
    assert tuning.snapshot()['settings']['noise_scale'] == 1
    with pytest.raises(ValueError):
        request_settings(tmp_path, {**INITIAL, 'noise_scale': -1}, 1, first['session_id'])
    assert tuning.snapshot()['revision'] == 1


def test_only_a_successful_prediction_is_acknowledged_and_corrupt_file_keeps_last_good(tmp_path):
    from robot_control.auto.runtime import RuntimeTuning

    tuning = RuntimeTuning(tmp_path, INITIAL)
    (tmp_path / 'tuning.json').write_text('{broken')
    assert tuning.snapshot()['settings'] == INITIAL
    assert tuning.status()['prediction_revision'] is None


def test_session_adopts_a_new_mode_only_when_the_next_piece_starts(tmp_path):
    from robot_control.auto.runtime import RuntimeTuning, request_settings
    from types import SimpleNamespace
    import numpy as np
    from robot_control.auto.session import Bridge, SessionLoop
    from robot_control.auto.chunker import LiveChunker

    trial = SimpleNamespace(phase='modele', model_state=lambda state: state,
                            after_model=lambda tick, state, order: order)
    piece = SimpleNamespace(task='Pick the circle', centre_m=(.1, -.15))
    loop = SessionLoop(Bridge(), lambda *args: (trial, None),
                       LiveChunker(lambda frame: np.zeros((50, 6)), 'sync'), False, log=lambda line: None)
    frame = lambda: {'observation.state': np.zeros(6)}
    erase = lambda scene, view, image: image
    tuning = RuntimeTuning(tmp_path, {**INITIAL, 'inference': 'sync'})
    loop.runtime = tuning
    loop.bridge.submit(piece, 'case_1_1')
    loop.step(frame(), erase)
    old = tuning.snapshot()
    request_settings(tmp_path, INITIAL, old['revision'], old['session_id'])
    loop.step(frame(), erase)
    assert loop.chunker.mode == 'sync'
    loop._start(frame(), (piece, 'case_1_1'))
    assert loop.chunker.mode == 'async'


def test_http_settings_are_local_validated_pending_and_never_start_the_arm(tmp_path):
    import threading
    import urllib.request
    import urllib.error
    from robot_control.auto.web import serve
    from robot_control.auto.state import AutoState
    from robot_control.auto.runtime import RuntimeTuning

    tuning = RuntimeTuning(tmp_path, INITIAL)
    state = AutoState(tmp_path)
    state.set(runtime=tuning.status(), live_controls=True)
    server = serve(tmp_path, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f'http://127.0.0.1:{server.server_address[1]}'
    def post(body, origin=None):
        headers = {'Content-Type': 'application/json'}
        if origin: headers['Origin'] = origin
        request = urllib.request.Request(url + '/settings', data=json.dumps(body).encode(), headers=headers)
        return json.load(urllib.request.urlopen(request))
    try:
        snap = tuning.snapshot()
        body = {'session_id': snap['session_id'], 'revision': 0, 'settings': {**INITIAL, 'noise_scale': .5}}
        assert post(body)['revision'] == 1
        saved = json.load(urllib.request.urlopen(url + '/state.json'))['runtime']
        assert saved['requested']['noise_scale'] == .5
        assert saved['active']['noise_scale'] == .8 and saved['pending_prediction']
        assert not (tmp_path / 'control.json').exists()
        with pytest.raises(urllib.error.HTTPError) as error:
            post({**body, 'revision': 1, 'settings': {**INITIAL, 'noise_scale': -1}})
        assert error.value.code == 400
        with pytest.raises(urllib.error.HTTPError) as error:
            post({**body, 'revision': 1}, origin='https://untrusted.example')
        assert error.value.code == 403
        assert tuning.snapshot()['revision'] == 1
    finally:
        server.shutdown()
        server.server_close()


def test_overlapping_workers_cannot_mutate_a_model_mid_prediction(tmp_path, monkeypatch):
    import threading
    from types import SimpleNamespace
    import torch
    from lerobot.policies import utils
    from scripts.rollout_v2 import chunk_predictor
    from robot_control.auto.runtime import RuntimeTuning, request_settings

    entered, release = threading.Event(), threading.Event()
    steps_seen = []
    config = SimpleNamespace(chunk_size=4, max_action_dim=8, use_amp=False, num_steps=10)
    def predict(observation, noise=None):
        steps_seen.append(config.num_steps)
        if len(steps_seen) == 1:
            entered.set()
            assert release.wait(5)
            assert config.num_steps == 10
        return torch.zeros((1, 4, 2))
    policy = SimpleNamespace(config=config, model=SimpleNamespace(sample_noise=lambda shape, device: torch.ones(shape)),
                             predict_action_chunk=predict)
    engine = SimpleNamespace(_device=torch.device('cpu'), _policy=policy, _robot_type='so101_follower',
        _preprocessor=lambda x: x, _postprocessor=lambda x: x, _dataset_features={}, _ordered_action_keys=['a','b'])
    monkeypatch.setattr(utils, 'prepare_observation_for_inference', lambda observation, *args: observation)
    monkeypatch.setattr(utils, 'make_robot_action', lambda action, features: {'a': action[0], 'b': action[1]})
    tuning = RuntimeTuning(tmp_path, INITIAL)
    call = chunk_predictor(engine, runtime=tuning)
    errors = []
    def work():
        try: call({'__task': 'Pick the circle'})
        except Exception as error: errors.append(error)
    first = threading.Thread(target=work)
    second = threading.Thread(target=work)
    first.start()
    assert entered.wait(5)
    snap = tuning.snapshot()
    request_settings(tmp_path, {**INITIAL, 'num_steps': 20}, snap['revision'], snap['session_id'])
    second.start()
    assert config.num_steps == 10 and steps_seen == [10]
    release.set()
    first.join(5)
    second.join(5)
    assert not first.is_alive() and not second.is_alive() and not errors
    assert steps_seen == [10, 20]
    assert tuning.status()['prediction_revision'] == 1



def test_speed_horizon_and_threshold_are_validated_and_default_when_absent():
    import pytest

    from robot_control.auto.runtime import validate_settings

    base = {k: INITIAL[k] for k in ('noise_scale', 'near_noise_scale', 'num_steps', 'inference')}
    for patch in ({'grasp_timeout': 5}, {'grasp_timeout': 100}, {'tolerance': 0.01}, {'tolerance': 0.9},
                  {'cases': {'star': 'case_1_1'}}, {'cases': {**INITIAL['cases'], 'star': 'case_9_9'}}):
        with pytest.raises(ValueError):
            validate_settings({**INITIAL, **patch})
    for patch in ({'trash_speed': 0.2}, {'exchange_speed': 1.6}, {'max_attempts': 0}, {'max_attempts': 11}, {'max_attempts': 2.5}):
        with pytest.raises(ValueError):
            validate_settings({**INITIAL, **patch})
    assert validate_settings(base) == INITIAL                       # an old request without them keeps the usual behaviour
    for patch in ({'speed': 0.3}, {'speed': 1.6}, {'speed': float('nan')}, {'horizon': 9}, {'horizon': 51}, {'horizon': 25.5},
                  {'threshold': 0.4}, {'threshold': 0.95}):
        with pytest.raises(ValueError):
            validate_settings({**INITIAL, **patch})
    assert validate_settings({**INITIAL, 'speed': 0.6, 'horizon': 25, 'threshold': 0.6})['horizon'] == 25


def test_a_path_is_played_faster_or_slower_with_the_same_ends():
    import numpy as np

    from robot_control.target.trial import resample_path

    path = np.linspace([0, 0], [10, 20], 11)
    assert np.allclose(resample_path(path, 1.0), path)
    fast = resample_path(path, 2.0)
    assert len(fast) == 6 and np.allclose(fast[0], path[0]) and np.allclose(fast[-1], path[-1])
    slow = resample_path(path, 0.5)
    assert len(slow) == 21 and np.allclose(slow[1], [0.5, 1.0])


def test_a_chunk_cut_short_asks_for_the_next_one_by_its_own_length():
    import numpy as np

    from robot_control.auto.chunker import LiveChunker

    asked = []
    chunker = LiveChunker(lambda frame: asked.append(1) or np.zeros((20, 6)), 'async', chunk=50, threshold=0.7)
    chunker._result = (0, np.zeros((20, 6)))
    chunker._busy = True
    chunker.act(lambda: None)
    assert chunker.span == 20


def test_no_speed_above_one_is_accepted():
    import pytest

    from robot_control.auto.runtime import validate_settings

    base = {'noise_scale': .55, 'near_noise_scale': None, 'num_steps': 10, 'inference': 'async'}
    assert validate_settings({**base, 'speed': 1.0, 'exchange_speed': 1.0, 'trash_speed': 1.0})['speed'] == 1.0
    for key in ('speed', 'exchange_speed', 'trash_speed'):
        with pytest.raises(ValueError):
            validate_settings({**base, key: 1.1})


def test_saved_settings_are_what_a_new_session_starts_with(tmp_path):
    import pytest

    from robot_control.auto.runtime import RuntimeTuning, load_saved_settings, request_settings, save_current_settings

    with pytest.raises(ValueError):
        save_current_settings(tmp_path)                           # nothing to keep before a session exists
    assert load_saved_settings(tmp_path) == {}
    tuning = RuntimeTuning(tmp_path, INITIAL, supports_target=True)
    first = tuning.snapshot()
    request_settings(tmp_path, {**INITIAL, 'triangle_aim': 0.5, 'exchange_speed': 0.5, 'tolerance': 0.17}, first['revision'], first['session_id'])
    save_current_settings(tmp_path)
    saved = load_saved_settings(tmp_path)
    assert saved['triangle_aim'] == 0.5 and saved['exchange_speed'] == 0.5 and saved['tolerance'] == 0.17
    (tmp_path / 'saved-settings.json').write_text('{"speed": 9}', encoding='utf-8')            # a file no longer valid is ignored
    assert load_saved_settings(tmp_path) == {}
    assert RuntimeTuning(tmp_path, {**INITIAL, **saved}, supports_target=True).snapshot()['settings']['triangle_aim'] == 0.5


def test_write_json_waits_long_enough_for_a_slow_reader_and_cleans_up_when_it_gives_up(tmp_path, monkeypatch):
    from robot_control.auto import state
    real, failures = state.os.replace, {'left': 12}

    def busy(source, target):
        if failures['left']:
            failures['left'] -= 1
            raise PermissionError('antivirus or page still holds the destination')
        return real(source, target)

    monkeypatch.setattr(state.os, 'replace', busy)
    monkeypatch.setattr(state.time, 'sleep', lambda _s: None)
    state.write_json(tmp_path / 'state.json', {'value': 1})          # 12 refusals in a row are survived
    assert json.loads((tmp_path / 'state.json').read_text(encoding='utf-8')) == {'value': 1}

    monkeypatch.setattr(state.os, 'replace', lambda *_: (_ for _ in ()).throw(PermissionError('held')))
    with pytest.raises(PermissionError):
        state.write_json(tmp_path / 'other.json', {'value': 2})
    assert not list(tmp_path.glob('.*.tmp'))                          # no temporary file left behind


def test_a_display_state_that_cannot_be_written_never_stops_the_arm(tmp_path, monkeypatch):
    from robot_control.auto import state
    auto = state.AutoState(tmp_path)
    monkeypatch.setattr(state, 'write_json', lambda *_: (_ for _ in ()).throw(PermissionError('held')))
    auto.set(status='marche')                                         # must not raise inside the motor loop
    auto.log('une ligne')
    assert auto.data['status'] == 'marche' and auto.save_errors == 2


def test_the_retreat_settings_are_validated_and_old_saved_settings_get_the_safe_defaults():
    from robot_control.auto.runtime import validate_settings

    old = {k: v for k, v in INITIAL.items() if k not in ('one_grip', 'retreat_lift', 'grasp_check', 'stiff_arm')}
    settled = validate_settings(old)                       # a saved-settings.json from before ADR-002
    assert settled['one_grip'] and settled['grasp_check'] and settled['retreat_lift'] == 6.0 and not settled['stiff_arm']
    for patch in [{'retreat_lift': 9}, {'retreat_lift': -1}, {'retreat_lift': True}, {'one_grip': 1}, {'stiff_arm': 'oui'}]:
        with pytest.raises(ValueError):
            validate_settings({**INITIAL, **patch})


def test_stiff_arm_changes_only_the_shoulder_and_elbow_gains_while_lerobot_configures(monkeypatch):
    from lerobot.robots.so_follower import so_follower
    from scripts.rollout_v2 import install_stiff_arm

    class Bus:
        def __init__(self):
            self.values = {}

        def write(self, name, motor, value, *args, **kwargs):
            self.values[(name, motor)] = value

        def read(self, name, motor):
            return self.values[(name, motor)]

    def configure(self):                                   # what LeRobot does: P 16 on every motor
        for motor in ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"):
            self.bus.write("P_Coefficient", motor, 16)

    monkeypatch.setattr(so_follower.SOFollower, "configure", configure)
    lines = []
    install_stiff_arm(lines.append)
    install_stiff_arm(lines.append)                       # a second install does not wrap twice
    robot = type("Robot", (), {})()
    robot.bus = Bus()
    so_follower.SOFollower.configure(robot)
    gains = {motor: value for (name, motor), value in robot.bus.values.items()}
    assert gains == {"shoulder_pan": 16, "shoulder_lift": 48, "elbow_flex": 48, "wrist_flex": 16, "wrist_roll": 16, "gripper": 16}
    assert "write" not in vars(robot.bus) and "shoulder_lift 48" in lines[-1]


def test_a_locked_state_file_never_makes_the_session_wait(tmp_path, monkeypatch):
    import time

    from robot_control.auto import state as module

    original = module.os.replace
    locked = {"until": time.monotonic() + 0.4}

    def replace(source, destination):
        if time.monotonic() < locked["until"]:
            raise PermissionError("the page is reading state.json")
        original(source, destination)

    monkeypatch.setattr(module.os, "replace", replace)
    state = module.AutoState(tmp_path, background=True)
    started = time.perf_counter()
    for index in range(20):
        state.log(f"ligne {index}")
        state.set(phase=index)
    assert time.perf_counter() - started < 0.05                    # 40 saves, no wait for the disk
    assert state.flush(3.0)
    written = json.loads((tmp_path / "state.json").read_text(encoding="utf-8"))
    assert written["phase"] == 19 and written["message"] == "ligne 19"     # the newest content ends on disk


def test_a_change_of_finish_grasp_on_the_page_is_kept_as_a_change():
    from pathlib import Path

    script = (Path(__file__).resolve().parents[2] / "robot_control" / "auto" / "dashboard.js").read_text(encoding="utf-8")
    line = next(l for l in script.splitlines() if ".onchange=edit" in l)
    assert "'finishGrasp'" in line
