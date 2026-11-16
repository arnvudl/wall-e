"""Asynchronous inference for SmolVLA: a policy server computes the next action chunk while the arm still
plays the current one, and the client fuses the overlap of the two chunks (LeRobot `async_inference`).

Why: in synchronous mode (`lerobot-rollout`) the arm plays a whole 50-action chunk, stops about half a second
to compute the next one, then jumps to it. Offline replay of the client's logic with the v1 model (3 episodes,
inference 0.45 s, operator's frames as observations, so not a closed loop):
  synchronous, normal noise ........... biggest step 33 deg, 56 held ticks;
  LeRobot's async (0.3 / 0.7 blend) ... biggest step 44 deg (the fixed blend jumps at every handover);
  our async (cross-fade, noise x0.3) .. biggest step 9 deg, shake 0.31 (operator 0.24), no stall.
The shake comes from the random start (noise), the jump from the way chunks are switched: both are needed.
The SmolVLA paper and blog report async inference finishing tasks about 30 % faster.

Command building is pure and unit-tested; running it needs the arm (not tried on it yet) and the
`grpcio` package (`pip install "lerobot[async]"`, see pyproject.toml).
"""

from __future__ import annotations

from pathlib import Path
import math

from robot_control.modes.record import cameras_option
from robot_control.modes.train_commands import CAMERA_RENAME_SMOLVLA

CHUNK_SIZE = 50
# Ask the server for the next chunk when the queue holds at most this share of a chunk. LeRobot's default is 0.5; with
# the 0.45 s inference of the RTX 4060 laptop (14 steps) that runs the queue dry on 25-action chunks and stalls the
# arm, and 0.7 does not (offline replay, scripts below).
QUEUE_THRESHOLD = 0.7
# Our own client: the overlap of the old and the new chunk is cross-faded instead of LeRobot's fixed 0.3 / 0.7 blend.
CLIENT_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "robot_client_ramp.py"
# Starting noise of SmolVLA's flow matching, as a share of the normal one: 0.3 keeps the shake close to the
# operator's (offline replay, v1 model) without making the model deterministic.
DEFAULT_NOISE_SCALE = 0.3


def validate_noise_scale(value: float) -> float:
    value = float(value)
    if not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError("Le facteur de bruit doit être fini et compris entre 0 et 1.")
    return value


def flow_noise(policy, device, scale: float):
    """Use the policy's native sampler; scale only its initial noise, never its actions."""
    scale = validate_noise_scale(scale)
    if scale == 1:
        return None
    shape = (1, policy.config.chunk_size, policy.config.max_action_dim)
    return policy.model.sample_noise(shape, device) * scale


def ramp_merge(queued: dict, incoming: dict, latest: int) -> dict:
    """The queue after a new chunk arrived: `queued` and `incoming` map an action's step number to the action.

    Actions already played (step <= latest) are dropped. Where both chunks have an action for a step, the weight of
    the new one grows linearly from just above 0 to just below 1 over the overlap, so the arm leaves the old chunk
    without a jump (LeRobot's own blend keeps 0.7 of the new chunk from the first step and jumps there)."""
    overlap = sorted(step for step in incoming if step > latest and step in queued)
    merged = {}
    for step in sorted(incoming):
        if step <= latest:
            continue
        if step in queued:
            weight = (overlap.index(step) + 1) / (len(overlap) + 1)
            merged[step] = (1 - weight) * queued[step] + weight * incoming[step]
        else:
            merged[step] = incoming[step]
    return merged


def install_ramp_blend(client_class) -> None:
    """Make a LeRobot `RobotClient` merge new chunks with `ramp_merge`."""
    from queue import Queue

    from lerobot.async_inference.helpers import TimedAction

    def aggregate(self, incoming_actions, aggregate_fn=None):
        with self.action_queue_lock:
            queued = {a.get_timestep(): a.get_action() for a in list(self.action_queue.queue)}
        with self.latest_action_lock:
            latest = self.latest_action
        stamps = {a.get_timestep(): a.get_timestamp() for a in incoming_actions}
        merged = ramp_merge(queued, {a.get_timestep(): a.get_action() for a in incoming_actions}, latest)
        fresh = Queue()
        for step in sorted(merged):
            fresh.put(TimedAction(timestamp=stamps[step], timestep=step, action=merged[step]))
        with self.action_queue_lock:
            self.action_queue = fresh

    client_class._aggregate_action_queues = aggregate


def scale_flow_noise(modeling_module, scale: float) -> None:
    """Multiply the random start of SmolVLA's flow matching by `scale` (below 1 = less randomness).
    The model was trained with standard noise: use it for tests, and check on the arm."""
    if scale == 1.0:
        return
    original = modeling_module.sample_noise
    modeling_module.sample_noise = lambda shape, device: original(shape, device) * scale


def server_command(python: str, launcher: str, host: str = "localhost", port: int = 8080, fps: int = 30) -> list[str]:
    return [python, launcher, f"--host={host}", f"--port={port}", f"--fps={fps}"]


def client_command(
    policy_repo: str,
    follower_port: str,
    follower_id: str,
    cameras: dict[str, int],
    camera_backend: str | None,
    device: str,
    task: str,
    port: int,
    host: str = "localhost",
    fps: int = 30,
) -> list[str]:
    # The async client has no rename map: the cameras carry the names the model was trained with.
    model_names = {
        view: CAMERA_RENAME_SMOLVLA.get(f"observation.images.{view}", f"observation.images.{view}").removeprefix("observation.images.")
        for view in cameras
    }
    named = {model_names[view]: index for view, index in cameras.items()}
    return [
        "--robot.type=so101_follower",
        f"--robot.port={follower_port}",
        f"--robot.id={follower_id}",
        f"--robot.cameras={cameras_option(named, backend=camera_backend, fourcc='MJPG' if camera_backend else None)}",
        f"--task={task}",
        "--policy_type=smolvla",
        f"--pretrained_name_or_path={policy_repo}",
        f"--policy_device={device}",
        f"--server_address={host}:{port}",
        f"--actions_per_chunk={CHUNK_SIZE}",
        f"--chunk_size_threshold={QUEUE_THRESHOLD}",
        f"--fps={fps}",
    ]


def wait_for_port(host: str, port: int, timeout_s: float = 90.0) -> bool:
    """The policy server needs several seconds to load the model: wait until it accepts connections."""
    import socket
    import time

    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return True
        except OSError:
            time.sleep(0.3)
    return False


def run_async(server: list[str], client: list[str], python: str, port: int, noise_scale: float = DEFAULT_NOISE_SCALE) -> int:
    """Start the policy server, run the robot client in front (Ctrl+C stops it), then stop the server."""
    import os
    import subprocess

    env = dict(os.environ, SO101_NOISE_SCALE=str(noise_scale))
    process = subprocess.Popen(server, env=env)
    try:
        print("Chargement du modèle dans le serveur (quelques secondes)...")
        if not wait_for_port("localhost", port):
            print("Le serveur ne répond pas : regardez ses messages ci-dessus (grpcio installé ? voir pyproject.toml).")
            return 1
        return subprocess.call([python, str(CLIENT_SCRIPT), *client])
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
