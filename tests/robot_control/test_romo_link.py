"""Step 1 of the Romo mode: the link inside the cell, its small panel, and the arm kept still while Romo is on.
Fake Romo on this computer, fake camera; no arm."""

import itertools
import json
import socket
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import pytest

from robot_control.auto.session import Bridge
from robot_control.auto.web import start_in_thread
from robot_control.link.panel import Offer, accept_command, confirmable, motion_allowed, to_measure_picture, zone_owner
from robot_control.link.protocol import Phase
from robot_control.link.service import RomoLink, arm_is_at_rest, camera_measure, fresh_pictures
from robot_control.target.trial import REST


def test_the_zone_is_ours_only_while_we_place_and_unknown_after_a_fault():
    owners = {phase: zone_owner(phase) for phase in Phase}
    assert [p for p, o in owners.items() if o == "NOUS"] == [Phase.DEPOSE]
    assert owners[Phase.ROMO_EN_ZONE] == owners[Phase.CORRECTION] == "ROMO"
    assert owners[Phase.DEFAUT] == "INCONNUE"


OFFER = Offer("o-7", session="s1", demand=3, phase=Phase.DEPOSE, correction=0, shape="ROND", pose=(36, 36, 0),
              taken_at=100.0)
NOW = {"offer_id": "o-7", "session": "s1", "demand": 3, "phase": Phase.DEPOSE, "correction": 0, "now": 110.0,
       "used": frozenset(), "remeasured": (36, 36, 0)}


@pytest.mark.parametrize("change, ok", [
    ({}, True), ({"remeasured": (37, 36, 0)}, True),
    ({"offer_id": "o-6"}, False), ({"session": "s2"}, False), ({"demand": 4}, False), ({"phase": Phase.CORRECTION}, False),
    ({"correction": 1}, False), ({"now": 131.0}, False), ({"used": frozenset({"o-7"})}, False),
    ({"remeasured": (39, 36, 0)}, False), ({"remeasured": (36, 36, 8)}, False), ({"remeasured": None}, False),
])
def test_only_the_fresh_offer_shown_now_can_be_confirmed_once(change, ok):
    assert confirmable(OFFER, **{**NOW, **change}) is ok


@pytest.mark.parametrize("shape, shown, again, ok", [("HEXAGONE", 59, 1, True), ("ETOILE", 71, 1, True),
                                                     ("TRIANGLE", 179, -179, True), ("TRIANGLE", 0, 30, False)])
def test_the_second_measure_compares_angles_on_the_circle(shape, shown, again, ok):
    offer = Offer("o-1", "s1", 1, Phase.DEPOSE, 0, shape, (36, 36, shown), 100.0)
    assert confirmable(offer, **{**NOW, "offer_id": "o-1", "demand": 1, "remeasured": (36, 36, again)}) is ok


def test_an_old_or_repeated_panel_command_is_ignored():
    def command(**values):
        return {"session": "s1", "seq": 5, "kind": "confirm", "offer_id": "o-7", **values}

    assert accept_command(command(), session="s1", last_seq=4).kind == "confirm"
    for stale in (command(seq=4), command(seq=3, kind="on"), command(session="s0"), command(kind="move"),
                  command(seq=True), {"kind": "on"}, {}):
        assert accept_command(stale, session="s1", last_seq=4) is None


@pytest.mark.parametrize("request_kind", ["shape", "trash", "run", "off"])
def test_no_page_button_moves_the_arm_while_romo_is_on(request_kind):
    assert not motion_allowed(request_kind, romo_on=True)
    assert motion_allowed(request_kind, romo_on=False)


def test_the_picture_of_the_cell_is_converted_before_measuring():
    rgb = np.zeros((2, 2, 3), np.uint8)
    rgb[..., 0] = 250                                       # red in the cell's RGB
    assert to_measure_picture(rgb)[0, 0].tolist() == [0, 0, 250]


def test_the_arm_is_at_rest_only_when_folded_with_nothing_in_progress():
    assert arm_is_at_rest(REST, busy=False)
    assert not arm_is_at_rest(REST, busy=True)
    assert not arm_is_at_rest(REST + np.array([0, 40.0, 0, 0, 0, 0]), busy=False)
    assert not arm_is_at_rest(None, busy=False)


