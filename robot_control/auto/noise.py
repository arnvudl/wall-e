"""Explicit inference experiments; proximity means joint posture, not Cartesian alignment."""

from dataclasses import dataclass

import numpy as np

from robot_control.modes.async_inference import validate_noise_scale

DEFAULT_AUTO_NOISE = 0.55        # found "much better" than 1 on the real arm (16 Nov 2026)


@dataclass(frozen=True)
class NoiseProfile:
    far: float = DEFAULT_AUTO_NOISE
    near: float | None = None

    def __post_init__(self):
        validate_noise_scale(self.far)
        if self.near is not None and validate_noise_scale(self.near) > self.far:
            raise ValueError('Le bruit proche doit être inférieur ou égal au bruit de départ.')

    def scale(self, state) -> float:
        if self.near is None:
            return self.far
        values = np.asarray(state, dtype=float)
        if values.shape != (10,) or not np.isfinite(values).all():
            raise ValueError('Le mode progressif exige les six articulations et les quatre angles cibles valides.')
        # Maximum error of the four position joints, in raw LeRobot degrees.
        error = float(np.max(np.abs(values[:4] - values[6:10])))
        weight = float(np.clip((error - 5.0) / 15.0, 0, 1))
        return float(self.near + weight * (self.far - self.near))
