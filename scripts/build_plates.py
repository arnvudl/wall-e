r"""Build the real background plates of the three cameras from exported episodes (see robot_control/twin/plates.py).

For every frame of the episodes, the simulator is put in the same state as the real arm and tells which pixels the arm and
the piece cover; the plate of a camera is the median colour of each pixel over the frames where it is not covered: a photo of
the empty cell. The simulator then draws only the arm and the piece over it.

Usage (PowerShell, from the repo; needs MuJoCo, the SO-101 model and exported episodes, see scripts/export_twin_episode.py):
  .venv\Scripts\python.exe scripts\build_plates.py
Writes robot_control_data/twin_plates/ (ignored by Git: regenerate it with this script).
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from robot_control.twin.camera import Camera  # noqa: E402
from robot_control.twin.plates import build_plate  # noqa: E402
from robot_control.twin.sim import CAMERA_NAMES, CAMERAS_FILE, PLATES_DIR, TwinSim  # noqa: E402
from robot_control.twin.store import load_twin_cameras  # noqa: E402

DATA = Path(__file__).resolve().parents[1] / "robot_control_data" / "twin_web"


def piece_position(meta: dict, frame: int, sim: TwinSim) -> tuple[tuple[float, float], float]:
    """Where the piece is at that frame of an exported episode: at its start, held at the tip of the gripper, or at its end."""
    piece = meta["piece"]
    tip = sim.tool_point()
    if piece["pick"] is not None and piece["release"] is not None and piece["pick"] <= frame <= piece["release"]:
        return (tip[0], tip[1]), max(0.0, tip[2] - 0.0067)
    if piece["release"] is not None and frame > piece["release"]:
        return tuple(piece["end"] or (tip[0], tip[1])), 0.0
    return tuple(piece["start"] or (tip[0], tip[1])), 0.0


def main() -> int:
    twin = load_twin_cameras(CAMERAS_FILE)
    episodes = sorted(p for p in DATA.glob("*") if (p / "meta.json").is_file() and not p.name.startswith("SIM_"))
    if not episodes:
        print("Aucun épisode exporté : lancez scripts/export_twin_episode.py d'abord.")
        return 1
    sim = TwinSim(plates_dir=None)
    nominal = twin.cameras["pc"]
    samples = {name: [] for name in CAMERA_NAMES}
    pc_samples: list[tuple[float, Camera, list]] = []   # (distance of this episode's PC camera to the nominal one, camera, samples)
    for folder in episodes:
        meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
        if not meta.get("piece"):
            continue
        try:
            camera = twin.moved_camera(meta["dataset"], meta["episode"])
        except KeyError:                       # no marker was found for that dataset's PC camera: use the nominal pose
            camera = nominal
        sim.set_camera("pc", camera)
        episode_pc = []
        for frame in range(meta["frames"]):
            sim.set_state(meta["state"][frame])
            xy, z = piece_position(meta, frame, sim)
            sim.place_piece(meta["piece"]["shape"], xy, z)
            masks = sim.moving_masks()
            for name in CAMERA_NAMES:
                image = cv2.imread(str(folder / meta["files"][name][frame]))
                (episode_pc if name == "pc" else samples[name]).append((image, masks[name]))
        pc_samples.append((float(np.linalg.norm(np.asarray(camera.centre) - nominal.centre)), camera, episode_pc))
        print(f"{folder.name} : {meta['frames']} images")
    # the PC camera is moved on purpose from one series to the next: the plate comes from the episode closest to the nominal pose
    _, pc_camera, pc_images = min(pc_samples, key=lambda item: item[0])
    samples["pc"] = pc_images
    PLATES_DIR.mkdir(parents=True, exist_ok=True)
    for name, pairs in samples.items():
        plate, known = build_plate(pairs, min_samples=8, grow_px=8)
        cv2.imwrite(str(PLATES_DIR / f"{name}.png"), plate)
        cv2.imwrite(str(PLATES_DIR / f"{name}_known.png"), known.astype(np.uint8) * 255)
        print(f"{name:8s}: {len(pairs)} images, {100 * known.mean():.1f} % des pixels connus")
    (PLATES_DIR / "pc_camera.json").write_text(json.dumps(pc_camera.to_dict()), encoding="utf-8")
    print("écrit :", PLATES_DIR)
    return 0


if __name__ == "__main__":
    sys.exit(main())