def camera(bridge, stop, frozen=False):
    """The cell's loop pushing pictures; frozen: the same picture again and again."""
    count = 0
    while not stop.is_set():
        count += 0 if frozen else 1
        bridge.push(np.full((4, 4, 3), count % 250, np.uint8))
        time.sleep(0.01)


@pytest.fixture
def bridge():
    value, stop = Bridge(), threading.Event()
    value.arm_at_rest = True
    thread = threading.Thread(target=camera, args=(value, stop), daemon=True)
    thread.start()
    yield value
    stop.set()
    thread.join(timeout=2)


def test_seven_different_pictures_taken_after_the_phase_started_are_used(bridge):
    start = bridge.frame_count
    pictures = fresh_pictures(bridge, after=start, timeout_s=3)
    assert len(pictures) == 7 and len({int(p[0, 0, 0]) for p in pictures}) == 7
    assert all(int(p[0, 0, 0]) > start % 250 for p in pictures)


def test_a_frozen_camera_gives_no_measure():
    value, stop = Bridge(), threading.Event()
    threading.Thread(target=camera, args=(value, stop, True), daemon=True).start()
    with pytest.raises(ValueError):
        fresh_pictures(value, after=0, timeout_s=0.6)
    stop.set()


def test_the_real_measure_reads_the_cells_rgb_pictures(monkeypatch):
    """The cell's pictures are RGB: a piece drawn on a real picture of the top camera is found where it was drawn."""
    import cv2

    from robot_control.link import camera_pose
    from robot_control.target import live_scene
    from robot_control.target.conformity import PIECE_TOP_Z
    from robot_control.twin.store import load_twin_cameras

    root = Path(__file__).resolve().parents[2]
    empty = cv2.imread(str(root / "calibration" / "cameras" / "dessus.jpg"))
    monkeypatch.setattr(live_scene, "load_empty_cells", lambda: {"dessus": cv2.cvtColor(empty, cv2.COLOR_BGR2RGB)})
    stored = load_twin_cameras(root / "calibration" / "twin" / "cameras.json")
    camera = camera_pose.camera_from_picture(empty, stored.cameras["dessus"], stored.layout)
    centre = (np.array(camera_pose.load_origin()) + (36, 36)) / 1000
    turn = np.linspace(0, 2 * np.pi, 41)[:-1]
    outline = np.c_[centre + 0.01455 * np.c_[np.cos(turn), np.sin(turn)], np.full(40, PIECE_TOP_Z)]
    picture = empty.copy()
    cv2.fillPoly(picture, [np.round(camera.project(outline) * 16).astype(np.int32)], (35, 120, 245), cv2.LINE_AA, shift=4)
    x, y, angle = camera_measure()("ROND", [cv2.cvtColor(picture, cv2.COLOR_BGR2RGB)] * 7)
    assert angle == 0 and np.hypot(x - 36, y - 36) <= 3


class Romo:
    """Pierre's side, held by the test."""

    def __init__(self, port):
        self.socket = socket.create_connection(("127.0.0.1", port), timeout=5)
        self.data = b""

    def send(self, *messages):
        self.socket.sendall("".join(f"{m}@" for m in messages).encode())

    def read(self):
        while b"@" not in self.data:
            chunk = self.socket.recv(4096)
            assert chunk
            self.data += chunk
        first, _, self.data = self.data.partition(b"@")
        return first.decode()

    def silent(self):
        self.socket.settimeout(0.5)
        with pytest.raises(TimeoutError):
            self.socket.recv(4096)
        self.socket.settimeout(5)


def wait_for(condition, seconds=5.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.02)
    return False


@pytest.fixture
def link(tmp_path, bridge):
    measured = {"pose": (36, 36, 0)}
    value = RomoLink(bridge, measure=lambda shape, pictures: measured["pose"], config_file=tmp_path / "config.json",
                     stop_robot=lambda: None, log=lambda line: None)
    value.measured = measured
    yield value
    value.off()


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


SEQUENCE = itertools.count(1)


def do(link, kind, **extra):
    return link.command({"session": link.session, "seq": next(SEQUENCE), "kind": kind, **extra})


