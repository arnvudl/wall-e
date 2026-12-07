"""Our side of the dialogue with Romo, as a pure state machine: no network, no clock, no hardware.

Messages on the wire are ASCII text ended by "@". Two kinds of input move the state: a message from Romo (`on_message`)
and a fact confirmed on our side (`on_local`), such as "the piece is placed and our arm is out of the zone". Nothing is
sent that claims such a fact before it is confirmed. A fault is final: it is announced once (ABANDON_IA), then silence.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum

SHAPES = {"ETOILE": "star", "ROND": "circle", "HEXAGONE": "hexagon", "TRIANGLE": "triangle"}
MAX_CORRECTIONS = 3
MAX_MESSAGE_BYTES = 256
ABANDON = "ABANDON_IA"


class Phase(Enum):
    CONNEXION = "en attente de ROMO_ONLINE"
    ATTENTE_START = "en attente de START"
    LIBRE = "en attente d'une DEMANDE ou de STOP"
    ATTENTE_DEMANDE = "pièce non fournie : attente d’une autre demande de Pierre"
    DEMANDEE = "à nous : pièce disponible (dispo) ou absente (absente)"
    ATTENTE_ZONE = "en attente de ZONE_OK"
    DEPOSE = "à nous : poser la pièce, sortir de la zone, puis confirmer (posee X Y A)"
    ATTENTE_RESERVATION = "en attente de RESERVE_ZONE"
    ROMO_EN_ZONE = "Romo a la zone : en attente de ZONE_LIBRE"
    CORRECTION = "à nous : coordonnées corrigées (corrigee X Y A), sans déplacer notre bras"
    ARRET = "terminé"
    DEFAUT = "DÉFAUT : vérifier que la zone est libre, puis relancer les deux côtés"


TERMINAL = frozenset({Phase.ARRET, Phase.DEFAUT})


@dataclass(frozen=True)
class State:
    phase: Phase = Phase.CONNEXION
    shape: str | None = None
    retries: int = 0


@dataclass(frozen=True)
class Local:
    """A fact confirmed on our side: AVAILABLE, ABSENT, PLACED, CORRECTED or FAULT. `pose` is (x mm, y mm, angle deg)."""

    kind: str
    pose: tuple[object, ...] | None = None


@dataclass(frozen=True)
class Step:
    state: State
    send: tuple[str, ...] = ()
    note: str = ""


def _ignored(state: State, why: str) -> Step:
    return Step(state, note=f"ignoré : {why}")


def _fault(state: State, why: str) -> Step:
    return Step(replace(state, phase=Phase.DEFAUT), (ABANDON,), why)


def _to(state: State, phase: Phase, *send: str) -> Step:
    return Step(replace(state, phase=phase), send)


def on_message(state: State, text: str) -> Step:
    """What a message from Romo (without its "@") does."""
    phase = state.phase
    if phase in TERMINAL:
        return _ignored(state, "session terminée")
    name, _, argument = text.partition(",")
    if text == "ROMO_ONLINE":
        if phase in (Phase.CONNEXION, Phase.ATTENTE_START):
            return _to(state, Phase.ATTENTE_START, "IA_ONLINE")
        return _fault(state, "ROMO_ONLINE en cours de session : Romo a redémarré")
    if text == "START":
        if phase is Phase.ATTENTE_START:
            return _to(state, Phase.LIBRE, "START_OK")
        if phase is not Phase.CONNEXION:
            return _fault(state, "START en cours de session : Romo a redémarré")
    elif text == "STOP":
        if phase in (Phase.LIBRE, Phase.ATTENTE_DEMANDE):
            return _to(state, Phase.ARRET, "STOP_OK")
        return _fault(state, "STOP alors qu'aucun échange n'est terminé")
    elif name == "DEMANDE":
        if phase in (Phase.LIBRE, Phase.ATTENTE_DEMANDE) and argument in SHAPES:
            return Step(State(Phase.DEMANDEE, argument))
    elif text == "ZONE_OK":
        if phase is Phase.ATTENTE_ZONE:
            return _to(state, Phase.DEPOSE)
    elif text == "RESERVE_ZONE":
        if phase is Phase.ATTENTE_RESERVATION:
            return _to(state, Phase.ROMO_EN_ZONE, "ZONE_OK")
        if phase is Phase.ATTENTE_ZONE:
            return _fault(state, "les deux robots demandent la zone en même temps")
    elif text == "ZONE_LIBRE":
        if phase is Phase.ROMO_EN_ZONE:
            return Step(State(Phase.LIBRE), ("ACK",))
    elif name == "PIECE_NON_DETECTEE" and phase is Phase.ROMO_EN_ZONE and argument == state.shape:
        if state.retries >= MAX_CORRECTIONS:
            return _fault(state, f"pièce toujours non détectée après {MAX_CORRECTIONS} corrections")
        return Step(replace(state, phase=Phase.CORRECTION, retries=state.retries + 1))
    return _ignored(state, f"message inconnu ou hors séquence ({text!r}, {phase.name})")


def valid_pose(pose: tuple[object, ...] | None) -> bool:
    """Exactly three integers: x and y in mm inside the 100 mm square, the angle in degrees from -180 to 179."""
    if pose is None or len(pose) != 3:
        return False
    limits = ((0, 100), (0, 100), (-180, 179))
    return all(type(value) is int and low <= value <= high for value, (low, high) in zip(pose, limits))


def on_local(state: State, event: Local) -> Step:
    """What a fact confirmed on our side does. In the wrong phase it is dropped, never kept for later."""
    phase = state.phase
    if phase in TERMINAL:
        return _ignored(state, "session terminée")
    if event.kind == "FAULT":
        return _fault(state, "défaut signalé de notre côté")
    if phase is Phase.DEMANDEE:
        if event.kind == "AVAILABLE":
            return _to(state, Phase.ATTENTE_ZONE, "RESERVE_ZONE")
        if event.kind == "ABSENT":
            return Step(State(Phase.LIBRE), ("FORME_ABSENTE",))
    if phase is Phase.DEPOSE and event.kind == "PICK_FAILED":
        return Step(State(Phase.ATTENTE_DEMANDE), ("FORME_ABSENTE",))
    announces = (phase is Phase.DEPOSE and event.kind == "PLACED") or (
        phase is Phase.CORRECTION and event.kind == "CORRECTED")
    if announces:
        if event.pose is None or not valid_pose(event.pose):
            return _ignored(state, "pose invalide : trois entiers, x et y de 0 à 100 mm, angle de -180 à 179")
        x, y, angle = event.pose
        return _to(state, Phase.ATTENTE_RESERVATION, f"FORME_PRESENTE,{state.shape},{x},{y},{angle}")
    return _ignored(state, f"{event.kind} n'est pas attendu maintenant ({phase.name})")


def feed(buffer: bytes, data: bytes) -> tuple[tuple[str, ...], bytes]:
    """(complete messages, remaining bytes) after receiving `data`. TCP is a stream: a message may arrive in pieces or
    several together. ValueError on a non-ASCII byte or a message longer than MAX_MESSAGE_BYTES."""
    *complete, rest = (buffer + data).split(b"@")
    if any(len(part) > MAX_MESSAGE_BYTES for part in (*complete, rest)):
        raise ValueError(f"Message de plus de {MAX_MESSAGE_BYTES} octets.")
    if not rest.isascii():
        raise ValueError("Octet non ASCII reçu.")
    return tuple(part.decode("ascii").strip() for part in complete), rest
