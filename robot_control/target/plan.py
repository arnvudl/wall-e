"""What each episode becomes for the v2 training with a target posture (report, eq. 9-10).

- The grasp: frame where the gripper holds the piece (twin.grasps.grasp_frames, the gripper signal) and the posture of
  the four position joints at that frame: the true target posture q^s of the episode.
- The episode is cut a little after the grasp: from there on, the arm is driven by a replayed drop path, not by the
  model, so the model only has to learn to reach and close.
- A share η of the training episodes gets the posture predicted by the translator instead of the true one, so that the
  model tolerates the translator's errors at run time. The choice is drawn once, reproducibly.
- The augmented state is [q_t ; q*]: six joint values then the four target values, on every frame of the episode.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from robot_control.target.translator import TARGET_JOINTS
from robot_control.twin.arm import JOINTS

TARGET_COLUMNS = [JOINTS.index(name) for name in TARGET_JOINTS]
STATE_NAMES = [f"{name}.pos" for name in JOINTS]
TARGET_NAMES = [f"target_{name}.pos" for name in TARGET_JOINTS]
CUT_MARGIN_FRAMES = 10      # kept after the grasp (1/3 s): the model closes the gripper, then the drop path takes over
PREDICTED_SHARE = 0.25      # η: share of training episodes conditioned on the translator's posture
# A piece seen by the camera further than this from the gripper tip at the grasp is another piece (or a wrong detection).
POSITION_AGREEMENT_M = 0.03


@dataclass
class EpisodeTarget:
    episode: int
    pick: int                  # frame of the grasp
    length: int                # frames kept
    true_posture: np.ndarray   # (4,) degrees
    position: np.ndarray       # (2,) metres, where the piece was
    position_source: str       # "camera" or "pince" (gripper tip at the grasp)
    target: np.ndarray | None = None   # (4,) what the model is given
    predicted: bool = False


def grasp_posture(states, pick: int) -> np.ndarray:
    return np.asarray(states, float)[pick, TARGET_COLUMNS]


def cut_length(pick: int, length: int, margin: int = CUT_MARGIN_FRAMES) -> int:
    return int(min(length, pick + margin + 1))


def piece_position(camera_xy, tip_xy, agreement: float = POSITION_AGREEMENT_M) -> tuple[np.ndarray, str]:
    """The camera's position of the piece when it agrees with where the gripper closed, else the gripper's."""
    tip_xy = np.asarray(tip_xy, float)[:2]
    if camera_xy is not None and np.linalg.norm(np.asarray(camera_xy, float)[:2] - tip_xy) <= agreement:
        return np.asarray(camera_xy, float)[:2], "camera"
    return tip_xy, "pince"


def predicted_episodes(episodes, share: float = PREDICTED_SHARE, seed: int = 0) -> set[int]:
    """The episodes (a share of them, drawn once with a fixed seed) conditioned on the translator's posture."""
    episodes = sorted(int(e) for e in episodes)
    count = int(round(share * len(episodes)))
    order = np.random.default_rng(seed).permutation(len(episodes))
    return {episodes[i] for i in order[:count]}


def assign_targets(targets: list[EpisodeTarget], translator, share: float = PREDICTED_SHARE, seed: int = 0) -> None:
    """Eq. (10): the true posture, or for a share η of the episodes the translator's prediction from the position."""
    chosen = predicted_episodes([t.episode for t in targets], share, seed) if translator is not None else set()
    for target in targets:
        target.predicted = target.episode in chosen
        target.target = translator.predict(target.position)[0] if target.predicted else target.true_posture.copy()


def augmented_state(states, target) -> np.ndarray:
    """Eq. (9): [q_t ; q*] on every frame."""
    states = np.asarray(states, np.float32)
    return np.concatenate([states, np.repeat(np.asarray(target, np.float32)[None], len(states), 0)], 1)
