"""The optional cloud observer cannot command or delay the robot."""
import json
import threading
import time
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from robot_control.auto.vision_compare import ComparisonError, VisionComparison, normalize_pieces
from robot_control.auto.state import AutoState


def frame(state):
    piece = SimpleNamespace(shape='triangle', outline_px=np.array([[20, 10], [40, 10], [30, 40]]))
    image = np.full((100, 200, 3), 80, np.uint8)
    state.save_view(image, image, pieces=[piece])
    return image


def response():
    return {'candidates': [{'content': {'parts': [{'text': json.dumps({'pieces': [
        {'shape': 'triangle', 'center_yx': [200, 150], 'uncertainty': 'faible'}]})}]},
        'finishReason': 'STOP'}], 'usageMetadata': {'promptTokenCount': 1000, 'candidatesTokenCount': 150, 'thoughtsTokenCount': 100}}


def provider(method, payload, key):
    assert key == 'test-key'
    return {'totalTokens': 1000} if method == 'countTokens' else response()


def finished(service):
    deadline = time.monotonic() + 3
    while service.status()['status'] == 'running' and time.monotonic() < deadline:
        time.sleep(.005)
    assert service.status()['status'] != 'running'
    return service.status()


def service(tmp_path, monkeypatch, transport=provider, **kwargs):
    monkeypatch.setenv('GEMINI_API_KEY', 'test-key')
    state = AutoState(tmp_path)
    image = frame(state)
    observer = VisionComparison(tmp_path, state.comparison_snapshot, transport=transport, **kwargs)
    return observer, state, image


def test_snapshot_keeps_the_raw_image_and_detections_together(tmp_path):
    state = AutoState(tmp_path)
    image = frame(state)
    snapshot = state.comparison_snapshot()
    image[:] = 255
    assert snapshot['width'] == 200 and snapshot['height'] == 100
    assert snapshot['local'][0]['center_xy'] == pytest.approx([30, 20])
    decoded = cv2.imdecode(np.frombuffer(snapshot['jpeg'], np.uint8), cv2.IMREAD_COLOR)
    assert decoded.mean() == pytest.approx(80, abs=1)
    snapshot['local'][0]['center_xy'][0] = 999
    assert state.comparison_snapshot()['local'][0]['center_xy'][0] == 30


@pytest.mark.parametrize('point', [[float('nan'), 0], [0, float('inf')], [-1, 2], [2, 1001], [True, 2], ['20', 2], [1], None])
def test_untrusted_coordinates_are_rejected(point):
    with pytest.raises(ValueError):
        normalize_pieces({'pieces': [{'shape': 'triangle', 'center_yx': point}]}, 640, 360)


def test_only_image_positions_are_accepted_and_apex_is_not_used():
    pieces = normalize_pieces({'pieces': [{'shape': 'triangle', 'center_yx': [500, 250],
        'main_apex_yx': [0, 0], 'command': 'move', 'uncertainty': 'inconnue'}]}, 201, 101)
    assert pieces == [{'shape': 'triangle', 'center_xy': [50.0, 50.0], 'uncertainty': 'inconnue'}]
    with pytest.raises(ValueError):
        normalize_pieces({'pieces': [{'shape': 'robot', 'center_yx': [1, 2]}]}, 200, 100)


def test_analysis_is_async_frozen_and_never_writes_robot_controls(tmp_path, monkeypatch):
    entered, release = threading.Event(), threading.Event()

    def slow(method, payload, key):
        if method == 'generateContent':
            entered.set()
            assert release.wait(2)
        return provider(method, payload, key)

    observer, state, image = service(tmp_path, monkeypatch, slow)
    state.set(status='arrêté', queue=[])
    before = state.state_file.read_bytes()
    started = observer.start()
    assert started['status'] == 'running' and entered.wait(1)
    with pytest.raises(ComparisonError) as error:
        observer.start()
    assert error.value.code == 409
    # The displayed comparison must not switch to the next frame while the API is thinking.
    state.save_view(image + 50, image + 50, pieces=[])
    release.set()
    result = finished(observer)
    assert result['status'] == 'done' and result['local_count'] == 1 and result['gemini_count'] == 1
    assert result['image_id'] == started['image_id'] and result['matches'][0]['distance_px'] < 1
    assert observer.image(started['job_id']).startswith(b'\xff\xd8')
    assert state.state_file.read_bytes() == before
    assert not state.control_file.exists() and not (tmp_path/'tuning.json').exists()
    logged = [json.loads(line) for line in (tmp_path/'gemini'/'analyses.jsonl').read_text(encoding='utf-8').splitlines()]
    assert logged[0]['job_id'] == result['job_id'] and 'test-key' not in str(logged)


