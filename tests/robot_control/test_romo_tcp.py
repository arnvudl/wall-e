"""The network side of the Romo <-> IA protocol, on this computer only."""

import queue
import socket
import threading

import pytest

from robot_control.link import romo_fake, tcp


@pytest.mark.parametrize("remote", ["192.168.1.20", "10.0.0.5", "0.0.0.0"])
def test_auto_mode_is_refused_unless_both_ends_are_local(remote):
    with pytest.raises(ValueError):
        tcp.check_auto(local="127.0.0.1", peer=remote)
    with pytest.raises(ValueError):
        tcp.check_auto(local=remote, peer="127.0.0.1")


def test_auto_mode_is_accepted_on_this_computer():
    tcp.check_auto(local="127.0.0.1", peer="localhost")


def test_the_server_listens_on_this_computer_only_by_default():
    with tcp.listen(port=0) as server:
        assert server.getsockname()[0] == "127.0.0.1"


def test_a_second_client_is_refused():
    with tcp.listen(port=0) as server:
        port = server.getsockname()[1]
        with socket.create_connection(("127.0.0.1", port), timeout=2):
            connection = tcp.accept_one(server)      # closes the listening socket
            with connection, pytest.raises(OSError):
                socket.create_connection(("127.0.0.1", port), timeout=2)


def test_the_fake_romo_and_our_side_play_two_puzzles_over_tcp():
    with tcp.listen(port=0) as server:
        port = server.getsockname()[1]
        result = {}
        ia = threading.Thread(target=lambda: result.update(state=tcp.run_session(tcp.accept_one(server), auto=True)), daemon=True)
        ia.start()
        with socket.create_connection(("127.0.0.1", port), timeout=2) as client:
            romo_fake.play(client, puzzles=2)        # raises on the first unexpected answer
        ia.join(timeout=5)
    assert not ia.is_alive() and result["state"].phase.name == "ARRET"


def test_the_fake_romo_stops_on_the_first_wrong_answer():
    ours, theirs = socket.socketpair()
    with ours, theirs:
        theirs.sendall(b"START_OK@")                 # IA_ONLINE was expected first
        with pytest.raises(romo_fake.UnexpectedAnswer):
            romo_fake.play(ours, puzzles=1)


def play_against(ia_commands):
    """Our manual side in a thread, the test holding Romo's end of the connection."""
    romo, ours = socket.socketpair()
    romo.settimeout(5)
    result = {}
    commands = queue.Queue()
    for line in ia_commands:
        commands.put(line)
    ia = threading.Thread(target=lambda: result.update(state=tcp.run_session(ours, commands=commands, log=lambda line: None)),
                          daemon=True)
    ia.start()
    return romo, commands, ia, result


def read_until(sock, expected):
    data = b""
    while not data.endswith(expected):
        chunk = sock.recv(4096)
        assert chunk, data
        data += chunk
    return data


def test_a_confirmation_typed_too_early_is_dropped():
    romo, commands, ia, result = play_against(["posee 50 50 0"])
    with romo:
        romo.sendall(b"ROMO_ONLINE@START@DEMANDE,ETOILE@")
        read_until(romo, b"START_OK@")
        commands.put("dispo")
        assert read_until(romo, b"@") == b"RESERVE_ZONE@"
        romo.sendall(b"ZONE_OK@")
        romo.settimeout(0.6)
        with pytest.raises(TimeoutError):
            romo.recv(4096)                          # the early "posee" does not announce the piece now
        romo.settimeout(5)
        commands.put("defaut")
        assert read_until(romo, b"@") == b"ABANDON_IA@"
    ia.join(timeout=5)
    assert result["state"].phase.name == "DEFAUT"


def test_a_lost_connection_is_a_fault():
    romo, _, ia, result = play_against([])
    with romo:
        romo.sendall(b"ROMO_ONLINE@START@")
        read_until(romo, b"START_OK@")
    ia.join(timeout=5)
    assert not ia.is_alive() and result["state"].phase.name == "DEFAUT"


