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
        self.offers = []
        self.log = lambda line: None

    def measure_offer(self):
        self.offers.append(self.state)
        return True, ''

    def confirm_offer(self):
        self.state = State(Phase.ATTENTE_RESERVATION, self.state.shape)
        return True, ''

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


def test_placed_piece_waits_for_settling_then_sends_automatically():
    auto, link, running = setup()
    link.state = State(Phase.DEPOSE, 'TRIANGLE')
    auto.completed(piece(), SimpleNamespace(success=True, stopped=False), True)
    assert link.offers == [] and link.sent == []
    assert link.bridge.motion_locked.is_set() and running[-1] is False
    assert auto.awaiting()
    auto._rest_since -= 2
    assert auto.select([piece()]) == (False, None)
    assert len(link.offers) == 1 and link.state.phase is Phase.ATTENTE_RESERVATION
    auto.select([piece()])
    assert len(link.offers) == 1


def test_correction_sends_automatically_and_keeps_arm_still():
    auto, link, _ = setup()
    link.state = State(Phase.CORRECTION, 'ETOILE', retries=1)
    assert auto.select([piece(shape='star')]) == (False, None)
    auto._rest_since -= 2
    assert auto.select([piece(shape='star')]) == (False, None)
    assert len(link.offers) == 1 and link.state.phase is Phase.ATTENTE_RESERVATION
    assert link.bridge.motion_locked.is_set()


def test_next_demand_is_not_paused_by_the_previous_piece():
    auto, link, _ = setup()
    link.state = State(Phase.DEPOSE, 'TRIANGLE')
    auto.completed(piece(), SimpleNamespace(success=True, stopped=False), True)
    link.demand += 1                                               # sent, Romo took it, then asked again
    link.state = State(Phase.DEPOSE, 'TRIANGLE')
    assert not auto.awaiting()
    assert auto.select([piece()]) == (True, 'triangle')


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


def test_missed_requested_pick_is_retried_before_any_fault(tmp_path, monkeypatch):
    from tests.robot_control.test_auto import controller, piece as info
    world = [info(1, (.10, -.10), shape='triangle')]
    cell, runner, state = controller(tmp_path, monkeypatch, world, fail={1})
    from robot_control.auto.controller import RunResult
    original = runner.run
    runner.run = lambda target, case: (original(target, case) if not runner.fail
                                       else (runner.calls.append((target.tag, case)), RunResult(False, 'raté', retryable=True))[1])
    link = Link()
    cell.coordinator = RomoAutomation(link, cell, state)
    link.state = State(Phase.DEPOSE, 'TRIANGLE')
    cell.turn()
    assert link.sent == [] and cell.retry_target is not None
    runner.fail.clear()
    cell.turn()
    assert len(runner.calls) == 2 and len(link.offers) == 0 and link.sent == []
    assert cell.coordinator.awaiting()


def test_occupied_romo_cell_is_a_fault_not_a_silent_wait(tmp_path, monkeypatch):
    from tests.robot_control.test_auto import controller, piece as info
    world = [info(1, (.10, -.10), shape='triangle')]
    cell, runner, state = controller(tmp_path, monkeypatch, world)
    cell.measure_deliveries = True
    import robot_control.auto.controller as module
    monkeypatch.setattr(module, 'pieces_in_cell', lambda pieces, scene, case: True)
    link = Link()
    cell.coordinator = RomoAutomation(link, cell, state)
    link.state = State(Phase.DEPOSE, 'TRIANGLE')
    assert cell.turn() == 'stopped'
    assert runner.calls == [] and link.sent == ['defaut']


def test_automatic_delivery_waits_then_retries_and_sends_once(monkeypatch):
    now = [0.0]
    monkeypatch.setattr('robot_control.link.automation.time.monotonic', lambda: now[0])
    auto, link, running = setup()
    link.state = State(Phase.DEPOSE, 'TRIANGLE')
    link.confirm_offer = lambda: (setattr(link, 'state', State(Phase.ATTENTE_RESERVATION, 'TRIANGLE')) or (True, ''))
    outcomes = iter([(False, 'pas encore nette'), (True, '')])
    def measure():
        link.offers.append(link.state)
        return next(outcomes)
    link.measure_offer = measure
    auto.completed(piece(), SimpleNamespace(success=True, stopped=False), False)
    assert not auto._faulted and not link.sent and not link.offers
    now[0] = 1.1
    auto.select([])
    assert len(link.offers) == 1 and not auto._faulted
    now[0] = 2.0
    auto.select([])
    assert len(link.offers) == 1
    now[0] = 3.2
    auto.select([])
    assert link.state.phase is Phase.ATTENTE_RESERVATION
    now[0] = 8.0
    auto.select([])
    assert len(link.offers) == 2 and running[-1] is False


def test_delivery_does_not_measure_until_continuous_measured_rest(monkeypatch):
    now = [0.0]
    monkeypatch.setattr('robot_control.link.automation.time.monotonic', lambda: now[0])
    auto, link, _ = setup()
    link.state = State(Phase.DEPOSE, 'TRIANGLE')
    link.bridge.arm_at_rest = False
    auto.completed(piece(), SimpleNamespace(success=True, stopped=False))
    now[0] = 3.0
    auto.select([])
    assert not link.offers
    link.bridge.arm_at_rest = True
    auto.select([])
    assert not link.offers


