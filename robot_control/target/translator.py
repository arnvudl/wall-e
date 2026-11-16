"""The coordinate translator ĝ (report, eq. 7-8): position of a piece on the mat -> posture of the arm that grasps it.

A polynomial of degree 2 or 3 in (x, y), fitted by ridge least squares on the pairs (piece position, grasp posture) of
the demonstrations. Positions are metres in the twin's world frame (origin at ArUco 0, see twin/camera.py), so the
translator survives a camera that moved: only the arm's base and its calibration must stay where they are.

Wrist roll is left out: it follows the orientation of the piece, not its position.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

TARGET_JOINTS = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex")
DEFAULT_DEGREE = 2
DEFAULT_RIDGE = 1e-3


def _features(normalised: np.ndarray, degree: int) -> np.ndarray:
    x, y = normalised[:, 0], normalised[:, 1]
    columns = [x ** i * y ** (d - i) for d in range(degree + 1) for i in range(d + 1)]
    return np.stack(columns, 1)


@dataclass
class Translator:
    degree: int
    centre: np.ndarray       # (2,) mean position of the training pieces
    scale: np.ndarray        # (2,) their spread, so that the polynomial works on numbers near 1
    coefficients: np.ndarray  # (features, 4)
    area: tuple[float, float, float, float] | None = None   # (x0, x1, y0, y1) of the training pieces, metres

    @classmethod
    def fit(cls, positions, postures, degree: int = DEFAULT_DEGREE, ridge: float = DEFAULT_RIDGE) -> "Translator":
        positions, postures = np.asarray(positions, float), np.asarray(postures, float)
        if len(positions) < (degree + 1) * (degree + 2) // 2:
            raise ValueError(f"Trop peu de saisies ({len(positions)}) pour un polynôme de degré {degree}.")
        centre, scale = positions.mean(0), positions.std(0) + 1e-9
        design = _features((positions - centre) / scale, degree)
        lhs = design.T @ design + ridge * np.eye(design.shape[1])
        coefficients = np.linalg.solve(lhs, design.T @ postures)
        area = (float(positions[:, 0].min()), float(positions[:, 0].max()), float(positions[:, 1].min()), float(positions[:, 1].max()))
        return cls(degree, centre, scale, coefficients, area)

    def covers(self, xy, margin: float = 0.02) -> bool:
        """Is this position inside the area the translator learnt (plus a margin)? Outside it, a polynomial extrapolates
        and can give a posture no demonstration ever had."""
        if self.area is None:
            return True
        x, y = np.asarray(xy, float)[:2]
        x0, x1, y0, y1 = self.area
        return x0 - margin <= x <= x1 + margin and y0 - margin <= y <= y1 + margin

    def predict(self, positions) -> np.ndarray:
        positions = np.atleast_2d(np.asarray(positions, float))
        return _features((positions - self.centre) / self.scale, self.degree) @ self.coefficients

    def to_dict(self) -> dict:
        return {"degree": self.degree, "joints": list(TARGET_JOINTS), "centre_m": self.centre.tolist(),
                "scale_m": self.scale.tolist(), "coefficients": self.coefficients.tolist(),
                "zone_m": None if self.area is None else [round(v, 4) for v in self.area]}

    @classmethod
    def from_dict(cls, data: dict) -> "Translator":
        area = tuple(data["zone_m"]) if data.get("zone_m") else None
        return cls(int(data["degree"]), np.array(data["centre_m"], float), np.array(data["scale_m"], float),
                   np.array(data["coefficients"], float), area)

    def save(self, path: Path, extra: dict | None = None) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({**(extra or {}), **self.to_dict()}, indent=2, ensure_ascii=False), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "Translator":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


def spatial_groups(positions, count: int = 9, seed: int = 0) -> np.ndarray:
    """Group the pieces into `count` areas of the mat (k-means): hiding a whole area tests positions never seen."""
    positions = np.asarray(positions, float)
    rng = np.random.default_rng(seed)
    centres = positions[rng.choice(len(positions), size=min(count, len(positions)), replace=False)]
    for _ in range(50):
        labels = np.argmin(((positions[:, None] - centres[None]) ** 2).sum(-1), 1)
        updated = np.array([positions[labels == k].mean(0) if np.any(labels == k) else centres[k] for k in range(len(centres))])
        if np.allclose(updated, centres):
            break
        centres = updated
    return labels


def unseen_area_errors(positions, postures, groups, degree: int = DEFAULT_DEGREE) -> np.ndarray:
    """Mean absolute error (degrees, per joint) when each area is predicted from the others only."""
    positions, postures, groups = np.asarray(positions, float), np.asarray(postures, float), np.asarray(groups)
    errors = []
    for group in np.unique(groups):
        hidden = groups == group
        if hidden.all() or (~hidden).sum() < (degree + 1) * (degree + 2) // 2:
            continue
        model = Translator.fit(positions[~hidden], postures[~hidden], degree)
        errors.append(np.abs(model.predict(positions[hidden]) - postures[hidden]))
    return np.concatenate(errors).mean(0)


def choose_degree(positions, postures, degrees=(2, 3), areas: int = 9) -> tuple[int, dict[int, np.ndarray]]:
    """The degree with the smallest error on unseen areas of the mat (base, shoulder, elbow: the joints that tell two
    neighbouring pieces apart). On the v2 recordings degree 2 wins: 2.0 / 4.4 / 6.7 degrees against 2.5 / 8.8 / 10.7."""
    groups = spatial_groups(positions, areas)
    errors = {degree: unseen_area_errors(positions, postures, groups, degree) for degree in degrees}
    return min(errors, key=lambda d: errors[d][:3].mean()), errors
