"""The rules of the Romo panel in the cell's page, without network, camera or arm.

A measure shown on the page is an `Offer`: it is sent only if the human confirms that one, once, while nothing has
changed, and if the piece measured again at that moment has not moved. While Romo is on, no page button moves the arm.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
import numpy.typing as npt

from robot_control.link.protocol import Phase
from robot_control.target.trial import REST

OFFER_LIFE_S = 30.0
SAME_PLACE_MM = 2.0
SAME_ANGLE_DEG = 5
ANGLE_PERIOD = {"TRIANGLE": 360, "ETOILE": 72, "HEXAGONE": 60, "ROND": 360}
COMMAND_KINDS = frozenset({"on", "off", "available", "absent", "measure", "confirm", "fault", "zero", "ping"})
MOVING_REQUESTS = frozenset({"run", "shape", "trash", "off"})
REST_TOLERANCE_DEG = 15.0

Pose = tuple[int, int, int]


@dataclass(frozen=True)
class Offer:
    offer_id: str
    session: str                 # the connection with Romo during which it was measured
    demand: int
    phase: Phase
    correction: int
    shape: str
    pose: Pose
    taken_at: float


@dataclass(frozen=True)
class PanelCommand:
    session: str
    seq: int
    kind: str
    offer_id: str | None = None


def zone_owner(phase: Phase) -> str:
    """Who has Romo's square, as far as the dialogue says."""
    if phase is Phase.DEPOSE:
        return "NOUS"
    if phase in (Phase.ROMO_EN_ZONE, Phase.CORRECTION):
        return "ROMO"
    if phase is Phase.DEFAUT:
        return "INCONNUE"
    return "LIBRE"


def _same(shape: str, shown: Pose, again: Pose) -> bool:
    period = ANGLE_PERIOD[shape]
    turn = (again[2] - shown[2] + period / 2) % period - period / 2
    moved = float(np.hypot(again[0] - shown[0], again[1] - shown[1]))
    return moved <= SAME_PLACE_MM and abs(turn) <= SAME_ANGLE_DEG


def confirmable(offer: Offer | None, offer_id: str | None, session: str, demand: int, phase: Phase, correction: int,
                now: float, used: frozenset[str], remeasured: Pose | None) -> bool:
    return bool(offer is not None and offer.offer_id == offer_id and offer_id not in used and offer.session == session
                and offer.demand == demand and offer.phase is phase and offer.correction == correction
                and now - offer.taken_at <= OFFER_LIFE_S and remeasured is not None
                and _same(offer.shape, offer.pose, remeasured))


def accept_command(body: Any, session: str, last_seq: int) -> PanelCommand | None:
    """A command of the page, or None: another session of the cell, an old or repeated number, an unknown kind."""
    if not isinstance(body, dict):
        return None
    seq, kind, offer_id = body.get("seq"), body.get("kind"), body.get("offer_id")
    if body.get("session") != session or type(seq) is not int or seq <= last_seq or kind not in COMMAND_KINDS:
        return None
    return PanelCommand(session, seq, kind, offer_id if isinstance(offer_id, str) else None)


def motion_allowed(request: str, romo_on: bool) -> bool:
    return not (romo_on and request in MOVING_REQUESTS)


def to_measure_picture(rgb: npt.NDArray[np.uint8]) -> npt.NDArray[np.uint8]:
    """The cell's pictures are RGB; the measure reads BGR (OpenCV's order)."""
    return np.ascontiguousarray(rgb[:, :, ::-1])


def arm_is_at_rest(state: Sequence[float] | npt.NDArray[Any] | None, busy: bool) -> bool:
    """Folded (pan, lift, elbow, wrist flex near the rest posture) with no trial, release or request in progress."""
    if busy or state is None:
        return False
    joints = np.asarray(state, float)[:4]
    return bool(joints.shape == (4,) and np.isfinite(joints).all() and np.abs(joints - REST[:4]).max() <= REST_TOLERANCE_DEG)
