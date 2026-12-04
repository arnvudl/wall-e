"""The `cameras` and `record` modes: find webcams, then record demonstrations
(camera images + follower state + leader action) with LeRobot's `lerobot-record`.

`lerobot-record` already synchronises all cameras in a single loop, so we only
build its command line (remembered ports, named cameras) and run it.

Not exercised against real hardware yet — see docs/archive/v1.md.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

from robot_control import config
from robot_control.hardware.cameras import FOURCC

DATASET_ORG = "helmo-ia"
PREVIEW_DIR = Path("outputs") / "cameras"
MAX_CAMERA_INDEX = 6


def cameras_option(
    cameras: dict[str, int],
    width: int = config.CAMERA_WIDTH,
    height: int = config.CAMERA_HEIGHT,
    fps: int = 30,
    backend: str | None = None,
    fourcc: str | None = None,
) -> str:
    extra = (f", backend: {backend}" if backend else "") + (f", fourcc: {fourcc}" if fourcc else "")
    entries = ", ".join(
        f"{name}: {{type: opencv, index_or_path: {index}, width: {width}, height: {height}, fps: {fps}{extra}}}"
        for name, index in cameras.items()
    )
    return f"{{ {entries} }}"


def build_record_command(
    follower_port: str,
    leader_port: str,
    follower_id: str,
    leader_id: str,
    cameras: dict[str, int],
    dataset_name: str,
    task: str,
    num_episodes: int,
    episode_time_s: int = 25,
    reset_time_s: int = 15,
    resume: bool = False,
    camera_backend: str | None = None,
) -> list[str]:
    command = [
        "--robot.type=so101_follower",
        f"--robot.port={follower_port}",
        f"--robot.id={follower_id}",
        f"--robot.cameras={cameras_option(cameras, backend=camera_backend, fourcc=FOURCC if camera_backend else None)}",
        "--teleop.type=so101_leader",
        f"--teleop.port={leader_port}",
        f"--teleop.id={leader_id}",
        "--display_data=true",
        f"--dataset.repo_id={DATASET_ORG}/so101_{dataset_name}",
        f"--dataset.single_task={task}",
        f"--dataset.num_episodes={num_episodes}",
        f"--dataset.episode_time_s={episode_time_s}",
        f"--dataset.reset_time_s={reset_time_s}",
        "--dataset.push_to_hub=false",
    ]
    if resume:
        command.append("--resume=true")
    return command


def _lerobot_executable(name: str) -> str:
    beside_python = Path(sys.executable).parent / name
    for candidate in (beside_python, beside_python.with_suffix(".exe")):
        if candidate.exists():
            return str(candidate)
    return shutil.which(name) or name


def run_lerobot(tool: str, arguments: list[str]) -> int:
    return subprocess.call([_lerobot_executable(tool), *arguments])


def run_record(command: list[str]) -> int:
    print("Enregistrement : →/n = épisode suivant, ←/r = refaire, Échap/q = arrêter et sauvegarder.")
    return run_lerobot("lerobot-record", command)


def run_visualize(dataset_name: str, episode: int = 0) -> int:
    return run_lerobot(
        "lerobot-dataset-viz",
        [f"--repo-id={DATASET_ORG}/so101_{dataset_name}", f"--episode-index={episode}"],
    )


def run_cameras() -> int:
    """Probe camera indexes, print resolution and save one preview image each."""
    import cv2

    from robot_control.hardware.cameras import open_camera

    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    print("Recherche des caméras (quelques secondes)...")
    found = 0
    for index in range(MAX_CAMERA_INDEX + 1):
        capture = open_camera(index)
        ok, frame = capture.read() if capture.isOpened() else (False, None)
        capture.release()
        if not ok:
            continue
        found += 1
        path = PREVIEW_DIR / f"camera_{index}.jpg"
        cv2.imwrite(str(path), frame)
        height, width = frame.shape[:2]
        print(f"  index {index} : {width}x{height} -> image de contrôle : {path}")
    if not found:
        print("Aucune caméra détectée : vérifiez les câbles USB.")
        return 1
    print(
        f"{found} caméra(s). Ouvrez les images pour savoir quel index est quelle vue "
        "(la webcam du portable compte aussi). Les index peuvent changer après un rebranchement."
    )
    return 0


# Camera names become dataset keys (observation.images.<name>): a trained model
# expects the same names, so keep them stable once recording has started.
VIEW_NAMES = {
    # v2 setup (19 Oct). v1 datasets and models used globale / gauche / droite.
    "dessus": "vue de dessus, tout le tapis et les 4 marqueurs",
    "pc": "caméra posée près du PC : c'est elle qu'on bouge un peu tous les 10 épisodes, exprès",
    "paysage": "vue basse FIXE sur la zone d'alimentation (avec la boîte), on n'y touche pas",
}


def run_cameras_setup(config_path: Path, input_fn=input) -> int:
    """Detect cameras, then ask which index is which view and remember it."""
    from robot_control.hardware.camera_store import save_cameras

    if run_cameras() != 0:
        return 1
    print("\nOuvrez les images de contrôle, puis indiquez l'index de chaque vue (vide = pas de caméra pour cette vue).")
    cameras: dict[str, int] = {}
    for view, description in VIEW_NAMES.items():
        answer = input_fn(f"Index de la vue '{view}' ({description}) : ").strip()
        if answer.isdigit():
            cameras[view] = int(answer)
    if not cameras:
        print("Aucune vue configurée.")
        return 1
    save_cameras(config_path, cameras)
    print(f"Caméras mémorisées : {cameras}")
    return 0
