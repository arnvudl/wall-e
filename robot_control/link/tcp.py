"""The network side of the dialogue with Romo: one TCP correspondent, our state machine, and the facts typed by the
operator (or invented by the automatic mode, which only exists on this computer).

There is no authentication: use a trusted network only. A lost connection is a fault, never a silent retry.
"""

from __future__ import annotations

import ipaddress
import queue
import select
import socket
from collections.abc import Callable

from robot_control.link.protocol import TERMINAL, Local, Phase, State, Step, feed, on_local, on_message

LOCAL_HOST = "127.0.0.1"
DEFAULT_PORT = 5005
POLL_S = 0.1
SEND_TIMEOUT_S = 5.0
AUTO_FACTS = {Phase.DEMANDEE: Local("AVAILABLE"), Phase.DEPOSE: Local("PLACED", (50, 50, 0)),
              Phase.CORRECTION: Local("CORRECTED", (55, 48, 0))}
SIMPLE_COMMANDS = {"dispo": "AVAILABLE", "absente": "ABSENT", "prise_ratee": "PICK_FAILED", "defaut": "FAULT"}
POSE_COMMANDS = {"posee": "PLACED", "corrigee": "CORRECTED"}


def is_this_computer(host: str) -> bool:
    try:
        addresses = {info[4][0] for info in socket.getaddrinfo(host, None)}
    except OSError:
        return False
    return bool(addresses) and all(ipaddress.ip_address(str(a).split("%")[0]).is_loopback for a in addresses)


def check_auto(local: str, peer: str) -> None:
    """The automatic mode announces pieces that nobody placed: only both ends on this computer."""
    if not (is_this_computer(local) and is_this_computer(peer)):
        raise ValueError("Le mode automatique est réservé à la simulation sur ce PC (127.0.0.1 des deux côtés).")


def listen(host: str = LOCAL_HOST, port: int = DEFAULT_PORT) -> socket.socket:
    return socket.create_server((host, port), backlog=1)


def accept_one(server: socket.socket) -> socket.socket:
    """The first correspondent, then nobody else: the listening socket is closed."""
    while not select.select([server], [], [], POLL_S)[0]:     # short waits, so that Ctrl+C works on Windows
        pass
    connection, _ = server.accept()
    server.close()
    return connection


def parse_command(line: str) -> Local | None:
    """"dispo", "absente", "defaut", "posee X Y A" or "corrigee X Y A"; None for anything else."""
    words = line.split()
    if len(words) == 1 and words[0] in SIMPLE_COMMANDS:
        return Local(SIMPLE_COMMANDS[words[0]])
    if len(words) == 4 and words[0] in POSE_COMMANDS:
        try:
            return Local(POSE_COMMANDS[words[0]], tuple(int(word) for word in words[1:]))
        except ValueError:
            return None
    return None


def run_session(connection: socket.socket, commands: queue.Queue[str] | None = None, auto: bool = False,
                log: Callable[[str], None] = print, on_state: Callable[[State], None] | None = None,
                zone_clear: Callable[[], bool] | None = None) -> State:
    """Talks until STOP or a fault, then closes the connection and returns the final state.
    `commands`: the operator's lines (manual mode). `auto`: our facts are invented, on this computer only.
    `zone_clear()`: checked just before answering ZONE_OK to Romo; False is a fault, so Romo never enters while our
    arm may be in the zone."""
    state = State()
    buffer = b""
    shown: Phase | None = None

    def apply(step: Step) -> None:
        nonlocal state
        state = step.state
        if step.note:
            log(step.note)
        for message in step.send:
            try:
                connection.sendall(f"{message}@".encode("ascii"))
                log(f"envoyé : {message}@")
                if message.startswith('FORME_PRESENTE,'):
                    _, shape, x, y, angle = message.split(',')
                    log(f"Coordonnées transmises à Pierre : {shape}, X={x} mm, Y={y} mm, angle={angle}° ; "
                        "origine=point rouge (coin intérieur bas gauche), +X droite, +Y haut. "
                        "Écriture TCP réussie ; réception par Pierre non confirmée par ce journal.")
            except OSError as error:
                log(f"envoi impossible de {message}@ ({error})")
                if state.phase is not Phase.DEFAUT:      # the other side did not get it: the dialogue is broken
                    apply(on_local(State() if state.phase is Phase.ARRET else state, Local("FAULT")))
                break
        if on_state is not None:
            on_state(state)

    with connection:
        if auto:
            check_auto(connection.getsockname()[0], connection.getpeername()[0])
        connection.settimeout(SEND_TIMEOUT_S)
        if on_state is not None:
            on_state(state)
        try:
            while state.phase not in TERMINAL:
                if state.phase is not shown:
                    shown = state.phase
                    log(f"... {shown.value}")
                if auto and state.phase in AUTO_FACTS:
                    apply(on_local(state, AUTO_FACTS[state.phase]))
                    continue
                # What the operator typed is judged first, against what was known when it was typed: never kept for later.
                while commands is not None and not commands.empty() and state.phase not in TERMINAL:
                    line = commands.get_nowait().strip()
                    fact = parse_command(line)
                    if fact is None:
                        log(f"commande inconnue : {line!r} (dispo, absente, posee X Y A, corrigee X Y A, defaut)")
                    else:
                        if fact.kind == "PICK_FAILED" and (zone_clear is None or not zone_clear()):
                            apply(on_local(state, Local("FAULT")))
                            continue
                        apply(on_local(state, fact))
                if state.phase in TERMINAL or not select.select([connection], [], [], POLL_S)[0]:
                    continue
                try:
                    data = connection.recv(4096)
                    if not data:
                        raise ConnectionError("connexion fermée par Romo")
                    messages, buffer = feed(buffer, data)
                except (OSError, ValueError) as error:
                    log(f"liaison rompue : {error}")
                    apply(on_local(state, Local("FAULT")))
                    break
                for message in messages:
                    if state.phase in TERMINAL:
                        break
                    log(f"reçu : {message}@")
                    if (message == "RESERVE_ZONE" and state.phase is Phase.ATTENTE_RESERVATION and zone_clear is not None
                            and not zone_clear()):
                        log("bras pas au repos ou tâche possible : zone refusée à Romo")
                        apply(on_local(state, Local("FAULT")))
                        break
                    apply(on_message(state, message))
        except KeyboardInterrupt:
            log("interrompu au clavier")
            apply(on_local(state, Local("FAULT")))
    log(f"... {state.phase.value}")
    return state


def run_ia_auto(connection: socket.socket, log: Callable[[str], None] = print) -> State:
    return run_session(connection, auto=True, log=log)
