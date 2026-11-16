"""How a real camera renders what the simulator draws: a colour gain and a little blur per camera, measured on the arm
(scripts/fit_camera_look.py). Applied to the simulated layer only: the real background plate already has its own look."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np


@dataclass(frozen=True)
class Look:
    gain: tuple[float, float, float] = (1.0, 1.0, 1.0)   # per channel, B G R
    blur_sigma: float = 0.0                              # pixels

    def apply(self, image_bgr: np.ndarray) -> np.ndarray:
        out = image_bgr
        if self.blur_sigma > 0:
            out = cv2.GaussianBlur(out, (0, 0), self.blur_sigma)
        if self.gain != (1.0, 1.0, 1.0):
            out = np.clip(out.astype(np.float32) * np.array(self.gain, np.float32), 0, 255).round().astype(np.uint8)
        return out


def fit_gain(real_mean: np.ndarray, simulated_mean: np.ndarray, limit: float = 0.7) -> np.ndarray:
    """The per-channel factor that brings the simulated colour of the arm to the real one (kept within [limit, 1/limit])."""
    return np.clip(np.asarray(real_mean, float) / np.asarray(simulated_mean, float), limit, 1 / limit)


def save_looks(path: Path, looks: dict[str, Look]) -> None:
    data = {name: {"gain": [round(float(g), 4) for g in look.gain], "blur_sigma": float(look.blur_sigma)} for name, look in looks.items()}
    Path(path).write_text(json.dumps(data, indent=2), encoding="utf-8")


def load_looks(path: Path) -> dict[str, Look]:
    path = Path(path)
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {name: Look(gain=tuple(v["gain"]), blur_sigma=v["blur_sigma"]) for name, v in data.items()}
