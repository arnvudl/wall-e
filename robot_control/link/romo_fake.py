"""A fake Romo that plays Pierre's script. It does not use our protocol module on purpose: otherwise our side would be
checked against itself. It stops on the first answer it does not expect. For simulation only."""

from __future__ import annotations

import re
import socket
import time
from collections.abc import Callable

PIECES = ("ETOILE", "ROND", "HEXAGONE", "TRIANGLE")
ASK_AGAIN_S = 2.0


class UnexpectedAnswer(Exception):
    pass


def _no_operator(prompt: str) -> str:
    return ""


def play(connection: socket.socket, puzzles: int = 1, ask: Callable[[str], str] = _no_operator,
         log: Callable[[str], None] = print, wait: Callable[[float], None] = time.sleep) -> None:
    """`ask(prompt)` is called before each piece ("s" = STOP now) and before Romo leaves the zone ("n" = piece not
    detected). Without an operator the whole script runs."""
    received = bytearray()

    def send(message: str) -> None:
        connection.sendall(f"{message}@".encode("ascii"))
        log(f"envoyé : {message}@")

    def read() -> str:
        while b"@" not in received:
            data = connection.recv(4096)
            if not data:
                raise UnexpectedAnswer("l'IA a fermé la connexion")
            received.extend(data)
        raw, _, rest = bytes(received).partition(b"@")
        received[:] = rest
        message = raw.decode("ascii", errors="replace").strip()
        log(f"reçu : {message}@")
        return message

    def expect(pattern: str) -> str:
        answer = read()
        if re.fullmatch(pattern, answer) is None:
            raise UnexpectedAnswer(f"reçu {answer!r}, attendu {pattern!r}")
        return answer

    def exchange(message: str, pattern: str) -> str:
        send(message)
        return expect(pattern)

    exchange("ROMO_ONLINE", "IA_ONLINE")
    exchange("START", "START_OK")
    for piece in [piece for _ in range(puzzles) for piece in PIECES]:
        if ask(f"Entrée = demander {piece}, s = STOP : ").strip().lower() == "s":
            break
        while exchange(f"DEMANDE,{piece}", "RESERVE_ZONE|FORME_ABSENTE") == "FORME_ABSENTE":
            wait(ASK_AGAIN_S)
        announced = rf"FORME_PRESENTE,{piece},\d+,\d+,-?\d+"
        exchange("ZONE_OK", announced)
        exchange("RESERVE_ZONE", "ZONE_OK")
        while ask("Entrée = pièce prise, n = non détectée : ").strip().lower() == "n":
            exchange(f"PIECE_NON_DETECTEE,{piece}", announced)
            exchange("RESERVE_ZONE", "ZONE_OK")
        exchange("ZONE_LIBRE", "ACK")
    exchange("STOP", "STOP_OK")
