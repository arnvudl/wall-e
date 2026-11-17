"""A v2 trial on the arm (report, algorithm 1, without the proposals and the checks): the model reaches and closes, then
a recorded drop path takes the piece away.

- Before the model starts, the scene is read once from the first pictures: the target piece (the colour named by the
  instruction) in the top view, its target posture through the translator ĝ (eq. 8), the other pieces to erase (eq.
  20) in the three views, against pictures of the empty cell taken at the start of the session.
- At every step: the pictures are erased the same way as in training, the state is augmented with the target posture
  when the model was trained with it (eq. 9), the model gives an order.
- The grasp is watched on the gripper (eq. 23, the rule that labelled the training data). Once the piece is held, the
  model is no longer asked: the drop path, joined smoothly to the arm's posture (drops.blend_from), is played to the end,
  then the last order is held.

`V2Trial` only decides; scripts/rollout_v2.py hooks it into LeRobot's synchronous inference, which drives the arm.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from robot_control.target.drops import DropPath, blend_from, raise_path
from robot_control.twin.grasps import GRIPPER_COLUMN, HOLD_BLOCKED, HOLD_OPENING_RANGE, HOLD_ORDER_MAX, HOLD_STILL_DEG

HOLD_TICKS = 6     # consecutive steps with the piece held before the drop starts (0.2 s)
REST = np.array([0.0, -106.0, 96.0, 65.0, 25.0, 0.5])   # the folded arm (LeRobot units; the demos end like this)
RETURN_TICKS = 90  # 3 s to go back to rest after a failure


class GraspWatch:
    """Eq. (23) online: the gripper ordered closed but blocked open by the piece, and still, for HOLD_TICKS steps."""

    def __init__(self, ticks: int = HOLD_TICKS):
        self.ticks, self.count, self.openings = ticks, 0, []

    def update(self, state, order) -> bool:
        opening, ordered = float(np.asarray(state)[GRIPPER_COLUMN]), float(np.asarray(order)[GRIPPER_COLUMN])
        self.openings = (self.openings + [opening])[-4:]
        still = len(self.openings) == 4 and abs(self.openings[-1] - self.openings[0]) < HOLD_STILL_DEG
        held = (HOLD_OPENING_RANGE[0] < opening < HOLD_OPENING_RANGE[1] and ordered < HOLD_ORDER_MAX
                and opening - ordered > HOLD_BLOCKED and still)
        self.count = self.count + 1 if held else 0
        return self.count >= self.ticks


def resample_path(path, speed: float) -> np.ndarray:
    """The same path played `speed` times as fast (2 = twice as fast, 0.5 = half): linear in time, same first and last order."""
    path = np.asarray(path, float)
    if abs(speed - 1.0) < 1e-6 or len(path) < 2:
        return path
    count = max(2, int(round((len(path) - 1) / speed)) + 1)
    times = np.linspace(0.0, len(path) - 1, count)
    return np.stack([np.interp(times, np.arange(len(path)), path[:, j]) for j in range(path.shape[1])], axis=1)


_KINEMATICS = []


def _kinematics():
    if not _KINEMATICS:
        from robot_control.rerun_view.kinematics import ArmKinematics

        _KINEMATICS.append(ArmKinematics.from_file())
    return _KINEMATICS[0]


@dataclass
class V2Trial:
    drop: DropPath
    target: np.ndarray | None = None     # (4,) target posture, None for a model trained without it
    phase: str = "modele"                # "modele" -> "depose" -> "fini" ; "retour" after a failure
    max_model_ticks: int | None = None   # give up on the grasp after this many steps (30 per second)
    outcome: str = ""                    # "depose" (piece taken and dropped) or "echec" (no grasp in time)
    speed: float = 1.0                   # drop and return paths are played at this speed (live setting)
    lift_m: float = 0.0                  # the drop path is carried this much higher between grasp and release (live setting)

    def __post_init__(self):
        self.watch = GraspWatch()
        self.opened = False
        self.empty_ticks = 0
        self.path: np.ndarray | None = None
        self.step = 0
        self.grasp_tick: int | None = None

    def model_state(self, state) -> np.ndarray:
        state = np.asarray(state, np.float32).ravel()[:6]
        return state if self.target is None else np.concatenate([state, np.asarray(self.target, np.float32)])

    def after_model(self, tick: int, state, order) -> np.ndarray:
        """The order to send after the model gave `order`; switches to the drop once the piece is held."""
        order = np.asarray(order, float)
        if self.watch.update(state, order):
            self.phase, self.grasp_tick, self.outcome = "depose", tick, "depose"
            orders = blend_from(state, self.drop.orders)
            if self.lift_m > 0:
                orders = raise_path(orders, self.drop.release, self.lift_m, _kinematics())
            self.path = resample_path(orders, self.speed)
            self.step = 0
            return self.next_order()
        opening = float(np.asarray(state)[GRIPPER_COLUMN])
        self.opened = self.opened or opening > HOLD_OPENING_RANGE[1]
        # Require an open/close cycle, then 0.4 s fully closed on nothing.
        empty = self.opened and opening < 3.0 and order[GRIPPER_COLUMN] < 3.0
        self.empty_ticks = self.empty_ticks + 1 if empty else 0
        if self.empty_ticks >= 12:
            return self.abort(state)
        if self.max_model_ticks is not None and tick >= self.max_model_ticks:
            return self.abort(state)
        return order

    def abort(self, state, outcome: str = "echec") -> np.ndarray:
        """Go back to rest (a straight move of the joints, 3 s): no grasp in time ("echec") or stopped by the user ("arret")."""
        state = np.asarray(state, float)[:6]
        weights = np.linspace(0.0, 1.0, RETURN_TICKS)[:, None]
        self.path = resample_path((1 - weights) * state + weights * REST, self.speed)
        self.phase, self.outcome, self.step = "retour", outcome, 0
        return self.next_order()

    def next_order(self) -> np.ndarray:
        """During the drop (or the return to rest): the next order of the path; at its end the last one, held."""
        order = self.path[min(self.step, len(self.path) - 1)]
        self.step += 1
        if self.step >= len(self.path):
            self.phase = "fini"
        return order


def choose_drop(task: str, paths: dict[str, DropPath], cell: str) -> DropPath:
    """The trash for a defective piece, else the exchange-zone cell asked for."""
    key = "poubelle" if "trash" in task.lower() or "defective" in task.lower() else cell
    if key not in paths:
        raise KeyError(f"Trajet de dépose « {key} » absent (so101 depose). Disponibles : {', '.join(sorted(paths))}")
    return paths[key]