def test_missing_key_or_image_does_not_send_any_request(tmp_path, monkeypatch):
    calls = []
    monkeypatch.delenv('GEMINI_API_KEY', raising=False)
    observer = VisionComparison(tmp_path, lambda: None, transport=lambda *args: calls.append(args))
    with pytest.raises(ComparisonError):
        observer.start()
    monkeypatch.setenv('GEMINI_API_KEY', 'test-key')
    with pytest.raises(ComparisonError):
        observer.start()
    assert calls == []


def test_budget_survives_restart_and_errors_do_not_refund_a_possible_bill(tmp_path, monkeypatch):
    calls = []

    def fail(method, payload, key):
        calls.append(method)
        if method == 'generateContent':
            raise RuntimeError('test-key: secret diagnostic from provider')
        return {'totalTokens': 1000}

    observer, state, _ = service(tmp_path, monkeypatch, fail, budget_usd=.025)
    observer.start()
    result = finished(observer)
    assert result['status'] == 'error' and 'test-key' not in str(result)
    again = VisionComparison(tmp_path, state.comparison_snapshot, transport=fail, budget_usd=.025)
    again.start()
    second = finished(again)
    assert second['status'] == 'error' and calls.count('generateContent') == 1
    assert 'budget' in second['error'].lower()


def test_corrupt_budget_never_silently_resets_the_allowance(tmp_path, monkeypatch):
    observer, _, _ = service(tmp_path, monkeypatch)
    (tmp_path/'gemini').mkdir(); (tmp_path/'gemini'/'budget.json').write_text('broken', encoding='utf-8')
    observer.start()
    result = finished(observer)
    assert result['status'] == 'error' and 'budget' in result['error'].lower()


def test_oversized_input_does_not_generate_and_stale_frames_are_rejected(tmp_path, monkeypatch):
    calls = []

    def too_many(method, payload, key):
        calls.append(method)
        return {'totalTokens': 5001}

    observer, state, _ = service(tmp_path, monkeypatch, too_many)
    observer.start()
    assert finished(observer)['status'] == 'error' and calls == ['countTokens']
    snapshot = state.comparison_snapshot()
    snapshot['captured_at'] = time.time() - 120
    stale = VisionComparison(tmp_path, lambda: snapshot, transport=too_many)
    with pytest.raises(ComparisonError):
        stale.start()


def test_comparison_routes_preserve_robot_files_and_reject_cross_origin(tmp_path, monkeypatch):
    import urllib.error
    import urllib.request
    from robot_control.auto.web import start_in_thread

    observer, _, _ = service(tmp_path, monkeypatch)
    server = start_in_thread(tmp_path, 0, comparison=observer)
    base = f'http://127.0.0.1:{server.server_address[1]}'

    def post(body, origin=None):
        headers = {'Content-Type': 'application/json'}
        if origin:
            headers['Origin'] = origin
        return urllib.request.urlopen(urllib.request.Request(base+'/vision-compare', data=json.dumps(body).encode(), headers=headers), timeout=3)

    try:
        with pytest.raises(urllib.error.HTTPError) as error:
            post({}, 'https://elsewhere.invalid')
        assert error.value.code == 403
        with pytest.raises(urllib.error.HTTPError):
            post({'run': True})
        assert json.load(post({}))['status'] == 'running'
        result = finished(observer)
        status = json.load(urllib.request.urlopen(base+'/vision-compare', timeout=3))
        assert status['job_id'] == result['job_id']
        assert urllib.request.urlopen(base+'/vision-compare/image.jpg?job='+result['job_id'], timeout=3).read()[:2] == b'\xff\xd8'
        assert not (tmp_path/'control.json').exists()
    finally:
        server.shutdown()
        server.server_close()


