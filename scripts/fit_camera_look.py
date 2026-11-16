r"""Measure how each real camera renders the arm, so that the simulated arm looks the same: a colour gain and a blur.

For frames of the exported episodes the simulator draws the arm at the real joint values; inside the arm's silhouette the
mean colour of the simulation is compared with the real one (gain), and the sharpness of the edges is matched with a Gaussian
blur. Writes calibration/twin/look.json. Needs MuJoCo, the SO-101 model, exported episodes.

Usage (PowerShell, from the repo):  .venv\Scripts\python.exe scripts\fit_camera_look.py
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from robot_control.twin.look import Look, fit_gain, save_looks  # noqa: E402
from robot_control.twin.sim import PLATES_DIR, TwinSim  # noqa: E402

PROJECT = Path(__file__).resolve().parents[1]
DATA = PROJECT / "robot_control_data" / "twin_web"
OUTPUT = PROJECT / "calibration" / "twin" / "look.json"
CAMERAS = ("dessus", "paysage")   # the PC camera moves from one series to the next: it takes the look of the low camera
SIGMAS = (0.0, 0.5, 0.8, 1.2, 1.6, 2.0)


def edge_gradient(image: np.ndarray, mask: np.ndarray) -> float:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float32)
    gradient = np.hypot(cv2.Sobel(gray, cv2.CV_32F, 1, 0), cv2.Sobel(gray, cv2.CV_32F, 0, 1))
    ring = (cv2.dilate(mask.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0) & ~(cv2.erode(mask.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0)
    return float(gradient[ring].mean())


def main() -> int:
    episodes = sorted(p for p in DATA.glob("*") if (p / "meta.json").is_file() and not p.name.startswith("SIM_"))
    if not episodes:
        print("Aucun épisode exporté : lancez scripts/export_twin_episode.py d'abord.")
        return 1
    sim = TwinSim(plates_dir=None)
    stats = {name: {"real": [], "sim": [], "edge_real": [], "edge_sim": {s: [] for s in SIGMAS}} for name in CAMERAS}
    for folder in episodes:
        meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
        for frame in range(10, meta["frames"], 9):
            sim.set_state(meta["state"][frame])
            sim.place_piece(meta["piece"]["shape"] if meta.get("piece") else "circle", (0, 0), -5)      # the arm alone
            masks, drawn = sim.moving_masks(), sim.render(plates=False)
            for name in CAMERAS:
                mask = masks[name]
                inside = cv2.erode(mask.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
                if inside.sum() < 400:
                    continue
                real = cv2.imread(str(folder / meta["files"][name][frame]))
                stats[name]["real"].append(real[inside].mean(0))
                stats[name]["sim"].append(drawn[name][inside].mean(0))
                stats[name]["edge_real"].append(edge_gradient(real, mask))
                for sigma in SIGMAS:
                    stats[name]["edge_sim"][sigma].append(edge_gradient(Look(blur_sigma=sigma).apply(drawn[name]), mask))
    looks = {}
    for name, s in stats.items():
        gain = fit_gain(np.mean(s["real"], 0), np.mean(s["sim"], 0))
        target = np.mean(s["edge_real"])
        sigma = min(SIGMAS, key=lambda v: abs(np.mean(s["edge_sim"][v]) - target))
        looks[name] = Look(gain=tuple(float(g) for g in gain), blur_sigma=sigma)
        print(f"{name:8s}: {len(s['real'])} images ; gain BVR {np.round(gain, 3).tolist()} ; flou {sigma} px "
              f"(gradient des bords : réel {target:.0f}, simulé {np.mean(s['edge_sim'][0.0]):.0f} -> {np.mean(s['edge_sim'][sigma]):.0f})")
    looks["pc"] = looks["paysage"]
    save_looks(OUTPUT, looks)
    print("écrit :", OUTPUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
