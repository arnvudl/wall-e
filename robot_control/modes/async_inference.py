"""Asynchronous inference for SmolVLA: a policy server computes the next action chunk while the arm still
plays the current one, and the client fuses the overlap of the two chunks (LeRobot `async_inference`).

Why: in synchronous mode (`lerobot-rollout`) the arm plays a whole 50-action chunk, stops about a second
to compute the next one, then jumps to it. Measured offline with `scripts/diagnose_model.py` (v1 model):
the gap between two chunks stays 6 to 10 normal steps whatever the random start, so it is not the
"hasard". The SmolVLA paper and blog report async inference finishing tasks about 30 % faster.

Command building is pure and unit-tested; running it needs the arm (not tried on it yet) and the
`grpcio` package (`pip install "lerobot[async]"`, see pyproject.toml).
"""

from __future__ import annotations

from robot_control.modes.record import cameras_option
from robot_control.modes.train_commands import CAMERA_RENAME_SMOLVLA

CHUNK_SIZE = 50
# Ask the server for the next chunk when the queue holds at most this share of a chunk (LeRobot default).
QUEUE_THRESHOLD = 0.5
# Fuse the overlap of two chunks as 0.3 * old + 0.7 * new (smoother than "latest_only").
AGGREGATE = "weighted_average"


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
        f"--aggregate_fn_name={AGGREGATE}",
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


def run_async(server: list[str], client: list[str], python: str, port: int, noise_scale: float = 1.0) -> int:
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
        return subprocess.call([python, "-m", "lerobot.async_inference.robot_client", *client])
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