def to_depose(link):
    port = free_port()
    ok, why = do(link, "on", host="127.0.0.1", port=port)
    assert ok, why
    romo = Romo(port)
    romo.send("ROMO_ONLINE", "START", "DEMANDE,ROND")
    assert [romo.read(), romo.read()] == ["IA_ONLINE", "START_OK"]
    assert wait_for(lambda: link.status()["phase"] == "DEMANDEE")
    assert do(link, "available")[0]
    assert romo.read() == "RESERVE_ZONE"
    romo.send("ZONE_OK")
    assert wait_for(lambda: link.status()["phase"] == "DEPOSE")
    return romo, port


@pytest.mark.parametrize('parallel', [False, True])
def test_automatic_link_start_request_zone_and_camera_handover(link, parallel):
    from types import SimpleNamespace
    from robot_control.link.automation import RomoAutomation

    controller = SimpleNamespace(retry_target=None, retry_count=0,
                                 attempts=SimpleNamespace(abandoned=lambda xy: False))
    auto = RomoAutomation(link, controller, SimpleNamespace(set_run=lambda value: None), parallel_trash=parallel)
    port = free_port()
    assert do(link, 'on', host='127.0.0.1', port=port)[0]
    romo = Romo(port)
    try:
        romo.send('ROMO_ONLINE', 'START')
        assert [romo.read(), romo.read()] == ['IA_ONLINE', 'START_OK']
        assert wait_for(lambda: link.status()['phase'] == 'LIBRE')
        assert not link.bridge.motion_locked.is_set()
        assert auto.select([]) == (True, 'trash')
        romo.send('DEMANDE,TRIANGLE')
        assert wait_for(lambda: link.status()['phase'] == 'DEMANDEE')
        assert link.bridge.motion_locked.is_set()
        piece = SimpleNamespace(conform=True, shape='triangle', centre_m=(.1, -.1))
        assert auto.select([piece]) == (False, None)
        assert romo.read() == 'RESERVE_ZONE'
        assert link.bridge.motion_locked.is_set()
        romo.send('ZONE_OK')
        assert wait_for(lambda: link.status()['phase'] == 'DEPOSE')
        assert auto.select([piece]) == (True, 'triangle')
        assert not link.bridge.motion_locked.is_set()
        link._measured = lambda shape, after: (30, 40, 90)
        auto.completed(piece, SimpleNamespace(success=True, stopped=False), True)
        assert link.bridge.motion_locked.is_set()
        assert link.status()['offer'] is None
        romo.silent()
        auto._rest_since -= 2
        assert auto.select([piece]) == (False, None)
        assert romo.read() == 'FORME_PRESENTE,TRIANGLE,30,45,0'   # measured (30,40,90) in Pierre's zero (ADR-005)
        assert link.bridge.motion_locked.is_set()
        romo.send('RESERVE_ZONE')
        assert romo.read() == 'ZONE_OK'
        assert wait_for(lambda: link.status()['phase'] == 'ROMO_EN_ZONE')
        assert link.bridge.motion_locked.is_set() is (not parallel)
        assert auto.select([piece]) == ((True, 'trash') if parallel else (False, None))
        romo.send('PIECE_NON_DETECTEE,TRIANGLE')
        assert wait_for(lambda: link.status()['phase'] == 'CORRECTION')
        link._measured = lambda shape, after: (32, 41, 90)
        auto._next_measure = 0
        auto._rest_since -= 2
        assert auto.select([piece]) == (False, None)
        assert romo.read() == 'FORME_PRESENTE,TRIANGLE,32,46,0'   # (32,41,90) in Pierre's zero
        romo.send('RESERVE_ZONE')
        assert romo.read() == 'ZONE_OK'
        romo.send('ZONE_LIBRE')
        assert romo.read() == 'ACK'
        assert wait_for(lambda: link.status()['phase'] == 'LIBRE')
        assert auto.select([]) == (True, 'trash')
    finally:
        romo.socket.close()


