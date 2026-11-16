"""The automatic mode on the real cell: the top camera as the source, `scripts/rollout_v2.py` on the arm as the runner.

The camera is opened only to take a picture and released at once: the arm's run opens the cameras itself.
Every run is a separate process (like every menu command): a crash ends it and frees the serial port.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np

from robot_control.auto.controller import RunResult

ROOT = Path(__file__).resolve().parents[2]
V2_SCRIPT = ROOT / "scripts" / "rollout_v2.py"
DEFAULT_MODEL = "Wall-E-Romo/smolvla_formes_v2_cible_reg_step2000"
CASES = ["case_1_1", "case_1_2", "case_2_1", "case_2_2"]
# One fixed cell of the exchange zone per shape (a conform piece always goes to the same place).
SHAPE_CASES = {"star": "case_1_1", "triangle": "case_1_2", "hexagon": "case_2_1", "circle": "case_2_2"}


class CameraSource:
    """The top camera: a median of a few frames (noise and flicker go), taken fresh at every look."""

    def __init__(self, index: int, empty_rgb: np.ndarray, top_camera, base_xy, tip_xy=(0.26, -0.10), frames: int = 7,
                 open_camera=None):
        self.index, self.empty, self.top_camera, self.base_xy, self.tip_xy, self.frames = index, empty_rgb, top_camera, base_xy, tip_xy, frames
        if open_camera is None:
            from robot_control.hardware.cameras import open_camera
        self._open = open_camera

    def snapshot(self) -> np.ndarray:
        capture = self._open(self.index)
        images = []
        try:
            for _ in range(self.frames + 3):
                ok, image = capture.read()
                if ok:
                    images.append(image)
        finally:
            capture.release()
        if len(images) < 4:
            raise RuntimeError(f"Caméra du dessus (index {self.index}) : pas d'image.")
        median = np.median(np.stack(images[3:]), axis=0).astype(np.uint8)
        return np.ascontiguousarray(median[:, :, ::-1])


def rollout_arguments(python: str, case: str, command: list[str], target_xy, timeout_s: float, result_file: Path,
                      control_file: Path | None = None) -> list[str]:
    """The v2 loop around `lerobot-rollout <command>`, for one given piece."""
    control = ["--control", str(control_file)] if control_file else []
    return [python, str(V2_SCRIPT), "--case", case, "--target-xy", f"{target_xy[0]:.4f}", f"{target_xy[1]:.4f}",
            "--timeout", f"{timeout_s:g}", "--result", str(result_file), *control, "--", *command]


class ArmRunner:
    """One piece = one run of the arm: the model approaches and closes, the recorded path drops the piece and brings the arm
    back to rest, the run ends by itself. The result file says how it went."""

    def __init__(self, follower_port: str, follower_id: str, cameras: dict, backend, model: str, device: str = "cuda",
                 grasp_timeout_s: float = 30.0, max_run_s: int = 120, call=subprocess.call, control_file: Path | None = None):
        self.follower_port, self.follower_id, self.cameras, self.backend = follower_port, follower_id, cameras, backend
        self.model, self.device, self.timeout, self.max_run, self.call = model, device, grasp_timeout_s, max_run_s, call
        self.control_file = control_file

    def command(self, task: str) -> list[str]:
        from robot_control.modes.test_model import rollout_command
        from robot_control.modes.train_commands import CAMERA_RENAME_SMOLVLA

        return rollout_command(self.model, "smolvla", self.follower_port, self.follower_id, self.cameras, self.backend,
                               self.device, task=task, duration_s=self.max_run, rename_map=CAMERA_RENAME_SMOLVLA)

    def run(self, piece, case: str) -> RunResult:
        started = time.time()
        with tempfile.TemporaryDirectory(prefix="auto_run_") as folder:
            result_file = Path(folder) / "result.json"
            argv = rollout_arguments(sys.executable, case, self.command(piece.task), piece.centre_m, self.timeout, result_file,
                                     self.control_file)
            code = self.call(argv)
            outcome = ""
            if result_file.is_file():
                outcome = json.loads(result_file.read_text(encoding="utf-8")).get("outcome", "")
        seconds = time.time() - started
        if outcome == "depose":
            return RunResult(True, "", seconds)
        if outcome == "arret":
            return RunResult(False, "arrêté : le bras est rentré au repos puis relâché", seconds, stopped=True)
        if outcome == "echec":
            return RunResult(False, "pas de prise à temps, le bras est rentré au repos", seconds)
        return RunResult(False, f"arrêt inattendu (code {code}) : vérifiez le bras avant de relancer", seconds)