def test_real_controller_skips_quarter_cell_gate_after_romo_drop(tmp_path, monkeypatch):
    from tests.robot_control.test_auto import controller, piece as info
    world = [info(1, (.10, -.10), shape='triangle')]
    cell, runner, state = controller(tmp_path, monkeypatch, world)
    link = Link()
    link.state = State(Phase.DEPOSE, 'TRIANGLE')
    cell.coordinator = RomoAutomation(link, cell, state)
    cell.measure_deliveries = True
    monkeypatch.setattr('robot_control.auto.controller.pieces_in_cell', lambda *args: False)
    original = cell.look
    def look(*args, **kwargs):
        assert not kwargs.get('delivery'), 'old quarter-cell measurement must not run'
        return original(*args, **kwargs)
    cell.look = look
    cell.turn()
    assert cell.coordinator.awaiting() and not cell.coordinator._faulted
    assert cell.failed == 0 and not link.sent
    cell.coordinator._rest_since -= 2
    cell.turn()
    assert len(runner.calls) == 1 and cell.delivered == 1


def test_unstable_confirmation_retries_without_announcing_or_fault(monkeypatch):
    now = [0.0]
    monkeypatch.setattr('robot_control.link.automation.time.monotonic', lambda: now[0])
    auto, link, _ = setup()
    link.state = State(Phase.DEPOSE, 'TRIANGLE')
    confirmations = []
    def confirm():
        confirmations.append(True)
        if len(confirmations) == 1:
            return False, 'pièce encore en mouvement'
        link.state = State(Phase.ATTENTE_RESERVATION, 'TRIANGLE')
        return True, ''
    link.confirm_offer = confirm
    auto.completed(piece(), SimpleNamespace(success=True, stopped=False))
    now[0] = 1.1
    auto.select([])
    assert len(confirmations) == 1 and not auto._faulted and not link.sent
    now[0] = 3.2
    auto.select([])
    assert len(confirmations) == 2 and link.state.phase is Phase.ATTENTE_RESERVATION
    auto.select([])
    assert len(confirmations) == 2


def test_waiting_camera_does_not_analyse_feed_again(tmp_path, monkeypatch):
    from tests.robot_control.test_auto import controller
    cell, _, state = controller(tmp_path, monkeypatch, [])
    link = Link()
    link.state = State(Phase.DEPOSE, 'TRIANGLE')
    cell.coordinator = RomoAutomation(link, cell, state)
    cell.coordinator.completed(piece(), SimpleNamespace(success=True, stopped=False))
    monkeypatch.setattr(cell, 'look', lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError('redundant feed analysis')))
    cell.turn()
    assert cell.coordinator.awaiting()


def test_reserved_triangle_missing_once_does_not_abort(monkeypatch):
    now = [0.0]
    monkeypatch.setattr('robot_control.link.automation.time.monotonic', lambda: now[0])
    auto, link, _ = setup()
    link.state = State(Phase.DEPOSE, 'TRIANGLE')
    assert auto.select([]) == (False, 'triangle')
    assert not link.sent and not auto._faulted
    now[0] = 2.0
    assert auto.select([piece()]) == (True, 'triangle')
    assert not link.sent


def test_reserved_triangle_stays_missing_notifies_pierre_after_grace(monkeypatch):
    now = [0.0]
    monkeypatch.setattr('robot_control.link.automation.time.monotonic', lambda: now[0])
    auto, link, _ = setup()
    link.state = State(Phase.DEPOSE, 'TRIANGLE')
    auto.select([])
    now[0] = 6.1
    auto.select([])
    assert link.sent == ['prise_ratee'] and not auto._faulted


def test_second_missed_pick_waits_for_rest_then_reports_absent(monkeypatch):
    # The control loop marks the arm at rest one tick after the result: never a fault for that instant.
    now = [0.0]
    monkeypatch.setattr('robot_control.link.automation.time.monotonic', lambda: now[0])
    auto, link, running = setup()
    link.state = State(Phase.DEPOSE, 'TRIANGLE')
    link.bridge.arm_at_rest = False
    auto.completed(piece(), SimpleNamespace(success=False, stopped=False, retryable=True))
    assert not link.sent and not auto._faulted
    now[0] = 1.0
    assert auto.select([piece()]) == (False, None)
    assert not link.sent and link.bridge.motion_locked.is_set()
    link.bridge.arm_at_rest = True
    auto.select([piece()])
    assert link.sent == ['prise_ratee'] and not auto._faulted and running[-1] is False


def test_missed_pick_without_rest_after_grace_is_a_fault(monkeypatch):
    now = [0.0]
    monkeypatch.setattr('robot_control.link.automation.time.monotonic', lambda: now[0])
    auto, link, _ = setup()
    link.state = State(Phase.DEPOSE, 'TRIANGLE')
    link.bridge.arm_at_rest = False
    auto.completed(piece(), SimpleNamespace(success=False, stopped=False, retryable=True))
    now[0] = 5.1
    auto.select([piece()])
    assert auto._faulted and link.sent == ['defaut']

def test_parallel_trash_requires_opt_in_and_reservation_ack():
    auto, link, running = setup()
    auto.parallel_trash = True
    link.state = State(Phase.ATTENTE_RESERVATION, 'TRIANGLE')
    assert auto.select([piece(False)]) == (False, None)
    link.state = State(Phase.ROMO_EN_ZONE, 'TRIANGLE')
    assert auto.parallel_trash_allowed(link.state)
    assert auto.select([piece(), piece(False)]) == (True, 'trash')
    link.state = State(Phase.CORRECTION, 'TRIANGLE')
    assert not auto.parallel_trash_allowed(link.state)
