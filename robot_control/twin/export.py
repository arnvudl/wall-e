"""Describe an exported episode (joint values + camera frames) for the twin viewer."""

from __future__ import annotations

import numpy as np


def subsample(total: int, every: int) -> list[int]:
    return list(range(0, total, every))


def frame_name(camera: str, position: int) -> str:
    return f"{camera}_{position:04d}.jpg"


def piece_info(shape: str, start, end, pick, release, every: int) -> dict | None:
    """Where the piece is at the start and at the end, and when the gripper takes and lets it go, in exported frames."""
    if start is None and end is None:
        return None
    return {
        "shape": shape,
        "start": None if start is None else [round(float(v), 4) for v in start],
        "end": None if end is None else [round(float(v), 4) for v in end],
        "pick": None if pick is None else int(pick) // every,
        "release": None if release is None else int(release) // every,
    }


def build_meta(dataset: str, episode: int, fps: float, every: int, states, actions, cameras: list[str], piece: dict | None = None) -> dict:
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
        "piece": piece,
    }
