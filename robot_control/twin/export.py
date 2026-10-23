"""Describe an exported episode (joint values + camera frames) for the twin viewer."""

from __future__ import annotations

import numpy as np


def subsample(total: int, every: int) -> list[int]:
    return list(range(0, total, every))


def frame_name(camera: str, position: int) -> str:
    return f"{camera}_{position:04d}.jpg"


def build_meta(dataset: str, episode: int, fps: float, every: int, states, actions, cameras: list[str]) -> dict:
    """`states` / `actions`: one row of 6 joint values per recorded frame (all frames of the episode)."""
    kept = subsample(len(states), every)
    return {
        "dataset": dataset,
        "episode": int(episode),
        "fps": float(fps) / every,
        "frames": len(kept),
        "cameras": list(cameras),
        "state": [np.asarray(states[i], float).tolist() for i in kept],
        "action": [np.asarray(actions[i], float).tolist() for i in kept],
        "files": {camera: [frame_name(camera, n) for n in range(len(kept))] for camera in cameras},
    }
