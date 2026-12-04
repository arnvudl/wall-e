"""Central configuration: motor names, safety tolerances, and file locations.

Ports (COM*) are hardware-specific and always passed explicitly on the command
line (see `cli.py --port`) rather than hardcoded here, since they depend on
which USB socket the arm is plugged into on a given machine.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path

# The 6 joints of a SO-101 arm, in the order used throughout the LeRobot docs.
SO101_MOTOR_NAMES = [
    "shoulder_pan",
    "shoulder_lift",
    "elbow_flex",
    "wrist_flex",
    "wrist_roll",
    "gripper",
]

# Feetech STS3215 servos report position on a 12-bit encoder (one full turn).
ENCODER_RESOLUTION = 4096


@dataclass(frozen=True)
class CheckConfig:
    """Guard-fou tolerances. Defaults are a starting point — tune them after
    the first real runs at the lab, see docs/archive/v1.md."""

    tolerance_ticks: int = 20
    sweep_step: int = 100
    jump_tolerance_ticks: int = 80
    encoder_resolution: int = ENCODER_RESOLUTION
    settle_time_s: float = 0.3
    sweep_margin_ticks: int = 100
    acceleration: int = 30
    wiggle_amplitude_ticks: int = 150
    max_age: timedelta = field(default_factory=lambda: timedelta(minutes=30))


# Calibration profiles are managed by LeRobot itself (default:
# ~/.cache/huggingface/lerobot/calibration/robots/so_follower/<id>.json,
# overridable via the HF_LEROBOT_CALIBRATION env var or --calibration-dir).
# We don't duplicate that path logic here: `hardware/session.py` reads
# `robot.calibration` / `robot.calibration_fpath` directly from the LeRobot
# object once connected. Only our own project-local state lives under
# PROJECT_ROOT.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
PREFLIGHT_STATE_PATH = PROJECT_ROOT / "robot_control_data" / "preflight_state.json"

# Maps an arm id to the USB hardware id LeRobot's find-port equivalent last
# saw it on, so --port can be resolved automatically (see `so101 ports`).
PORT_REGISTRY_PATH = PROJECT_ROOT / "robot_control_data" / "known_ports.json"
CAMERA_CONFIG_PATH = PROJECT_ROOT / "robot_control_data" / "cameras.json"
# v2 setup: 16:9 sees the whole mat; at 640 x 480 our cameras crop the sides of the sensor. Models
# trained on 640 x 480 recordings (v1) expect that size: record and test with the same one.
CAMERA_WIDTH, CAMERA_HEIGHT = 640, 360
PHOTOS_DIR = PROJECT_ROOT / "photos"
JOURNAL_PATH = PROJECT_ROOT / "robot_control_data" / "journal.txt"
# Hugging Face organisation that receives datasets and models (see `so101 push`).
HF_ORG = "Wall-E-Romo"
# Arm calibrations used for every recording, versioned so another PC reuses them (see `so101 calibrations`).
CALIBRATION_REPO_DIR = PROJECT_ROOT / "calibration"
# The cell as it was recorded: reference picture of each camera view, and the arms'
# USB adapters (serial numbers, the same on every PC), both versioned with the code.
CAMERA_REFERENCES_DIR = CALIBRATION_REPO_DIR / "cameras"
REPO_PORT_REGISTRY_PATH = CALIBRATION_REPO_DIR / "known_ports.json"


def port_registry_path() -> Path:
    """This PC's own port registry if `so101 ports` was run here, else the repo's."""
    return PORT_REGISTRY_PATH if PORT_REGISTRY_PATH.exists() else REPO_PORT_REGISTRY_PATH
