"""The grasps of a dataset folder (a recording or a prepared one), read-only: for each episode the grasp frame, the
true target posture, and where the piece was (top camera at the first frame, checked against the gripper tip)."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from robot_control.rerun_view.episode import decode_frames, list_episodes, read_episode
from robot_control.rerun_view.kinematics import ArmKinematics
from robot_control.target.plan import EpisodeTarget, cut_length, grasp_posture, piece_position
from robot_control.twin.grasps import GREEN, ORANGE, PIECE_CENTRE_Z, RED, YELLOW, grasp_frames
from robot_control.twin.grasps import piece_position as camera_piece_position

COLOURS = {"yellow": YELLOW, "green": GREEN, "red": RED, "orange": ORANGE}


def colour_of(task: str):
    """The colour range of the piece an instruction names ("Pick the green star"), None if it names none."""
    lowered = task.lower()
    return next((colour for word, colour in COLOURS.items() if word in lowered), None)


def collect_targets(root: Path, margin: int | None = None, progress=None) -> tuple[list[EpisodeTarget], list[int]]:
    """(targets of the episodes with a grasp, episodes without one)."""
    from robot_control.rerun_view.cell import load_cameras

    top = load_cameras().get("dessus")
    kinematics = ArmKinematics.from_file()
    targets, missing = [], []
    episodes = list_episodes(root)
    for number, episode in enumerate(episodes, start=1):
        data = read_episode(root, episode)
        frames = grasp_frames(data.states, data.actions)
        if frames is None:
            missing.append(episode)
            continue
        pick = frames[0]
        tip = kinematics.tool_point(data.states[pick])
        seen = None
        colour = colour_of(data.task)
        if colour is not None and top is not None and "dessus" in data.videos:
            _, rgb = next(decode_frames(data.videos["dessus"]))
            seen = camera_piece_position(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), top, colour, PIECE_CENTRE_Z)
        position, source = piece_position(seen, tip)
        length = len(data.timestamps)
        targets.append(EpisodeTarget(episode, pick, cut_length(pick, length) if margin is None else cut_length(pick, length, margin),
                                     grasp_posture(data.states, pick), position, source))
        if progress and number % 20 == 0:
            progress(f"    {number}/{len(episodes)} épisodes lus")
    return targets, missing
