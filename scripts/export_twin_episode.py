r"""Export recorded episodes for the twin viewer: joint values and the three camera frames (JPEG), read-only.

Usage (PowerShell, from the repo):
  .venv\Scripts\python.exe scripts\export_twin_episode.py CERCLE_V2 0 10 20 [--every 2]
Writes robot_control_data/twin_web/<DATASET>_ep<N>/ (ignored by Git). The camera names are the final ones: the 19 October
recordings carry "pc" and "paysage" swapped, which is fixed here as in `so101 prepare`. The recordings are not modified.
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from robot_control.modes.prepare import needs_camera_swap  # noqa: E402
from robot_control.twin.export import build_meta, frame_name, piece_info, subsample  # noqa: E402
from robot_control.twin.grasps import DATASET_PIECES, PIECE_CENTRE_Z, grasp_frames, piece_position  # noqa: E402
from robot_control.twin.store import load_twin_cameras  # noqa: E402

ROOT = Path.home() / ".cache" / "huggingface" / "lerobot" / "helmo-ia"
OUTPUT = Path(__file__).resolve().parents[1] / "robot_control_data" / "twin_web"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("dataset", help="e.g. CERCLE_V2")
    parser.add_argument("episodes", type=int, nargs="+")
    parser.add_argument("--every", type=int, default=2, help="keep one frame out of N")
    args = parser.parse_args()

    from lerobot.datasets import LeRobotDataset

    dataset = LeRobotDataset(f"helmo-ia/so101_{args.dataset}", root=ROOT / f"so101_{args.dataset}")
    episodes = np.array(dataset.hf_dataset["episode_index"])
    swap = needs_camera_swap(args.dataset)
    top = load_twin_cameras(OUTPUT.parent.parent / "calibration" / "twin" / "cameras.json").cameras["dessus"]
    shape, colour = DATASET_PIECES.get(args.dataset, (None, None))
    for episode in args.episodes:
        indices = np.where(episodes == episode)[0]
        if len(indices) == 0:
            print(f"épisode {episode} absent de {args.dataset}")
            continue
        folder = OUTPUT / f"{args.dataset}_ep{episode:03d}"
        folder.mkdir(parents=True, exist_ok=True)
        rows = dataset.hf_dataset.select(indices.tolist())
        states = np.stack([np.asarray(v, float) for v in rows["observation.state"]])
        actions = np.stack([np.asarray(v, float) for v in rows["action"]])
        cameras = []
        for position, local in enumerate(subsample(len(indices), args.every)):
            item = dataset[int(indices[local])]
            for key, tensor in item.items():
                if not key.startswith("observation.images."):
                    continue
                name = key.rsplit(".", 1)[-1]
                if swap and name in ("pc", "paysage"):
                    name = "paysage" if name == "pc" else "pc"
                if name not in cameras:
                    cameras.append(name)
                image = (tensor.permute(1, 2, 0).numpy() * 255).round().astype(np.uint8)[:, :, ::-1]
                cv2.imwrite(str(folder / frame_name(name, position)), image, [cv2.IMWRITE_JPEG_QUALITY, 88])
        piece = None
        if colour is not None:
            def top_image(local):
                tensor = dataset[int(indices[local])]["observation.images.dessus"]
                return (tensor.permute(1, 2, 0).numpy() * 255).astype(np.uint8)[:, :, ::-1].copy()

            frames = grasp_frames(states, actions)
            piece = piece_info(shape, piece_position(top_image(0), top, colour, PIECE_CENTRE_Z),
                               piece_position(top_image(len(indices) - 1), top, colour, PIECE_CENTRE_Z),
                               None if frames is None else frames[0], None if frames is None else frames[1], args.every)
        meta = build_meta(args.dataset, episode, dataset.meta.fps, args.every, states, actions, sorted(cameras), piece)
        (folder / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
        print(f"{folder.name} : {meta['frames']} images x {len(cameras)} caméras")
    return 0


if __name__ == "__main__":
    sys.exit(main())
