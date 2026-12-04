"""Replayed drop paths (strategy §5): once the gripper holds the piece, the model is stopped and a recorded path takes
the piece to a known cell of the exchange zone (or to the trash box). The cell must be exact: the Stäubli picks there.

First version, from the demonstrations already recorded: each demo contains such a path (from the grasp to the release,
then back towards rest). For each cell of a grid laid over the exchange zone, the demo path that releases closest to
the cell's centre, with no sudden jump of the leader, is kept. Paths recorded on purpose with the leader, one per cell,
can replace them later (same file format).

A path starts at the grasp posture of its own demo; the arm holds the piece at another posture. `blend_from` moves
the start of the path onto the arm's posture and fades that offset out over the first frames.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

PROJECT = Path(__file__).resolve().parents[2]
DROPS_DIR = PROJECT / "calibration" / "depose"
GRIPPER = 5
AFTER_RELEASE_FRAMES = 10_000   # kept after the release: the whole way back to rest, as the operator did (a demo ends at rest)
BLEND_FRAMES = 15           # half a second to fade the offset between the arm's grasp posture and the path's
MAX_STEP_DEG = 8.0          # a path with a bigger jump between two orders is not kept


@dataclass
class DropPath:
    name: str                  # "case_1_2" (row, column from the arm's side) or "poubelle"
    orders: np.ndarray         # (N, 6) LeRobot units, 30 per second
    release: int               # index of the release in `orders`
    release_point: np.ndarray  # (3,) gripper tip at the release, metres, world frame
    source: str                # "STAR_V2 12"

    def to_dict(self) -> dict:
        return {"name": self.name, "source": self.source, "release": int(self.release),
                "release_point_m": [round(float(v), 4) for v in self.release_point],
                "orders": np.round(self.orders, 3).tolist()}

    @classmethod
    def from_dict(cls, data: dict) -> "DropPath":
        return cls(data["name"], np.array(data["orders"], float), int(data["release"]),
                   np.array(data["release_point_m"], float), data["source"])


def extract_drop(actions, pick: int, release: int, after: int = AFTER_RELEASE_FRAMES) -> tuple[np.ndarray, int]:
    """(orders from the grasp to a little after the release, index of the release in them)."""
    actions = np.asarray(actions, float)
    end = min(len(actions), release + after + 1)
    return actions[pick:end].copy(), release - pick


def largest_step(orders) -> float:
    orders = np.asarray(orders, float)
    return float(np.abs(np.diff(orders[:, :5], axis=0)).max()) if len(orders) > 1 else 0.0


def blend_from(state, orders, frames: int = BLEND_FRAMES) -> np.ndarray:
    """The path, starting from the arm's posture `state` instead of the path's first order: the offset of the five arm
    joints fades out linearly over `frames`. The gripper keeps the path's orders (closed, then opening)."""
    orders = np.asarray(orders, float).copy()
    offset = np.asarray(state, float)[:5] - orders[0, :5]
    weights = np.clip(1.0 - np.arange(len(orders)) / max(1, frames), 0.0, 1.0)
    orders[:, :5] += weights[:, None] * offset
    return orders


def cell_centres(zone: dict, rows: int, columns: int) -> dict[str, np.ndarray]:
    """Centres of a rows x columns grid over the zone. Row 1 is the nearest to the mat's top edge (largest y)."""
    (x0, x1), (y0, y1) = zone["x"], zone["y"]
    centres = {}
    for r in range(rows):
        for c in range(columns):
            centres[f"case_{r + 1}_{c + 1}"] = np.array([x0 + (c + 0.5) * (x1 - x0) / columns, y1 - (r + 0.5) * (y1 - y0) / rows])
    return centres


def choose_paths(candidates: list[DropPath], centres: dict[str, np.ndarray], max_step: float = MAX_STEP_DEG) -> dict[str, DropPath]:
    """For each cell, the smooth candidate whose release is closest to the cell's centre."""
    smooth = [c for c in candidates if largest_step(c.orders) <= max_step]
    chosen = {}
    for name, centre in centres.items():
        if not smooth:
            break
        best = min(smooth, key=lambda c: np.linalg.norm(c.release_point[:2] - centre))
        chosen[name] = DropPath(name, best.orders, best.release, best.release_point, best.source)
    return chosen


def save_paths(paths: dict[str, DropPath], folder: Path = DROPS_DIR, extra: dict | None = None) -> None:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name, path in paths.items():
        (folder / f"{name}.json").write_text(json.dumps({**(extra or {}), **path.to_dict()}), encoding="utf-8")


def load_paths(folder: Path = DROPS_DIR) -> dict[str, DropPath]:
    return {p.stem: DropPath.from_dict(json.loads(p.read_text(encoding="utf-8"))) for p in sorted(Path(folder).glob("*.json"))}


