"""Unit conversion and portable trajectory banks, independent of MuJoCo."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np

JOINTS = ('shoulder_pan', 'shoulder_lift', 'elbow_flex', 'wrist_flex', 'wrist_roll', 'gripper')
LABELS = ('Base', 'Épaule', 'Coude', 'Flexion du poignet', 'Rotation du poignet', 'Pince')


def validate_noise_scale(value: float) -> float:
    value = float(value)
    if not np.isfinite(value) or not 0 <= value <= 1:
        raise ValueError('La part de hasard doit être comprise entre 0 et 1.')
    return value


@dataclass
class JointMapping:
    ranges: np.ndarray

    def __post_init__(self):
        self.ranges = np.asarray(self.ranges, dtype=float)
        if self.ranges.shape != (6, 2) or not np.isfinite(self.ranges).all() or np.any(np.diff(self.ranges) <= 0):
            raise ValueError('Six plages articulaires valides sont nécessaires.')

    def to_sim(self, state) -> np.ndarray:
        state = np.asarray(state, dtype=float)
        if state.shape != (6,) or not np.isfinite(state).all():
            raise ValueError('Une posture doit contenir six nombres finis.')
        q = np.deg2rad(state)
        low, high = self.ranges[5]
        q[5] = low + state[5] / 100 * (high - low)
        return np.clip(q, self.ranges[:, 0], self.ranges[:, 1])

    def to_robot(self, q) -> np.ndarray:
        q = np.asarray(q, dtype=float)
        if q.shape != (6,) or not np.isfinite(q).all():
            raise ValueError('Une posture doit contenir six nombres finis.')
        state = np.rad2deg(q)
        low, high = self.ranges[5]
        state[5] = (q[5] - low) / (high - low) * 100
        return state


def load_clips(path: Path) -> dict[str, np.ndarray]:
    with np.load(path, allow_pickle=False) as bank:
        clips = {name: np.asarray(bank[name], dtype=float) for name in bank.files}
    if not clips:
        raise ValueError('La banque de mouvements est vide.')
    for clip in clips.values():
        if clip.ndim != 2 or clip.shape[1] != 6 or len(clip) < 2 or not np.isfinite(clip).all():
            raise ValueError('Chaque mouvement doit contenir au moins deux postures de six nombres finis.')
    return clips


def motion_metrics(trace: np.ndarray) -> dict:
    delta = np.diff(trace, axis=0)
    reversals = ((delta[1:] * delta[:-1] < 0) & (abs(delta[1:]) > .5) & (abs(delta[:-1]) > .5)).sum(0)
    return {'reversals': reversals.tolist(), 'frames': len(trace), 'seconds': len(trace) / 30}
