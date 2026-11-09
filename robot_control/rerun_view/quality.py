"""Checks of a recorded episode before it goes into training, from its joint values and time stamps only (no video).

The numbers go into the episode's Rerun file as properties, so that the catalog can sort and filter all episodes of
all datasets at once (see catalog.py), and into a table printed by `so101 rerun qualite`.
"""

from __future__ import annotations

from typing import Callable

import numpy as np

from robot_control.twin.grasps import grasp_frames

# A leader move of more than this between two frames (1/30 s) is not a hand move: a glitch of the arm or of the bus.
JUMP_DEG = 25.0
# The episode starts when an order has moved this far from the first one.
MOVE_START_DEG = 1.0
IDLE_START_S = 3.0
LONG_FACTOR, SHORT_FACTOR = 1.6, 0.5


def episode_report(states, actions, timestamps, fps: float,
                   grasp: Callable[[np.ndarray, np.ndarray], tuple[int, int] | None] = grasp_frames) -> dict:
    states, actions, timestamps = np.asarray(states, float), np.asarray(actions, float), np.asarray(timestamps, float)
    gaps = np.diff(timestamps) * fps
    lost = int(np.sum(np.maximum(np.round(gaps) - 1, 0))) if len(gaps) else 0
    steps = np.abs(np.diff(actions[:, :5], axis=0))
    moved = np.where(np.abs(actions[:, :5] - actions[0, :5]).max(1) > MOVE_START_DEG)[0]
    first_move = int(moved[0]) if len(moved) else len(actions)
    held = grasp(states, actions)
    return {
        "images": int(len(timestamps)),
        "duree_s": round(float(timestamps[-1] - timestamps[0] + 1 / fps), 3) if len(timestamps) else 0.0,
        "images_perdues": lost,
        "saut_max_deg": round(float(steps.max()), 2) if steps.size else 0.0,
        "attente_debut_s": round(float(timestamps[min(first_move, len(timestamps) - 1)] - timestamps[0]), 3),
        "prise": held is not None,
        "prise_s": None if held is None else float(timestamps[held[0]] - timestamps[0]),
        "depot_s": None if held is None else float(timestamps[held[1]] - timestamps[0]),
    }


def flags(report: dict, typical_duration: float) -> list[str]:
    """What looks wrong in an episode, in words. `typical_duration`: the median duration of its dataset."""
    found = []
    if report["images_perdues"]:
        found.append("images perdues")
    if not report["prise"]:
        found.append("pas de prise")
    if report["saut_max_deg"] > JUMP_DEG:
        found.append("saut d'ordre")
    if report["attente_debut_s"] > IDLE_START_S:
        found.append("attente au début")
    if report["duree_s"] > LONG_FACTOR * typical_duration:
        found.append("trop long")
    if report["duree_s"] < SHORT_FACTOR * typical_duration:
        found.append("trop court")
    return found