def center_drop(path: DropPath, centre_xy, kinematics, max_shift_m: float = .03) -> DropPath:
    """Correct a copy towards the cell centre; this is the tool tip, not a measured piece centre.

    Keep release height, wrist joint angles, gripper orders and endpoint. Hold the corrected
    release posture while opening, then smoothly rejoin the recorded retreat. No calibration writes.
    """
    from scipy.optimize import least_squares

    orders = np.asarray(path.orders, float).copy()
    release = int(path.release)
    centre = np.asarray(centre_xy, float)
    if orders.ndim != 2 or orders.shape[1] != 6 or not np.isfinite(orders).all() or not 2 <= release < len(orders)-2:
        raise ValueError("Trajet de dépose invalide pour le centrage.")
    pose = orders[release].copy()
    point = np.asarray(kinematics.tool_point(pose), float)
    if centre.shape != (2,) or not np.isfinite(centre).all() or np.linalg.norm(centre-point[:2]) > max_shift_m:
        raise ValueError(f"{path.name} : correction de centrage supérieure à 30 mm ou cible invalide.")
    wanted = np.r_[centre, point[2]]
    def residual(delta):
        state = pose.copy()
        state[:3] += delta
        return (np.asarray(kinematics.tool_point(state))-wanted)*1000
    solution = least_squares(residual, np.zeros(3), bounds=(-8.0, 8.0), max_nfev=80,
                             ftol=1e-10, xtol=1e-10, gtol=1e-10)
    if not solution.success or np.linalg.norm(residual(solution.x)) > .5:
        raise ValueError(f"{path.name} : centre non atteignable dans les limites de correction (8° / 0,5 mm calculé).")
    pose[:3] += solution.x
    opening = np.flatnonzero(orders[release:, GRIPPER] >= 20.0)
    if not len(opening):
        raise ValueError(f"{path.name} : ouverture de pince insuffisante pour la dépose centrée.")
    clear = min(release+int(opening[0])+6, len(orders)-2)
    end = min(clear+20, len(orders)-1)
    if end-clear < 5:
        raise ValueError(f"{path.name} : retour enregistré trop court après ouverture.")
    up = np.linspace(0, 1, release+1)
    up = up*up*(3-2*up)
    orders[:release+1, :3] += up[:, None]*solution.x
    orders[release:clear+1, :5] = pose[:5]
    down = np.linspace(1, 0, end-clear+1)
    down = down*down*(3-2*down)
    orders[clear:end+1, :5] = path.orders[clear:end+1, :5] + down[:, None]*(pose[:5]-path.orders[clear, :5])
    if largest_step(orders) > max(MAX_STEP_DEG, largest_step(path.orders)) + 1e-6:
        raise ValueError(f"{path.name} : le centrage augmenterait trop un pas articulaire.")
    return DropPath(path.name, orders, release, np.asarray(kinematics.tool_point(pose)), path.source)


class DropPlanner:
    """Small per-session cache, called by the controller thread before a piece is submitted."""
    def __init__(self, paths, centres, kinematics):
        from functools import lru_cache
        self.paths, self.centres, self.kinematics = paths, centres, kinematics
        self._cached = lru_cache(maxsize=16)(self._prepare)

    def prepare(self, case: str, dx_mm: float = 0., dy_mm: float = 0.) -> DropPath:
        for value in (dx_mm, dy_mm):
            if isinstance(value, bool) or not np.isfinite(value) or not -10 <= value <= 10:
                raise ValueError("Décalage de dépose : -10 à +10 mm par axe.")
        return self._cached(case, float(dx_mm), float(dy_mm))

    def _prepare(self, case, dx_mm, dy_mm):
        if case == 'poubelle':
            return self.paths[case]
        if case not in self.centres or case not in self.paths:
            raise ValueError(f"Trajet de dépose absent : {case}")
        target = np.asarray(self.centres[case]) + np.array([dx_mm, dy_mm])/1000
        return center_drop(self.paths[case], target, self.kinematics)


