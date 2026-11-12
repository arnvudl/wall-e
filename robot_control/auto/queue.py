"""The queue of the automatic mode: which pieces wait, in which order, and when to give up on one.

Pure logic (no camera, no arm): the pieces come from conformity.analyse, the zones from calibration/twin/scene.json.
- A piece lying in the exchange zone, or in the trash box, is done: it leaves the queue.
- The others wait, nearest to the arm first (a short move, and the arm does not pass over the pieces behind).
- A piece the arm failed to take twice is set aside ("abandonnée") so that one stubborn piece does not block the rest.
"""

from __future__ import annotations

import numpy as np

MAX_ATTEMPTS = 2
SAME_PIECE_M = 0.03      # a piece seen again within 3 cm of where a failure happened is the same piece
ZONE_MARGIN_M = 0.01


def in_zone(xy, zone: dict, margin: float = 0.0) -> bool:
    x, y = float(xy[0]), float(xy[1])
    return zone["x"][0] - margin <= x <= zone["x"][1] + margin and zone["y"][0] - margin <= y <= zone["y"][1] + margin


def is_done(xy, scene: dict) -> bool:
    """Already in the exchange zone or in the trash box."""
    return in_zone(xy, scene["zones"]["exchange"], ZONE_MARGIN_M) or in_zone(xy, scene["box"], ZONE_MARGIN_M)


def waiting_pieces(pieces: list, scene: dict, base_xy) -> list:
    """The pieces still to move, nearest to the arm's foot first."""
    base = np.asarray(base_xy, float)[:2]
    todo = [piece for piece in pieces if not is_done(piece.centre_m, scene)]
    return sorted(todo, key=lambda piece: float(np.linalg.norm(np.asarray(piece.centre_m) - base)))


class Attempts:
    """Failures per place on the mat."""

    def __init__(self, maximum: int = MAX_ATTEMPTS):
        self.maximum = maximum
        self.failures: list[tuple[np.ndarray, int]] = []

    def count(self, xy) -> int:
        point = np.asarray(xy, float)[:2]
        return sum(n for place, n in self.failures if np.linalg.norm(place - point) <= SAME_PIECE_M)

    def failed(self, xy) -> None:
        point = np.asarray(xy, float)[:2]
        for index, (place, n) in enumerate(self.failures):
            if np.linalg.norm(place - point) <= SAME_PIECE_M:
                self.failures[index] = (place, n + 1)
                return
        self.failures.append((point, 1))

    def abandoned(self, xy) -> bool:
        return self.count(xy) >= self.maximum


def next_piece(queue: list, attempts: Attempts):
    """The first piece of the queue that is not abandoned, or None."""
    return next((piece for piece in queue if not attempts.abandoned(piece.centre_m)), None)