def test_everything_lands_in_one_gemini_folder_with_the_images(tmp_path, monkeypatch):
    observer, _, _ = service(tmp_path, monkeypatch)
    observer.start()
    result = finished(observer)
    folder = tmp_path/'gemini'
    logged = [json.loads(line) for line in (folder/'analyses.jsonl').read_text(encoding='utf-8').splitlines()]
    assert logged[-1]['job_id'] == result['job_id']
    # The annotated picture and the raw frame sent to Google are kept with the job id, for later review.
    assert (folder/'images'/f"{result['job_id']}_annotee.jpg").read_bytes()[:2] == b'\xff\xd8'
    assert (folder/'images'/f"{result['job_id']}_brute.jpg").read_bytes()[:2] == b'\xff\xd8'
    assert logged[-1]['image_annotee'] == f"images/{result['job_id']}_annotee.jpg"
    assert json.loads((folder/'budget.json').read_text(encoding='utf-8'))['reserved_usd'] > 0
    assert not (tmp_path/'vision-comparisons.jsonl').exists() and not (tmp_path/'vision-compare-budget.json').exists()


def test_old_history_and_budget_are_carried_over_not_reset(tmp_path, monkeypatch):
    (tmp_path/'vision-compare-budget.json').write_text('{"reserved_usd": 0.4}', encoding='utf-8')
    (tmp_path/'vision-comparisons.jsonl').write_text('{"status": "done", "job_id": "old"}\n', encoding='utf-8')
    observer, _, _ = service(tmp_path, monkeypatch, budget_usd=.42)
    assert observer.status()['budget_reserved_usd'] == pytest.approx(.4)
    observer.start()
    assert 'budget' in finished(observer)['error'].lower()
    lines = (tmp_path/'gemini'/'analyses.jsonl').read_text(encoding='utf-8').splitlines()
    assert json.loads(lines[0])['job_id'] == 'old'
    assert (tmp_path/'vision-compare-budget.json').exists()   # originals are left in place


def test_a_running_analysis_can_be_cancelled_and_its_late_answer_is_ignored(tmp_path, monkeypatch):
    entered, release = threading.Event(), threading.Event()

    def slow(method, payload, key):
        if method == 'generateContent':
            entered.set()
            assert release.wait(2)
        return provider(method, payload, key)

    observer, _, _ = service(tmp_path, monkeypatch, slow)
    started = observer.start()
    assert entered.wait(1)
    cancelled = observer.cancel()
    assert cancelled['status'] == 'cancelled' and observer.status()['status'] == 'cancelled'
    with pytest.raises(ComparisonError):
        observer.cancel()                       # nothing left to cancel
    release.set()
    deadline = time.monotonic() + 3
    log = tmp_path/'gemini'/'analyses.jsonl'
    while time.monotonic() < deadline and len(log.read_text(encoding='utf-8').splitlines()) < 2:
        time.sleep(.005)
    lines = [json.loads(line) for line in log.read_text(encoding='utf-8').splitlines()]
    assert [line['status'] for line in lines] == ['cancelled', 'ignored_after_cancel']
    assert all(line['job_id'] == started['job_id'] for line in lines)
    assert lines[1]['estimated_cost_usd'] > 0     # the call may still be billed: keep the trace
    assert observer.status()['status'] == 'cancelled'   # the late answer never replaces the page state
    assert observer.start()['status'] == 'running'      # a new analysis is possible right away
    finished(observer)


def test_cancel_route_is_local_and_needs_an_empty_json_object(tmp_path, monkeypatch):
    import urllib.error
    import urllib.request
    from robot_control.auto.web import start_in_thread

    observer, _, _ = service(tmp_path, monkeypatch)
    server = start_in_thread(tmp_path, 0, comparison=observer)
    base = f'http://127.0.0.1:{server.server_address[1]}'

    def post(body, origin=None):
        headers = {'Content-Type': 'application/json'}
        if origin:
            headers['Origin'] = origin
        return urllib.request.urlopen(urllib.request.Request(base+'/vision-compare/cancel', data=json.dumps(body).encode(), headers=headers), timeout=3)

    try:
        with pytest.raises(urllib.error.HTTPError) as error:
            post({}, 'https://elsewhere.invalid')
        assert error.value.code == 403
        with pytest.raises(urllib.error.HTTPError) as error:
            post({})                             # nothing running
        assert error.value.code == 409
        with pytest.raises(urllib.error.HTTPError):
            post({'run': False})
        assert not (tmp_path/'control.json').exists()
    finally:
        server.shutdown()
        server.server_close()
