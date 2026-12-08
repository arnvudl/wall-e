"""Local demo scheduling without cameras or robot movement."""
from types import SimpleNamespace

from robot_control.auto.controller import RunResult
from tests.robot_control.test_auto import controller, piece


def test_demo_preserves_conformity_and_configured_shape_cells(tmp_path, monkeypatch):
    world = [piece(1, (.10, -.10), conform=False, shape='triangle'), piece(2, (.15, -.10), shape='circle')]
    cell, runner, state = controller(tmp_path, monkeypatch, world)
    cell.shape_cases = {'circle': 'case_1_2', 'triangle': 'case_1_1'}
    def run(target, case):
        runner.calls.append((target.tag, case))
        world[:] = [p for p in world if p.tag != target.tag]
        return RunResult(True)
    runner.run = run
    state.request_demo(0)
    cell.turn()
    cell.turn()
    assert len(runner.calls) == 2
    assert (cell.delivered, cell.trashed) == (1, 1)
    assert dict(runner.calls)[2] == 'case_1_2'
    assert state.wants_to_run()
    cell.turn()
    assert state.wants_to_run()  # stays ready for replenishment


def test_demo_deadline_finishes_current_piece_and_stops_before_next(tmp_path, monkeypatch):
    now = [0.0]
    monkeypatch.setattr('robot_control.auto.controller.time.monotonic', lambda: now[0])
    world = [piece(1, (.10, -.10)), piece(2, (.15, -.10))]
    cell, runner, state = controller(tmp_path, monkeypatch, world)
    def run(target, case):
        runner.calls.append((target.tag, case))
        world[:] = [p for p in world if p.tag != target.tag]
        now[0] = 121.0
        return RunResult(True)
    runner.run = run
    state.request_demo(120)
    cell.turn()
    cell.turn()
    assert len(runner.calls) == 1 and not state.wants_to_run()


def test_demo_waits_for_free_deposit_cell_without_stacking(tmp_path, monkeypatch):
    world = [piece(1, (.10, -.10))]
    cell, runner, state = controller(tmp_path, monkeypatch, world)
    monkeypatch.setattr('robot_control.auto.controller.pieces_in_cell', lambda *args: True)
    state.request_demo(300)
    cell.turn()
    assert not runner.calls and state.wants_to_run()
    assert 'occupée' in state.data['message']


def test_demo_is_cancelled_when_romo_is_enabled(tmp_path, monkeypatch):
    cell, runner, state = controller(tmp_path, monkeypatch, [])
    cell.coordinator = SimpleNamespace(link=SimpleNamespace(on=True), awaiting=lambda:False, select=lambda p:(False,None))
    state.request_demo(120)
    cell.turn()
    assert not runner.calls and not state.wants_to_run()


def test_demo_waits_for_its_normal_cell_instead_of_changing_destination(tmp_path, monkeypatch):
    world=[piece(1,(.10,-.10)),piece(2,(.15,-.10),shape=None)]
    cell,runner,state=controller(tmp_path,monkeypatch,world)
    monkeypatch.setattr('robot_control.auto.controller.pieces_in_cell',lambda pieces,scene,case:case=='case_1_1')
    runner.run=lambda target,case:(runner.calls.append((target.tag,case)),RunResult(True))[1]
    state.request_demo(0)
    cell.turn()
    assert runner.calls==[]
    assert state.wants_to_run()


def test_demo_continues_after_attempt_limit_without_infinite_retries(tmp_path,monkeypatch):
    world=[piece(1,(.10,-.10))]
    cell,runner,state=controller(tmp_path,monkeypatch,world)
    runner.run=lambda target,case:(runner.calls.append((target.tag,case)),RunResult(False,'vide',retryable=True))[1]
    state.request_demo(0)
    cell.turn();cell.turn();cell.turn()
    assert len(runner.calls)==2 and state.wants_to_run()


def test_demo_endpoint_requires_romo_off_and_valid_duration(tmp_path):
    import threading,json,urllib.request,urllib.error
    from robot_control.auto.web import serve
    from robot_control.auto.state import AutoState
    link=SimpleNamespace(on=True)
    server=serve(tmp_path,0,romo=link)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    def post(seconds):
        request=urllib.request.Request(f'http://127.0.0.1:{server.server_address[1]}/demo',
            data=json.dumps({'seconds':seconds}).encode(),headers={'Content-Type':'application/json'})
        return urllib.request.urlopen(request)
    try:
        import pytest
        with pytest.raises(urllib.error.HTTPError) as error:post(120)
        assert error.value.code==409
        link.on=False
        with pytest.raises(urllib.error.HTTPError) as error:post(1)
        assert error.value.code==400
        with post(300) as response:assert response.status==200
        state=AutoState(tmp_path)
        assert state.demo_request()['seconds']==300 and state.wants_to_run()
        state.set_run(False)
        assert state.demo_request() is None
    finally:
        server.shutdown();server.server_close()