def raise_path(orders, release: int, height_m: float, kinematics, ramp_up: int | None = None, ramp_down: int | None = None) -> np.ndarray:
    """The same path carried `height_m` higher between the grasp and the release, so the piece passes over the others.

    For each order before the release, shoulder_lift and elbow_flex are changed together so that the gripper tip rises by the
    wanted height without moving sideways (a 2x2 solve on a finite-difference Jacobian, tip height and distance from the base).
    The lift fades in over `ramp_up` orders and out over the `ramp_down` orders before the release (by default 30 % and 35 % of the
    way to the release: the recorded paths are short, 40 to 60 orders): the release itself, and everything after it, stay exactly
    as recorded (the cell must be exact)."""
    orders = np.asarray(orders, float).copy()
    if height_m <= 0.0 or release < 2:
        return orders
    count = min(release + 1, len(orders))
    ramp_up = ramp_up if ramp_up is not None else max(5, int(release * 0.30))
    ramp_down = ramp_down if ramp_down is not None else max(8, int(release * 0.35))
    index = np.arange(count)
    weight = np.minimum(1.0, index / max(1, ramp_up)) * np.minimum(1.0, (release - index) / max(1, ramp_down))
    weight = np.clip(weight, 0.0, 1.0)
    weight = weight * weight * (3 - 2 * weight)                          # smoothstep: no kink at either end
    base_xy = np.asarray([kinematics.base["x_m"], kinematics.base["y_m"]], float)
    states = orders[:count]
    delta = 0.5
    tips = [kinematics.tool_points(states)]
    for joint in (1, 2):
        moved = states.copy()
        moved[:, joint] += delta
        tips.append(kinematics.tool_points(moved))
    radial = tips[0][:, :2] - base_xy
    radial /= np.maximum(np.linalg.norm(radial, axis=1, keepdims=True), 1e-9)
    columns = [((tip[:, 2] - tips[0][:, 2]) / delta, np.einsum("ij,ij->i", tip[:, :2] - tips[0][:, :2], radial) / delta) for tip in tips[1:]]
    jacobian = np.stack([np.stack([columns[0][0], columns[1][0]], 1), np.stack([columns[0][1], columns[1][1]], 1)], 1)   # (N, 2, 2)
    wanted = np.stack([height_m * weight, np.zeros(count)], 1)[:, :, None]
    change = np.zeros((count, 2))
    for i in range(count):
        if weight[i] > 0:
            try:
                change[i] = np.linalg.solve(jacobian[i], wanted[i])[:, 0]
            except np.linalg.LinAlgError:
                change[i] = 0.0
    change = np.clip(change, -12.0, 12.0)                                # never a big joint move for a small lift
    orders[:count, 1] += change[:, 0]
    orders[:count, 2] += change[:, 1]
    return orders


MAX_LOWER_MM = 30.0


def dive_mm(lower_mm: float, radius_mm: float, dive_from_mm: float, dive_per_100mm: float) -> float:
    """How far (mm) to lower the target posture for a piece `radius_mm` from the arm's base: the constant `lower_mm`, plus
    `dive_per_100mm` mm for every 100 mm beyond `dive_from_mm` (the farther from the base, the deeper), capped at MAX_LOWER_MM.
    A slope of 0 gives `lower_mm` alone (the behaviour before the dive)."""
    extra = dive_per_100mm * max(0.0, radius_mm - dive_from_mm) / 100.0
    return float(min(MAX_LOWER_MM, max(0.0, lower_mm + extra)))


def lower_posture(target4, state6, height_m: float, kinematics, max_change: float = 12.0) -> np.ndarray:
    """The target posture (shoulder_pan, shoulder_lift, elbow_flex, wrist_flex) changed so that the gripper tip it describes is `height_m` lower.

    Only shoulder_lift and elbow_flex move (a 2x2 solve on a finite-difference Jacobian, tip height and distance from the base, like `raise_path`),
    so the tip does not move sideways; pan and wrist_flex are kept, and the wrist roll comes from the arm's current state (it does not move the
    tip much). At most `max_change` units on a joint: a nudge, never a big move. 0 or less returns the posture unchanged."""
    target = np.asarray(target4, float).copy()
    if height_m <= 0.0:
        return target
    state = np.asarray(state6, float).ravel()
    pose = np.array([[target[0], target[1], target[2], target[3], state[4], state[5]]])
    base_xy = np.array([kinematics.base["x_m"], kinematics.base["y_m"]], float)
    delta = 0.5
    tips = [kinematics.tool_points(pose)]
    for joint in (1, 2):
        moved = pose.copy()
        moved[:, joint] += delta
        tips.append(kinematics.tool_points(moved))
    radial = tips[0][0, :2] - base_xy
    radial = radial / max(np.linalg.norm(radial), 1e-9)
    columns = [((tip[0, 2] - tips[0][0, 2]) / delta, float(np.dot(tip[0, :2] - tips[0][0, :2], radial)) / delta) for tip in tips[1:]]
    jacobian = np.array([[columns[0][0], columns[1][0]], [columns[0][1], columns[1][1]]])
    try:
        change = np.linalg.solve(jacobian, np.array([-height_m, 0.0]))
    except np.linalg.LinAlgError:
        return target
    change = np.clip(change, -max_change, max_change)
    target[1] += change[0]
    target[2] += change[1]
    return target