def test_an_unreadable_message_is_a_fault():
    romo, _, ia, result = play_against([])
    with romo:
        romo.sendall(b"\xff@")
        assert read_until(romo, b"@") == b"ABANDON_IA@"
    ia.join(timeout=5)
    assert result["state"].phase.name == "DEFAUT"


@pytest.mark.parametrize("line", ["posee", "posee 50 50", "posee 50.5 50 0", "pose 50 50 0", ""])
def test_an_unclear_command_is_not_a_fact(line):
    assert tcp.parse_command(line) is None


def test_the_fake_romo_covers_a_missing_piece_not_detected_and_an_early_stop():
    romo, ours = socket.socketpair()
    keys = iter(["", "n", "", "s"])
    log, waits = [], []
    answers = ["IA_ONLINE", "START_OK", "FORME_ABSENTE", "RESERVE_ZONE", "FORME_PRESENTE,ETOILE,50,50,0", "ZONE_OK",
               "FORME_PRESENTE,ETOILE,55,48,0", "ZONE_OK", "ACK", "STOP_OK"]
    with romo, ours:
        ours.sendall("".join(f"{a}@" for a in answers).encode())
        romo_fake.play(romo, ask=lambda prompt: next(keys), log=log.append, wait=waits.append)
    sent = [line.split(" : ")[1] for line in log if line.startswith("envoyé")]
    assert waits == [2.0] and sent[-1] == "STOP@" and "PIECE_NON_DETECTEE,ETOILE@" in sent


@pytest.mark.parametrize('clear', [True, False])
def test_failed_pick_notifies_pierre_only_after_measured_return(clear):
    from robot_control.link.protocol import Phase
    romo, ours = socket.socketpair()
    romo.settimeout(5)
    commands, ready, requested = queue.Queue(), threading.Event(), threading.Event()
    def observed(state):
        if state.phase is Phase.DEPOSE: ready.set()
        if state.phase is Phase.DEMANDEE and state.shape == 'ROND': requested.set()
    worker = threading.Thread(target=lambda: tcp.run_session(
        ours, commands=commands, log=lambda line: None, on_state=observed,
        zone_clear=lambda: clear), daemon=True)
    worker.start()
    with romo:
        romo.sendall(b'ROMO_ONLINE@START@DEMANDE,TRIANGLE@')
        read_until(romo, b'START_OK@')
        commands.put('dispo')
        assert read_until(romo, b'@') == b'RESERVE_ZONE@'
        romo.sendall(b'ZONE_OK@')
        assert ready.wait(3)
        commands.put('prise_ratee')
        assert read_until(romo, b'@') == (b'FORME_ABSENTE@' if clear else b'ABANDON_IA@')
        if clear:
            romo.sendall(b'DEMANDE,ROND@')
            assert requested.wait(3)
            commands.put('absente')
            assert read_until(romo, b'@') == b'FORME_ABSENTE@'
            romo.sendall(b'STOP@')
            assert read_until(romo, b'@') == b'STOP_OK@'
    worker.join(timeout=5)
    assert not worker.is_alive()


def test_actual_pose_send_is_logged_with_units_and_origin():
    messages=[]
    with tcp.listen(port=0) as server:
        port=server.getsockname()[1]
        ia=threading.Thread(target=lambda: tcp.run_session(tcp.accept_one(server), auto=True, log=messages.append),daemon=True)
        ia.start()
        with socket.create_connection(('127.0.0.1',port),timeout=2) as client:
            romo_fake.play(client,puzzles=1,log=lambda line:None)
        ia.join(timeout=5)
    assert not ia.is_alive()
    assert any('Coordonnées transmises à Pierre' in line and 'X=50 mm' in line and 'Y=50 mm' in line and 'angle=0°' in line and 'point rouge' in line for line in messages)