def test_romo_never_gets_the_zone_while_our_arm_is_not_at_rest(link, bridge):
    from types import SimpleNamespace
    from robot_control.link.automation import RomoAutomation

    romo, _ = to_depose(link)
    controller = SimpleNamespace(retry_target=None, retry_count=0,
                                 attempts=SimpleNamespace(abandoned=lambda xy: False))
    auto = RomoAutomation(link, controller, SimpleNamespace(set_run=lambda value: None))
    try:
        link._measured = lambda shape, after: (30, 40, 90)
        piece = SimpleNamespace(conform=True, shape='circle', centre_m=(.1, -.1))
        auto.completed(piece, SimpleNamespace(success=True, stopped=False), True)
        auto._rest_since -= 2
        assert do(link, 'measure')[0]
        offer = link.status()['offer']
        bridge.arm_at_rest = False                                          # the arm moved: nothing is announced
        assert do(link, 'confirm', offer_id=offer['id'])[0] is False
        romo.silent()
        bridge.arm_at_rest = True
        assert do(link, 'measure')[0]
        assert do(link, 'confirm', offer_id=link.status()['offer']['id']) == (True, '')
        assert romo.read() == 'FORME_PRESENTE,ROND,30,40,90'
        bridge.arm_at_rest = False                                          # moved before Romo asks: zone refused
        romo.send('RESERVE_ZONE')
        assert romo.read() == 'ABANDON_IA'
        assert link.bridge.motion_locked.is_set()
    finally:
        romo.socket.close()


def test_nothing_listens_until_romo_is_switched_on_and_off_closes_the_port(link):
    port = free_port()
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", port), timeout=0.5)
    assert do(link, "on", host="127.0.0.1", port=port)[0] and link.status()["on"]
    assert do(link, "off")[0] and wait_for(lambda: not link.status()["on"])
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", port), timeout=0.5)


def test_the_address_is_asked_once_and_kept_for_this_pc_only(link):
    assert link.status()["config"] == {"host": "", "port": ""}          # nothing built in
    for bad in ({"host": "", "port": 5000}, {"host": "0.0.0.0", "port": 5000}, {"host": "romo", "port": 5000},
                {"host": "127.0.0.1", "port": 0}, {"host": "127.0.0.1", "port": "x"}):
        assert not do(link, "on", **bad)[0]
    port = free_port()
    do(link, "on", host="127.0.0.1", port=port)
    assert link.status()["config"] == {"host": "127.0.0.1", "port": port}


def test_romo_cannot_be_switched_on_while_the_arm_is_not_at_rest(link, bridge):
    bridge.arm_at_rest = False
    ok, why = do(link, "on", host="127.0.0.1", port=free_port())
    assert not ok and "repos" in why and not bridge.motion_locked.is_set()


def test_switching_on_locks_the_arm_and_off_unlocks_it(link, bridge):
    do(link, "on", host="127.0.0.1", port=free_port())
    assert bridge.motion_locked.is_set()
    do(link, "off")
    assert wait_for(lambda: not bridge.motion_locked.is_set())


def test_a_measure_is_sent_only_after_confirm_and_only_once(link):
    romo, _ = to_depose(link)
    ok, why = do(link, "measure")
    assert ok, why
    offer = link.status()["offer"]
    assert offer["pose"] == [36, 36, 0] and link.status()["zone"] == "NOUS"
    romo.silent()                                                      # measuring sends nothing
    assert do(link, "confirm", offer_id=offer["id"])[0]
    assert romo.read() == "FORME_PRESENTE,ROND,36,36,0"
    assert not do(link, "confirm", offer_id=offer["id"])[0]
    romo.silent()


def test_a_piece_that_moved_before_confirm_is_not_sent(link):
    romo, _ = to_depose(link)
    do(link, "measure")
    offer = link.status()["offer"]
    link.measured["pose"] = (50, 36, 0)
    ok, _ = do(link, "confirm", offer_id=offer["id"])
    assert not ok and link.status()["offer"] is None and link.status()["problem"]
    romo.silent()


def test_an_offer_from_before_a_correction_cannot_be_sent_again(link):
    romo, _ = to_depose(link)
    do(link, "measure")
    first = link.status()["offer"]["id"]
    do(link, "confirm", offer_id=first)
    romo.read()
    romo.send("RESERVE_ZONE")
    romo.read()
    romo.send("PIECE_NON_DETECTEE,ROND")
    assert wait_for(lambda: link.status()["phase"] == "CORRECTION")
    assert link.status()["offer"] is None and not do(link, "confirm", offer_id=first)[0]
    romo.silent()


