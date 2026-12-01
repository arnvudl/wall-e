"""v4: the model approaches, the end of the grasp is computed (firm grip by default; page setting « Finish grasp »).

When the model starts to close the gripper near the piece, it is no longer asked. Two ways to end the grasp:
  - "serrage" (firm grip): the arm is held where the model brought it (its last order), and the gripper is closed firmly
    to 0 in 0.2 s, the arm still. On the 23/11 recordings the model closed softly (orders around 9-16 %, several times),
    while the gripper was already within 10 mm of the piece in 16 approaches out of 23 (3 grasps).
  - "geometrie": the gripper rises `FINISH_HOVER_M`, goes above the posture computed by translator v3 (inverse kinematics
    on the calibrated twin), goes down, the joints are brought to that posture by a small integral correction on the
    measured joints (the servos have I = 0), then the firm grip. Only beyond `FINISH_MIN_REACH_M`, where v3 is at least as
    precise as the model (held-out v3 error: median 11.4 mm under 200 mm, 6.3 mm beyond; the model at its first closing:
    9.4 and 7.5 mm), and only when the model is within `FINISH_MAX_GAP_DEG` of that posture. Otherwise: "serrage".

`GraspFinish` gives the orders; `V2Trial` (trial.py) watches the grasp (GraspWatch) and ends the try as before.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

DEFAULT_FINISH_MODE = "serrage"
FINISH_MODES = ("off", "serrage", "geometrie")
FINISH_TRIGGER_ORDER = 15.0   # the model orders the gripper below this after it was open: it starts its grasp, v4 takes over
FINISH_MAX_GAP_DEG = 20.0     # geometrie only if each of the 4 joints is this close to the computed posture
FINISH_NEAR_DEG = 20.0        # v4 takes over only if each of the 4 joints is this close to the target posture (the model's
                              # own target, else the computed one); farther, the model goes on. On 23/11 the gap at the
                              # first closing was 0 to 8 degrees, 14 once (Andrej, v4_twin.py).
FINISH_MIN_REACH_M = 0.20     # geometrie only from this reach from the base (closer, v3 is less precise than the model)
FINISH_OPEN = 25.0            # gripper opening during the geometric move (the model opens to 20-27 before closing)
FINISH_HOVER_M = 0.02         # the gripper rises this much, moves above the computed grasp, then goes down
RISE_TICKS, MOVE_TICKS, DESCEND_TICKS = 12, 30, 20   # at speed 1, 30 orders a second
SETTLE_TICKS = 30             # at most 1 s to bring the joints to the computed posture
SETTLE_TOLERANCE_DEG = 1.0    # ... done when every joint is this close, 3 ticks in a row
SETTLE_GAIN = 0.3             # share of the remaining joint error added to the order each tick
SETTLE_MAX_DEG = 6.0          # the correction never moves an order more than this from the computed posture
CLOSE_RAMP_TICKS = 6          # 0.2 s from the gripper's opening to fully closed
FAST_TICKS = 3                # a gentle close: 0.1 s to reach the contact zone, then the slow part
STABILIZE_TICKS = 6           # a gentle close: the "held" rule is asked this long after the order is fully closed
LEGACY_CLOSE_S = 0.2          # the close of before: one linear ramp of CLOSE_RAMP_TICKS, same decisions as on main
CLOSE_TICKS = 24              # after the ramp, 0.8 s for the grasp watch to see the piece held, else the try is a miss


@dataclass(frozen=True)
class ClosePlan:
    slow_from: float = 20.0               # opening (percent) under which the close is slow: the piece is about to be touched
    close_s: float = LEGACY_CLOSE_S       # seconds of the slow part (the default keeps the quick ramp of before)

    @property
    def legacy(self) -> bool:
        return abs(self.close_s - LEGACY_CLOSE_S) < 1e-9


def close_plan(fingers, close_s: float) -> ClosePlan:
    """The slow zone starts 3 points above the widest opening a piece is known to hold the jaws at (20 when unknown)."""
    top = max((high for _, high in fingers.held.values()), default=None)
    return ClosePlan(20.0 if top is None else top + 3.0, float(close_s))


def _smooth(count: int) -> np.ndarray:
    weights = np.linspace(0.0, 1.0, max(2, count))
    return (weights * weights * (3 - 2 * weights))[:, None]


def _segment(start, end, ticks: int) -> np.ndarray:
    weights = _smooth(ticks)[1:]
    return (1 - weights) * np.asarray(start, float) + weights * np.asarray(end, float)


def finish_target_for(xy, translator, base_xy) -> tuple[np.ndarray | None, str]:
    """(4-joint grasp posture or None, note): the posture of the geometric finish for a piece at `xy`, None when the
    geometric finish does not apply there (too close to the base, outside the area the translator was fitted on)."""
    reach = float(np.hypot(xy[0] - base_xy[0], xy[1] - base_xy[1]))
    if reach < FINISH_MIN_REACH_M:
        return None, f"pièce à {reach * 1000:.0f} mm de la base : serrage seul (le calcul n'est pas plus précis que le modèle si près)"
    if hasattr(translator, "covers") and not translator.covers(xy):
        return None, "pièce hors de la zone du traducteur v3 : serrage seul"
    return np.asarray(translator.predict(np.asarray(xy, float)[:2])[0], float)[:4], f"géométrie à {reach * 1000:.0f} mm"


class GraspFinish:
    """The orders of the end of the grasp, one per tick, from the moment the model started to close.

    `state`: the measured joints then; `last_order`: the model's last order (the arm was following it); `target`: the
    computed 4-joint posture (geometrie) or None (serrage); `kinematics`: for the rise above the piece (tool_point)."""

    def __init__(self, state, last_order, target=None, kinematics=None, speed: float = 1.0, plan: ClosePlan | None = None):
        from robot_control.target.trial import lifted_posture, resample_path

        state, last = np.asarray(state, float).ravel()[:6], np.asarray(last_order, float).ravel()[:6]
        self.mode, self.note = "serrage", "serrage"
        self.plan = plan or ClosePlan()
        hold = last.copy()
        self.path = np.empty((0, 6))
        if target is not None:
            target = np.asarray(target, float)[:4]
            gap = float(np.max(np.abs(state[:4] - target)))
            if gap > FINISH_MAX_GAP_DEG:
                self.note = f"géométrie refusée : le modèle est à {gap:.0f}° de la posture calculée, serrage seul"
            elif kinematics is None:
                self.note = "géométrie refusée : cinématique absente, serrage seul"
            else:
                self.mode, self.note = "geometrie", f"géométrie (modèle à {gap:.1f}° de la posture calculée)"
                start = np.r_[last[:5], max(float(state[5]), FINISH_OPEN)]
                goal = np.r_[target, last[4], start[5]]
                up_start, _ = lifted_posture(start, FINISH_HOVER_M, kinematics)
                up_goal, _ = lifted_posture(goal, FINISH_HOVER_M, kinematics)
                path = np.concatenate([_segment(start, up_start, RISE_TICKS), _segment(up_start, up_goal, MOVE_TICKS),
                                       _segment(up_goal, goal, DESCEND_TICKS)])
                self.path = resample_path(path, speed)
                hold = goal
        self.goal = hold                        # joints held during the settle and the grip
        self.correction = np.zeros(4)
        self.step_count = 0
        self.settle_ticks = 0 if self.mode == "geometrie" else SETTLE_TICKS     # serrage: no settle, the arm is already there
        self.settled = 0
        self.ramp_from = None
        self.close_ticks = 0                    # ticks since the gripper was ordered fully closed
        self.unreached: float | None = None     # geometrie: degrees left when the settle ran out; the gripper is not closed

    @property
    def closing(self) -> bool:
        return self.ramp_from is not None

    def order(self, state) -> np.ndarray:
        state = np.asarray(state, float).ravel()[:6]
        if self.step_count < len(self.path):
            order = self.path[self.step_count]
            self.step_count += 1
            return order.copy()
        order = self.goal.copy()
        if self.settle_ticks < SETTLE_TICKS:                         # geometrie: bring the measured joints to the posture
            error = self.goal[:4] - state[:4]
            self.settled = self.settled + 1 if np.max(np.abs(error)) <= SETTLE_TOLERANCE_DEG else 0
            self.correction = np.clip(self.correction + SETTLE_GAIN * error, -SETTLE_MAX_DEG, SETTLE_MAX_DEG)
            self.settle_ticks = SETTLE_TICKS if self.settled >= 3 else self.settle_ticks + 1
            if self.settle_ticks >= SETTLE_TICKS and self.settled < 3:
                self.unreached = float(np.max(np.abs(error)))       # never close on a posture that was not reached
            order[:4] = self.goal[:4] + self.correction
            return order
        order[:4] = self.goal[:4] + self.correction
        if self.ramp_from is None:
            self.ramp_from = float(state[5])
            self.ramp_step = 0
        self.ramp_step += 1
        if not self.plan.legacy:
            order[5] = self._gentle_gripper()
            if self._gentle_done():
                self.close_ticks += 1
            return order
        share = min(1.0, self.ramp_step / CLOSE_RAMP_TICKS)
        order[5] = (1 - share) * self.ramp_from
        if share >= 1.0:
            self.close_ticks += 1
        return order

    @property
    def watch_ready(self) -> bool:
        """May the grasp watch judge "held"? Always with the quick close (as before); with a gentle close only once the order
        is fully closed and has settled: a slow close on nothing must not look like a piece held."""
        return self.plan.legacy or self.close_ticks >= STABILIZE_TICKS

    def _slow_ticks(self) -> int:
        return max(1, round(self.plan.close_s * 30))

    def _fast_ticks(self) -> int:
        return FAST_TICKS if self.ramp_from is not None and self.ramp_from > self.plan.slow_from else 0

    def _gentle_done(self) -> bool:
        return self.ramp_step >= self._fast_ticks() + self._slow_ticks()

    def _gentle_gripper(self) -> float:
        start = float(self.ramp_from)
        knee = min(self.plan.slow_from, start)
        fast = self._fast_ticks()
        if fast and self.ramp_step <= fast:
            return start + (knee - start) * self.ramp_step / fast
        return knee * (1.0 - min(1.0, (self.ramp_step - fast) / self._slow_ticks()))
