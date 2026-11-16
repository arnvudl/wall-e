r"""How close do the simulated pictures look to the real ones, for a model? Compares the visual features (the SigLIP encoder of
SmolVLA) of a real frame and of its simulated twin (same joint values, same piece position), for the plain simulation and
for the simulation drawn over the real background plates. 1.0 = identical features; for scale it also prints how similar two
real frames of the same episode, a few frames apart, are.

Usage (PowerShell, from the repo; needs MuJoCo, exported episodes, built plates, and a cached SmolVLA, e.g. Wall-E-Romo/smolvla_formes_v1):
  .venv\Scripts\python.exe scripts\measure_realism.py [--model Wall-E-Romo/smolvla_formes_v1]
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from robot_control.twin.sim import PLATES_DIR, TwinSim  # noqa: E402

DATA = Path(__file__).resolve().parents[1] / "robot_control_data" / "twin_web"


def main() -> int:
    import torch
    from lerobot.policies.smolvla.configuration_smolvla import SmolVLAConfig
    from lerobot.policies.smolvla.modeling_smolvla import SmolVLAPolicy
    from lerobot.policies.smolvla.modeling_smolvla import resize_with_pad

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", default="Wall-E-Romo/smolvla_formes_v1")
    args = parser.parse_args()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    config = SmolVLAConfig.from_pretrained(args.model)
    config.device = device
    policy = SmolVLAPolicy.from_pretrained(args.model, config=config).eval()

    def features(image_bgr: np.ndarray) -> np.ndarray:
        rgb = torch.from_numpy(np.ascontiguousarray(image_bgr[:, :, ::-1])).permute(2, 0, 1).float().div(255)[None].to(device)
        side = policy.config.resize_imgs_with_padding
        tensor = resize_with_pad(rgb, side[1], side[0], pad_value=0) * 2.0 - 1.0
        with torch.no_grad():
            tokens = policy.model.vlm_with_expert.embed_image(tensor)[0].float()
        return torch.nn.functional.normalize(tokens.mean(0), dim=0).cpu().numpy()

    sim = TwinSim(plates_dir=PLATES_DIR)
    scores = {"plain": {}, "plates": {}, "real/real": {}}
    for folder in sorted(p for p in DATA.glob("*") if (p / "meta.json").is_file() and not p.name.startswith("SIM_")):
        meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
        for frame in range(12, meta["frames"] - 4, 12):
            sim.set_state(meta["state"][frame])
            piece = meta["piece"]
            if piece["pick"] is not None and piece["release"] is not None and piece["pick"] <= frame <= piece["release"]:
                tip = sim.tool_point()
                sim.place_piece(piece["shape"], tip[:2], max(0.0, tip[2] - 0.0067))
            else:
                sim.place_piece(piece["shape"], piece["end"] if piece["release"] is not None and frame > piece["release"] and piece["end"] else piece["start"] or (0, 0), 0.0)
            plain, plated = sim.render(plates=False), sim.render(plates=True)
            for name in ("dessus", "paysage"):          # the PC camera is not at the pose of the plate in every episode
                real = cv2.imread(str(folder / meta["files"][name][frame]))
                nxt = cv2.imread(str(folder / meta["files"][name][frame + 4]))
                f_real = features(real)
                scores["plain"].setdefault(name, []).append(float(f_real @ features(plain[name])))
                scores["plates"].setdefault(name, []).append(float(f_real @ features(plated[name])))
                scores["real/real"].setdefault(name, []).append(float(f_real @ features(nxt)))
    print("similarité des représentations visuelles (1 = identiques)")
    for name in ("dessus", "paysage"):
        print(f"  {name:8s}: simulation seule {np.mean(scores['plain'][name]):.3f}   avec fonds réels {np.mean(scores['plates'][name]):.3f}   "
              f"deux vraies images voisines {np.mean(scores['real/real'][name]):.3f}   ({len(scores['plain'][name])} images)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
