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
- A missed grasp (ADR-002): one closing of the gripper per try. If the model closes then opens again without holding, or
  closes on nothing, the try is over; the arm does not search on the spot. It opens, rises straight up (`lifted_posture`),
  then folds back to rest from above (`retreat_path`), so it does not sweep the mat. The gripper thresholds follow the
  closed gripper's own reading (`gripper_zero`), measured at rest by the session.

- v4 (finish.py, firm grip by default): once the model starts to close near the piece, it is no longer asked; the end of the
  grasp is computed (phase "fin"): a firm grip where the model brought the arm, or first the posture of translator v3.

`V2Trial` only decides; scripts/rollout_v2.py hooks it into LeRobot's synchronous inference, which drives the arm.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from robot_control.target.drops import DropPath, blend_from, raise_path
from robot_control.link.fingers import Fingers
from robot_control.target.finish import (CLOSE_TICKS, DEFAULT_FINISH_MODE, FINISH_NEAR_DEG, FINISH_TRIGGER_ORDER, LEGACY_CLOSE_S,
                                         GraspFinish, close_plan)
from robot_control.twin.grasps import GRIPPER_COLUMN, HOLD_BLOCKED, HOLD_OPENING_RANGE, HOLD_ORDER_MAX, HOLD_STILL_DEG

HOLD_TICKS = 6     # consecutive steps with the piece held before the drop starts (0.2 s)
REST = np.array([0.0, -106.0, 96.0, 65.0, 25.0, 0.5])   # the folded arm (LeRobot units; the demos end like this)
RETURN_TICKS = 90  # 3 s to go back to rest after a failure
CLOSED_AT_REST = 0.5        # what the closed gripper reads on the lab's arm; the thresholds were set for it
GRIPPER_ZERO_MAX = 8.0      # a closed gripper read above this at rest: calibration or mechanics to check, no try starts
GRIP_TICKS = 6              # the model orders "closed" this long (0.2 s) before it counts as a closing of the gripper
REOPEN_ORDER = 20.0         # ... and an order above this afterwards, with nothing held, is a reopening: the try is over
RETREAT_LIFT_M = 0.06       # after a miss the gripper rises this much straight up before folding back to rest
RETREAT_OPEN_TICKS = 8      # 0.27 s to open the gripper where it is (a miss only)
RETREAT_LIFT_TICKS = 30     # 1 s to rise
OPEN_GRIPPER = 30.0         # the drop paths open the gripper to 23-36


def gripper_shift(zero: float) -> float:
    """How much higher than on the lab's arm the closed gripper reads (never negative)."""
    return max(0.0, float(zero) - CLOSED_AT_REST)


