"""Romo schedules the cell only at piece boundaries, without hardware."""

from types import SimpleNamespace
import threading

from robot_control.link.automation import RomoAutomation
from robot_control.link.protocol import Phase, State


class Link:
    def __init__(self):
        self.on, self.connected = True, True
        self.state = State(Phase.LIBRE)
        self.demand = 0
        self.bridge = SimpleNamespace(arm_at_rest=True, motion_locked=threading.Event())
        self.sent = []
        self.log = lambda line: None

    def _send(self, text, phase):
        self.sent.append(text)
        return True, ''


def setup():
    link = Link()
    controller = SimpleNamespace(retry_target=None, retry_count=0,
                                 attempts=SimpleNamespace(abandoned=lambda xy: False))
    running = []
    state = SimpleNamespace(set_run=running.append)
    return RomoAutomation(link, controller, state), link, running


def piece(conform=True, shape='triangle'):
    return SimpleNamespace(conform=conform, shape=shape, centre_m=(.1, -.1))


def test_start_sorts_only_defective_pieces():
    auto, link, running = setup()
    assert auto.select([piece(), piece(False)]) == (True, 'trash')
    assert running[-1] is True


def test_request_reserves_only_after_the_controller_returns_from_current_piece():
    auto, link, _ = setup()
    link.state = State(Phase.DEMANDEE, 'TRIANGLE')
    assert link.sent == []
    assert auto.select([piece()]) == (False, None)
    assert link.sent == ['dispo']


def test_absent_shape_and_no_motion_before_zone_ok():
    auto, link, _ = setup()
    link.state = State(Phase.DEMANDEE, 'ROND')
    auto.select([piece()])
    assert link.sent == ['absente']
    for phase in (Phase.ATTENTE_START, Phase.ATTENTE_ZONE, Phase.ROMO_EN_ZONE,
                  Phase.CORRECTION, Phase.DEFAUT, Phase.ARRET):
        link.state = State(phase, 'ROND')
        assert auto.select([piece()]) == (False, None)


def test_zone_ok_selects_only_the_requested_conform_shape_and_cancels_trash_retry():
    auto, link, _ = setup()
    auto.controller.retry_target = piece(False)
    link.state = State(Phase.DEPOSE, 'TRIANGLE')
    assert auto.select([piece()]) == (True, 'triangle')
    assert auto.controller.retry_target is None


def test_reservation_and_delivery_require_measured_arm_at_rest():
    auto, link, _ = setup()
    link.bridge.arm_at_rest = False
    link.state = State(Phase.DEMANDEE, 'TRIANGLE')
    assert auto.select([piece()]) == (False, None)
    assert not link.sent


def test_failed_requested_pick_never_announces_a_piece():
    auto, link, _ = setup()
    link.state = State(Phase.DEPOSE, 'TRIANGLE')
    auto.completed(piece(), SimpleNamespace(success=False, stopped=False), False)
    assert link.sent == ['defaut']
    link.state = State(Phase.LIBRE)
    assert auto.select([piece(False)]) == (False, None)
    assert link.bridge.motion_locked.is_set()


def test_success_does_not_send_coordinates_without_fresh_camera_measurements(monkeypatch):
    auto, link, _ = setup()
    link.state = State(Phase.DEPOSE, 'TRIANGLE')
    def missing(shape, after):
        raise ValueError('caméra absente')
    link._measured = missing
    link.bridge.frame_count = 0
    auto.completed(piece(), SimpleNamespace(success=True, stopped=False), True)
    assert link.sent == ['defaut']


def test_confirmed_delivery_remeasures_and_sends_only_when_arm_is_out():
    auto, link, _ = setup()
    link.state = State(Phase.DEPOSE, 'TRIANGLE')
    link.bridge.frame_count = 10
    calls = []
    def measured(shape, after):
        calls.append((shape, after))
        return (30, 40, 90)
    link._measured = measured
    auto.completed(piece(), SimpleNamespace(success=True, stopped=False), True)
    assert len(calls) == 2
    assert link.sent == ['posee 30 40 90']


def test_piece_moved_between_measurements_never_hands_over_zone():
    auto, link, _ = setup()
    link.state = State(Phase.DEPOSE, 'TRIANGLE')
    link.bridge.frame_count = 10
    poses = iter([(30, 40, 90), (50, 40, 90)])
    link._measured = lambda shape, after: next(poses)
    auto.completed(piece(), SimpleNamespace(success=True, stopped=False), True)
    assert link.sent == ['defaut']


def test_real_controller_sorts_no_conform_piece_while_romo_is_free(tmp_path, monkeypatch):
    from tests.robot_control.test_auto import controller, piece as info
    world = [info(1, (.10, -.10)), info(2, (.15, -.10), conform=False)]
    cell, runner, state = controller(tmp_path, monkeypatch, world)
    link = Link()
    cell.coordinator = RomoAutomation(link, cell, state)
    cell.turn()
    assert [tag for tag, _ in runner.calls] == [2]
    cell.turn()
    assert [tag for tag, _ in runner.calls] == [2]


def test_request_during_trash_run_finishes_it_before_reserving(tmp_path, monkeypatch):
    from tests.robot_control.test_auto import controller, piece as info
    world = [info(1, (.10, -.10), shape='triangle'), info(2, (.15, -.10), conform=False)]
    cell, runner, state = controller(tmp_path, monkeypatch, world)
    link = Link()
    cell.coordinator = RomoAutomation(link, cell, state)
    original = runner.run
    def run(target, case):
        link.state = State(Phase.DEMANDEE, 'TRIANGLE')
        assert not link.sent
        return original(target, case)
    runner.run = run
    cell.turn()
    assert [tag for tag, _ in runner.calls] == [2] and not link.sent
    cell.turn()
    assert link.sent == ['dispo'] and len(runner.calls) == 1
