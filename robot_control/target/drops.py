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