class GraspWatch:
    """Eq. (23) online: the gripper ordered closed but blocked open by the piece, and still, for HOLD_TICKS steps.
    `zero`: what this arm's closed gripper reads at rest; the opening range moves up with it (a gripper that reads 6 % when
    closed on nothing must not look like a piece held)."""

    def __init__(self, ticks: int = HOLD_TICKS, zero: float = CLOSED_AT_REST, fingers: Fingers | None = None,
                 shape: str | None = None):
        self.ticks, self.count, self.openings = ticks, 0, []
        self.low = HOLD_OPENING_RANGE[0] + gripper_shift(zero)
        self.high = HOLD_OPENING_RANGE[1]
        measured = None if fingers is None or shape is None else fingers.held.get(shape)
        if measured is not None:                  # measured on these fingers, on this PC: replaces the range of the old fingers
            self.low, self.high = measured

    def update(self, state, order) -> bool:
        opening, ordered = float(np.asarray(state)[GRIPPER_COLUMN]), float(np.asarray(order)[GRIPPER_COLUMN])
        self.openings = (self.openings + [opening])[-4:]
        still = len(self.openings) == 4 and abs(self.openings[-1] - self.openings[0]) < HOLD_STILL_DEG
        held = (self.low < opening < self.high and ordered < HOLD_ORDER_MAX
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


def lifted_posture(state, height_m: float, kinematics, max_error_mm: float = 3.0) -> tuple[np.ndarray, float]:
    """(posture, height reached in metres): the posture `state` with the gripper tip `height_m` higher and not moved sideways.
    shoulder_lift, elbow_flex and wrist_flex move (a least-squares solve on the forward kinematics, small joint changes
    preferred); pan, roll and gripper stay. When the full height cannot be reached within `max_error_mm`, a smaller one is
    tried (3/4, 1/2, 1/4); none: the posture unchanged and 0."""
    from scipy.optimize import least_squares

    state = np.asarray(state, float).ravel()[:6].copy()
    if height_m <= 0:
        return state, 0.0
    tip = np.asarray(kinematics.tool_point(state), float)

    def posture(delta):
        moved = state.copy()
        moved[1:4] += delta
        return moved

    for fraction in (1.0, 0.75, 0.5, 0.25):
        wanted = tip + np.array([0.0, 0.0, height_m * fraction])

        def residual(delta):
            error = (np.asarray(kinematics.tool_point(posture(delta)), float) - wanted) * 1000.0
            return np.concatenate([error, 0.05 * delta])           # 20 degrees of change weigh as 1 mm

        solution = least_squares(residual, np.zeros(3), bounds=(-45.0, 45.0), max_nfev=200)
        moved = posture(solution.x)
        if np.linalg.norm((np.asarray(kinematics.tool_point(moved)) - wanted) * 1000.0) <= max_error_mm:
            return moved, height_m * fraction
    return state, 0.0


def _smooth(count: int) -> np.ndarray:
    weights = np.linspace(0.0, 1.0, max(2, count))
    return (weights * weights * (3 - 2 * weights))[:, None]


def retreat_path(state, outcome: str, lift_m: float = RETREAT_LIFT_M, kinematics=None) -> np.ndarray:
    """The way back to rest after a miss ("echec") or a stop ("arret"), 30 orders a second (ADR-002, D2):
    1. a miss only: the gripper opens where it is (nothing is held; a piece caught by an edge is let go here);
    2. the gripper tip rises `lift_m` straight up;
    3. the joints go to rest from up there; after a miss the gripper stays open until the last fifth, then closes.
    After a stop the gripper keeps closing towards rest as before (a held piece is kept). Without kinematics, or with
    `lift_m` 0, there is no rise: the straight move of the joints of before."""
    state = np.asarray(state, float).ravel()[:6].copy()
    parts = []
    start = state.copy()
    if outcome == "echec":
        opened = start.copy()
        opened[GRIPPER_COLUMN] = max(float(start[GRIPPER_COLUMN]), OPEN_GRIPPER)
        weights = _smooth(RETREAT_OPEN_TICKS)
        parts.append((1 - weights) * start + weights * opened)
        start = opened
    if kinematics is not None and lift_m > 0:
        up, reached = lifted_posture(start, lift_m, kinematics)
        if reached > 0:
            weights = _smooth(RETREAT_LIFT_TICKS)
            parts.append((1 - weights) * start + weights * up)
            start = up
    weights = np.linspace(0.0, 1.0, RETURN_TICKS)[:, None]
    home = (1 - weights) * start + weights * REST
    if outcome == "echec":
        home[:, GRIPPER_COLUMN] = np.where(weights[:, 0] < 0.8, start[GRIPPER_COLUMN], REST[GRIPPER_COLUMN])
    parts.append(home)
    return np.concatenate(parts)


@dataclass
class V2Trial:
    drop: DropPath
    target: np.ndarray | None = None     # (4,) target posture, None for a model trained without it
    phase: str = "modele"                # "modele" -> "depose" -> "fini" ; "retour" after a failure
    max_model_ticks: int | None = None   # give up on the grasp after this many steps (30 per second)
    outcome: str = ""                    # "depose" (piece taken and dropped) or "echec" (no grasp in time)
    speed: float = 1.0                   # drop and return paths are played at this speed (live setting)
    lift_m: float = 0.0                  # the drop path is carried this much higher between grasp and release (live setting)
    gripper_zero: float = CLOSED_AT_REST # what the closed gripper reads at rest on this arm (measured by the session)
    max_grips: int | None = 1            # closings of the gripper per try (None: as before, the model may close again)
    retreat_lift_m: float = RETREAT_LIFT_M   # rise before folding back after a miss or a stop (0: straight to rest)
    reason: str = ""                     # why the try ended without a grasp, for the journal of the tries
    finish_mode: str = DEFAULT_FINISH_MODE             # v4: "off" (the model to the end), "serrage" or "geometrie" (finish.py)
    finish_target: np.ndarray | None = None   # v4 geometrie: the 4-joint posture computed for the piece (None: serrage)
    finish_note: str = ""                # v4: what the end of the grasp did, for the journal of the tries
    close_s: float = LEGACY_CLOSE_S      # v4: seconds of the slow part of a gentle close (the default is the quick close of before)
    fingers: Fingers = field(default_factory=Fingers.default)   # the fingers fitted, with their measured "held" ranges
    shape_name: str | None = None        # Romo's name of the piece (ROND...), to pick its range
    held_opening: float | None = None    # gripper reading when the piece was judged held, for the journal of the tries

    def __post_init__(self):
        self.watch = GraspWatch(zero=self.gripper_zero, fingers=self.fingers, shape=self.shape_name)
        self.opened = False
        self.empty_ticks = 0
        self.grips = 0                   # closings of the gripper seen so far in this try
        self.closing_ticks = 0
        self.path: np.ndarray | None = None
        self.step = 0
        self.grasp_tick: int | None = None
        self.finisher = None             # v4: GraspFinish once it took over
        self.finish_tick: int | None = None
        self.empty_finish = 0

    def model_state(self, state) -> np.ndarray:
        state = np.asarray(state, np.float32).ravel()[:6]
        return state if self.target is None else np.concatenate([state, np.asarray(self.target, np.float32)])

    def after_model(self, tick: int, state, order) -> np.ndarray:
        """The order to send after the model gave `order`; switches to the drop once the piece is held."""
        order = np.asarray(order, float)
        if self.watch.update(state, order):
            return self._start_drop(tick, state)
        opening = float(np.asarray(state)[GRIPPER_COLUMN])
        ordered = float(order[GRIPPER_COLUMN])
        self.opened = self.opened or opening > HOLD_OPENING_RANGE[1]
        if (self.finish_mode in ("serrage", "geometrie") and self.opened and ordered < FINISH_TRIGGER_ORDER
                and self._near_target(state)):
            return self._start_finish(tick, state, order)
        # Require an open/close cycle, then 0.4 s fully closed on nothing.
        empty = self.opened and opening < 3.0 + gripper_shift(self.gripper_zero) and ordered < 3.0
        self.empty_ticks = self.empty_ticks + 1 if empty else 0
        if self.empty_ticks >= 12:
            return self.abort(state, reason="pince fermée sur rien")
        # One closing per try (ADR-002, D1): "closed" for GRIP_TICKS after the gripper was open, then opened again, nothing held.
        if self.opened and ordered < HOLD_ORDER_MAX:
            self.closing_ticks += 1
            if self.closing_ticks == GRIP_TICKS:
                self.grips += 1
        elif ordered > REOPEN_ORDER:
            if self.closing_ticks >= GRIP_TICKS and self.max_grips is not None and self.grips >= self.max_grips:
                return self.abort(state, reason="pince rouverte sans pièce (le modèle allait réessayer sur place)")
            self.closing_ticks = 0
        if self.max_model_ticks is not None and tick >= self.max_model_ticks:
            return self.abort(state, reason="délai de prise dépassé")
        return order

    def _start_drop(self, tick: int, state) -> np.ndarray:
        self.phase, self.grasp_tick, self.outcome = "depose", tick, "depose"
        self.held_opening = float(np.asarray(state)[GRIPPER_COLUMN])
        orders = blend_from(state, self.drop.orders)
        if self.lift_m > 0:
            orders = raise_path(orders, self.drop.release, self.lift_m, _kinematics())
        self.path = resample_path(orders, self.speed)
        self.step = 0
        return self.next_order()

    def _near_target(self, state) -> bool:
        """v4 takes over only near the grasp: each of the 4 joints within FINISH_NEAR_DEG of the target posture (the model's
        target, else the computed one). No posture known: never (the model goes on, as with v4 off)."""
        reference = self.target if self.target is not None else self.finish_target
        if reference is None:
            if "v4 : pas de posture cible" not in self.finish_note:
                self.finish_note = (self.finish_note + " ; " if self.finish_note else "") + "v4 : pas de posture cible, le modèle continue"
            return False
        gap = float(np.max(np.abs(np.asarray(state, float).ravel()[:4] - np.asarray(reference, float).ravel()[:4])))
        return gap <= FINISH_NEAR_DEG

    def _start_finish(self, tick: int, state, order) -> np.ndarray:
        """v4: the model starts to close; from now on the end of the grasp is computed (finish.py)."""
        kinematics = None
        if self.finish_mode == "geometrie" and self.finish_target is not None:
            try:
                kinematics = _kinematics()
            except (OSError, ValueError, KeyError):
                kinematics = None
        target = self.finish_target if self.finish_mode == "geometrie" else None
        self.finisher = GraspFinish(state, order, target, kinematics, self.speed, plan=close_plan(self.fingers, self.close_s))
        self.finish_note = (self.finish_note + " ; " if self.finish_note else "") + self.finisher.note
        self.phase, self.finish_tick, self.empty_finish = "fin", tick, 0
        return self.finish_step(tick, state)

    def finish_step(self, tick: int, state) -> np.ndarray:
        """v4, phase "fin": the computed order of this tick; the grasp watch decides as with the model's orders."""
        order = self.finisher.order(state)
        if self.finisher.unreached is not None:
            return self.abort(state, reason=f"fin de prise calculée : posture non atteinte ({self.finisher.unreached:.1f}° restants), pince non fermée")
        if self.finisher.watch_ready and self.watch.update(state, order):
            return self._start_drop(tick, state)
        opening = float(np.asarray(state)[GRIPPER_COLUMN])
        if self.finisher.closing and opening < 3.0 + gripper_shift(self.gripper_zero):
            self.empty_finish += 1
        else:
            self.empty_finish = 0
        if self.empty_finish >= 6:
            return self.abort(state, reason="fin de prise calculée : pince fermée sur rien")
        if self.finisher.close_ticks >= CLOSE_TICKS:
            return self.abort(state, reason="fin de prise calculée : pièce non tenue")
        return order

    def abort(self, state, outcome: str = "echec", reason: str = "") -> np.ndarray:
        """Go back to rest: no grasp ("echec") or stopped by the user ("arret"). The gripper rises first (retreat_path);
        if the kinematics cannot be loaded, the straight move of the joints of before."""
        kinematics = None
        if self.retreat_lift_m > 0:
            try:
                kinematics = _kinematics()
            except (OSError, ValueError, KeyError):
                kinematics = None
        self.path = resample_path(retreat_path(state, outcome, self.retreat_lift_m, kinematics), self.speed)
        self.phase, self.outcome, self.step = "retour", outcome, 0
        self.reason = reason or self.reason or ("arrêt demandé" if outcome == "arret" else "")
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