def test_fault_and_a_lost_romo_leave_the_zone_unknown_and_the_arm_locked(link, bridge):
    romo, _ = to_depose(link)
    assert do(link, "fault")[0]
    assert romo.read() == "ABANDON_IA"
    assert wait_for(lambda: link.status()["phase"] == "DEFAUT")
    status = link.status()
    assert status["zone"] == "INCONNUE" and status["problem"] and bridge.motion_locked.is_set()


def test_romo_hanging_up_in_the_middle_is_a_fault_and_the_arm_stays_locked(link, bridge):
    romo, _ = to_depose(link)
    do(link, "measure")
    offer = link.status()["offer"]
    romo.socket.close()
    assert wait_for(lambda: link.status()["phase"] == "DEFAUT")
    assert link.status()["offer"] is None and bridge.motion_locked.is_set()
    assert not do(link, "confirm", offer_id=offer["id"])[0]


def test_switching_off_in_the_middle_of_a_transfer_warns_romo_and_closes_the_port(link, bridge):
    romo, port = to_depose(link)
    assert do(link, "off")[0]
    assert romo.read() == "ABANDON_IA"
    assert not link.status()["on"] and not bridge.motion_locked.is_set()
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", port), timeout=0.5)


def get(url):
    with urllib.request.urlopen(url, timeout=5) as response:
        return json.loads(response.read())


def post(base, path, body):
    request = urllib.request.Request(base + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read() or b"{}")


def test_the_page_routes_and_the_refusal_of_motion_buttons_while_romo_is_on(link, tmp_path):
    server = start_in_thread(tmp_path, 0, romo=link)
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        assert get(base + "/romo")["available"] and not get(base + "/romo")["on"]
        status, _ = post(base, "/romo", {"session": link.session, "seq": 1, "kind": "on", "host": "127.0.0.1",
                                         "port": free_port()})
        assert status == 200
        for path, body in (("/control", {"run": True}), ("/request", {"shape": "trash"}), ("/request", {"shape": "circle"}),
                           ("/off", {})):
            code, answer = post(base, path, body)
            assert code == 409 and "Romo" in answer["error"], (path, body)
        assert not (tmp_path / "control.json").exists()
        assert post(base, "/control", {"run": False})[0] == 200            # stopping is always allowed
        assert post(base, "/romo", {"session": "old", "seq": 9, "kind": "off"})[0] == 409
    finally:
        server.shutdown()


def test_a_page_without_a_romo_link_hides_the_panel(tmp_path):
    server = start_in_thread(tmp_path, 0)
    try:
        assert get(f"http://127.0.0.1:{server.server_address[1]}/romo") == {"available": False}
    finally:
        server.shutdown()


def test_the_arm_loop_refuses_any_trial_while_romo_is_on(tmp_path):
    from tests.robot_control.test_session import Piece, erase, frame, make_loop

    loop, seen, _ = make_loop(tmp_path)
    loop.bridge.motion_locked.set()
    held = loop.step(frame((1, 2, 3, 4, 5, 6)), erase)
    loop.bridge.submit(Piece(), "case_1_1")                              # even if something asks for a piece
    order = loop.step(frame((1, 2, 3, 4, 5, 6)), erase)
    assert loop.trial is None and not seen and list(order) == list(held)
    assert loop.bridge.result.stopped and "Romo" in loop.bridge.result.note


def test_the_arm_loop_refuses_off_while_romo_is_on_and_reports_its_rest(tmp_path):
    from tests.robot_control.test_session import erase, frame, make_loop

    loop, _, control = make_loop(tmp_path)
    loop.step(frame(tuple(REST)), erase)
    assert loop.bridge.arm_at_rest
    loop.bridge.motion_locked.set()
    control.write_text(json.dumps({"run": False, "release": True}))
    for _ in range(8):
        order = loop.step(frame(tuple(REST)), erase)
    assert loop._release is None and np.allclose(order, REST)


