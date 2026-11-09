"""Run a trained model on the arm with `lerobot-rollout`, with the ports and the
cameras this PC already knows, then note each trial (success / failure).

Two ways to run:
- autonomous trials ("base" strategy): the model drives the arm for a fixed time;
- human corrections ("dagger" strategy): the model drives, the operator pauses it
  (space) and corrects with the leader arm (tab); only the corrections are
  recorded, as a new dataset to add to the training data.

Command building is pure and unit-tested; running it needs the real arm.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from robot_control.modes.record import DATASET_ORG, cameras_option

VLA_TYPES = {"pi05", "pi0", "smolvla", "pi0_fast", "xvla", "groot"}
# Slow models (several hundred ms per decision) keep moving smoothly with
# Real-Time Chunking: the next chunk is computed while the current one plays.
# SmolVLA is left out: on the arm (16 Oct) RTC made smolvla_formes_v1 jerk at every chunk switch, with a
# horizon of 10 and worse with 30. Synchronous inference plays the whole 50-action chunk, then pauses ~0.7 s.
RTC_TYPES = {"pi05", "pi0"}
RTC_ARGS = ["--inference.type=rtc", "--inference.rtc.execution_horizon=10", "--inference.rtc.max_guidance_weight=10.0"]
# Each trial kept for Rerun: what the arm did and what the model planned (robot_control/rerun_view/live.py).
TRACE_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "rollout_rerun.py"
V2_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "rollout_v2.py"
TRIALS_DIR = Path(__file__).resolve().parents[2] / "robot_control_data" / "rerun" / "essais"
VERDICT_SUFFIX = {"r": "reussi", "e": "echec", "a": "non-compte"}


def rollout_command(
    policy_repo: str,
    policy_type: str,
    follower_port: str,
    follower_id: str,
    cameras: dict[str, int],
    camera_backend: str | None,
    device: str,
    task: str = "",
    duration_s: int = 40,
    rtc: bool = False,
    display: bool = False,
    rename_map: dict[str, str] | None = None,
    strategy: str = "base",
    leader_port: str | None = None,
    leader_id: str | None = None,
    dataset_name: str | None = None,
    num_episodes: int = 20,
) -> list[str]:
    command = [
        f"--strategy.type={strategy}",
        f"--policy.path={policy_repo}",
        f"--policy.device={device}",
        "--robot.type=so101_follower",
        f"--robot.port={follower_port}",
        f"--robot.id={follower_id}",
        f"--robot.cameras={cameras_option(cameras, backend=camera_backend, fourcc='MJPG' if camera_backend else None)}",
    ]
    if policy_type in ("pi05", "pi0") and device == "cuda":
        # 3.6 billion parameters: 14.5 GB in float32, 7.2 GB in bfloat16 (fits a 12 GB card).
        command.append("--policy.dtype=bfloat16")
    if task:
        command.append(f"--task={task}")
    if rtc:
        command += RTC_ARGS
    if rename_map:
        pairs = ", ".join(f'"{k}": "{v}"' for k, v in rename_map.items())
        command.append(f"--rename_map={{{pairs}}}")
    if display:
        command += ["--display_data=true", "--display_compressed_images=true"]

    if strategy == "base":
        command.append(f"--duration={duration_s}")
    elif strategy == "dagger":
        if not (leader_port and leader_id and dataset_name):
            raise ValueError("La correction humaine a besoin du bras leader et d'un nom de jeu de données.")
        command += [
            f"--strategy.num_episodes={num_episodes}",
            "--teleop.type=so101_leader",
            f"--teleop.port={leader_port}",
            f"--teleop.id={leader_id}",
            f"--dataset.repo_id={DATASET_ORG}/so101_{dataset_name}",
            f"--dataset.single_task={task}",
            "--dataset.push_to_hub=false",
            # Same video settings as the recordings, so corrections can be merged with them.
            "--dataset.streaming_encoding=true",
            "--dataset.rgb_encoder.vcodec=h264",
            "--dataset.rgb_encoder.preset=ultrafast",
        ]
    else:
        raise ValueError(f"Stratégie inconnue : {strategy}")
    return command


def camera_mismatch(model_cameras: list[str], rename_map: dict[str, str] | None, cameras: dict[str, int]) -> list[str]:
    """Model camera names that this PC cannot provide (after renaming)."""
    provided = {(rename_map or {}).get(f"observation.images.{name}", f"observation.images.{name}") for name in cameras}
    return sorted(set(model_cameras) - provided)


def traced_rollout_argv(python: str, rrd: Path, command: list[str], viewer: bool = False) -> list[str]:
    """The same trial as `lerobot-rollout <command>`, written to a Rerun file by scripts/rollout_rerun.py."""
    return [python, str(TRACE_SCRIPT), "--rrd", str(rrd), *(["--viewer"] if viewer else []), "--", *command]


def trial_file(folder: Path, model_label: str, now: datetime | None = None) -> Path:
    return Path(folder) / f"{model_label}_{(now or datetime.now()):%Y%m%d-%H%M%S}.rrd"


def mark_trial(path: Path, verdict: str) -> Path | None:
    """Add the result to the trial's file name (r = réussi, e = échec, a = not counted). None if there is no file."""
    path = Path(path)
    if not path.is_file():
        return None
    marked = path.with_name(f"{path.stem}_{VERDICT_SUFFIX.get(verdict, 'non-compte')}{path.suffix}")
    path.rename(marked)
    return marked


def v2_rollout_argv(python: str, case: str, command: list[str], rrd: Path | None = None) -> list[str]:
    """A v2 trial (target posture, erasing, drop path) around `lerobot-rollout <command>`: scripts/rollout_v2.py."""
    return [python, str(V2_SCRIPT), "--case", case, *(["--rrd", str(rrd)] if rrd else []), "--", *command]
