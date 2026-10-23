"""How the follower arm answers the orders and how it takes a piece, for the simulator (kinematics only, no physics).

Servo: fitted on the 64 recordings of CERCLE_V2. Each joint closes a fixed share of the gap to the order every frame
(30 Hz), after a delay of zero or one frame (one-step error 0.15 to 0.5 degree, against 0.9 to 1.9 if the arm copied the
order). Grasp: a heuristic, not a contact simulation: the gripper takes a piece when it closes on it, carries it, and
drops it when it opens.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

import numpy as np

# Per joint (pan, lift, elbow, wrist flex, wrist roll, gripper): share of the gap closed per frame, and delay in frames.
ALPHA = np.array([0.363, 0.238, 0.234, 0.248, 0.338, 0.183])
DELAY = (1, 0, 0, 0, 1, 0)
# Opening (percent) of the gripper blocked on each piece, measured on the recordings (the order is 0, the piece stops it).
HOLD_OPENING = {"circle": 14.4, "hexagon": 13.0, "triangle": 13.9, "star": 11.9}
GRASP_RADIUS_M = 0.025          # the tool point must be this close (horizontally) to the piece to take it
GRASP_MAX_HEIGHT_M = 0.035      # ... and this low
CLOSING_MARGIN = 2.0            # the order is this much below the opening: the gripper is being closed
EMPTY_MARGIN = 2.5              # an opening this much under the piece's width means the gripper is closing on nothing
RELEASE_MARGIN = 3.0            # the gripper opens this much beyond the piece width: it lets go
PIECE_HEIGHT_M = 0.0134


class Servo:
    """The six joints of the follower, answering the orders like the real servos."""

    def __init__(self, state, alpha=ALPHA, delay=DELAY):
        self.state = np.asarray(state, float).copy()
        self.alpha = np.asarray(alpha, float)
        self.delay = tuple(delay)
        self._history = [deque([float(self.state[j])] * (d + 1), maxlen=d + 1) for j, d in enumerate(self.delay)]

    def step(self, order, gripper_floor: float | None = None) -> np.ndarray:
        """Advance one frame towards `order`. `gripper_floor`: the gripper cannot close below this opening (a piece)."""
        order = np.asarray(order, float)
        for joint, history in enumerate(self._history):
            history.append(order[joint])
            self.state[joint] += self.alpha[joint] * (history[0] - self.state[joint])
        if gripper_floor is not None:
            self.state[5] = max(self.state[5], gripper_floor)
        return self.state


@dataclass(frozen=True)
class GraspState:
    holding: bool
    piece_xy: tuple[float, float]
    piece_z: float
    gripper_floor: float | None


class GraspTracker:
    """Takes, carries and drops one piece."""

    def __init__(self, shape: str):
        self.shape = shape
        self.hold_opening = HOLD_OPENING[shape]
        self.holding = False

    def update(self, tip, opening: float, order: float, piece_xy) -> GraspState:
        tip = np.asarray(tip, float)
        if not self.holding:
            near = np.hypot(tip[0] - piece_xy[0], tip[1] - piece_xy[1]) < GRASP_RADIUS_M and tip[2] < GRASP_MAX_HEIGHT_M
            # the jaws are being closed and reach the piece's width (free in the simulator, they must stop on it), not on nothing
            closing = order < opening - CLOSING_MARGIN and self.hold_opening - EMPTY_MARGIN < opening < self.hold_opening + 4.0
            self.holding = bool(near and closing)
        elif opening > self.hold_opening + RELEASE_MARGIN:
            self.holding = False
            return GraspState(False, (float(piece_xy[0]), float(piece_xy[1])), 0.0, None)
        if self.holding:
            z = max(0.0, float(tip[2]) - PIECE_HEIGHT_M / 2)
            return GraspState(True, (float(tip[0]), float(tip[1])), z, self.hold_opening)
        return GraspState(False, (float(piece_xy[0]), float(piece_xy[1])), 0.0, None)


def in_zone(xy, zone: dict) -> bool:
    """Is the point inside the rectangle {"x": [x0, x1], "y": [y0, y1]}?"""
    return zone["x"][0] <= xy[0] <= zone["x"][1] and zone["y"][0] <= xy[1] <= zone["y"][1]