def test_tim_script_two_puzzles_with_absent_piece_and_correction():
    """The whole script of 3 December: connection, 4 pieces per puzzle, absent piece asked again, correction, STOP."""
    from robot_control.link.protocol import Local, State, on_local, on_message

    state, sent = State(), []

    def romo(text):
        nonlocal state
        step = on_message(state, text)
        state = step.state
        sent.extend(step.send)

    def ours(kind, pose=None):
        nonlocal state
        step = on_local(state, Local(kind, pose))
        state = step.state
        sent.extend(step.send)

    romo("ROMO_ONLINE"); romo("START")
    assert sent == ["IA_ONLINE", "START_OK"]
    for puzzle in range(2):
        for shape in ("ETOILE", "ROND", "HEXAGONE", "TRIANGLE"):
            sent.clear()
            romo(f"DEMANDE,{shape}")
            if shape == "ROND" and puzzle == 0:
                ours("ABSENT")
                assert sent == ["FORME_ABSENTE"]
                sent.clear()
                romo(f"DEMANDE,{shape}")                    # Romo asks again 2 s later
            ours("AVAILABLE")
            romo("ZONE_OK")
            ours("PLACED", (50, 50, 0))
            romo("RESERVE_ZONE")
            expected = ["RESERVE_ZONE", f"FORME_PRESENTE,{shape},50,50,0", "ZONE_OK"]
            if shape == "ETOILE":
                romo(f"PIECE_NON_DETECTEE,{shape}")
                ours("CORRECTED", (55, 48, 0))
                romo("RESERVE_ZONE")
                expected += [f"FORME_PRESENTE,{shape},55,48,0", "ZONE_OK"]
            romo("ZONE_LIBRE")
            assert sent == expected + ["ACK"]
    sent.clear()
    romo("STOP")
    assert sent == ["STOP_OK"] and state.phase.name == "ARRET"


def test_pierres_zero_is_edited_from_the_page_any_whole_degree_and_used_for_the_next_send(tmp_path, bridge):
    frame = tmp_path / "romo_frame.json"
    frame.write_text(json.dumps({"origin_mat_mm": [438.8, -172.8], "pierre": {"triangle_centre_shift_mm": 4.6}}),
                     encoding="utf-8")
    value = RomoLink(bridge, measure=lambda shape, pictures: (36, 36, 0), config_file=tmp_path / "config.json",
                     stop_robot=lambda: None, log=lambda line: None, zero_file=frame)
    assert value.status()["zero"]["offsets"]["TRIANGLE"] == -90
    offsets = {"TRIANGLE": 270, "ETOILE": -36, "HEXAGONE": 30, "ROND": -360}
    assert do(value, "zero", offsets=offsets, mode="pince") == (True, "")
    assert value.status()["zero"] == {"offsets": offsets, "mode": "pince", "problem": None}
    stored = json.loads(frame.read_text(encoding="utf-8"))
    assert stored["origin_mat_mm"] == [438.8, -172.8] and stored["pierre"]["triangle_centre_shift_mm"] == 4.6
    assert '"origin_mat_mm": [438.8, -172.8]' in frame.read_text(encoding="utf-8")
    for bad in ({**offsets, "TRIANGLE": 361}, {**offsets, "TRIANGLE": 1.5}, {**offsets, "TRIANGLE": True},
                {k: v for k, v in offsets.items() if k != "ROND"}, "x"):
        ok, why = do(value, "zero", offsets=bad, mode="pose")
        assert not ok and why
    assert not do(value, "zero", offsets=offsets, mode="autre")[0]
    assert value.status()["zero"]["offsets"] == offsets                  # a refusal changes nothing


def test_the_romo_test_button_reports_our_port_and_pings_romo(link, monkeypatch):
    from robot_control.link import service
    pinged = []
    monkeypatch.setattr(service, "_icmp_ping", lambda host: pinged.append(host) or host == "10.0.0.2")
    assert do(link, "ping")[0]
    assert not link.status()["diagnostic"]["ok"] and "aucune adresse" in link.status()["diagnostic"]["text"]
    port = free_port()
    assert do(link, "on", host="127.0.0.1", port=port)[0]
    assert do(link, "ping", romo_host="10.0.0.2")[0]
    report = link.status()["diagnostic"]
    assert not report["ok"] and "pas encore connecté" in report["text"] and "10.0.0.2 : répond" in report["text"]
    romo = Romo(port)
    assert wait_for(lambda: link.status()["connected"])
    assert do(link, "ping")[0]                                           # Romo's address is now known from its connection
    report = link.status()["diagnostic"]
    assert "connecté depuis 127.0.0.1" in report["text"] and pinged[-1] == "127.0.0.1"
    assert do(link, "off")[0]
    assert do(link, "ping", romo_host="romo")[0] and "IPv4" in link.status()["diagnostic"]["text"]
    del romo
