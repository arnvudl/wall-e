r"""Diagnose a SmolVLA checkpoint on recorded episodes, without the arm.

For a few frames of a dataset (use the held-out test set, never training episodes) it asks the model for
several action chunks from the same images with different random starts and prints, in motor units:
  erreur     mean distance to the operator's real chunk;
  dispersion how much the chunks differ between random starts (the "hasard" of the flow matching);
  rugosite   how rough one chunk is (mean absolute second difference over time);
  saut       the gap between the end of a chunk and the start of the next one, in normal steps
             (synchronous mode plays 50 actions then switches: well above 1 = the arm jerks there).
`--noise-scale 0.5` divides the starting noise to see what it changes (the lever Codex used).

Usage (PowerShell, from the repo):
  .venv\Scripts\python.exe scripts\diagnose_model.py <model repo or folder> <dataset folder> [--frames 6]
      [--draws 6] [--noise-scale 1.0] [--rename '{"observation.images.a": "observation.images.b"}']
The arm is not used. A low error here does not guarantee success on the arm: it says where to look.
"""
import argparse
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import torch  # noqa: E402

from robot_control.modes.diagnose import boundary_jump, chunk_metrics  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model")
    parser.add_argument("dataset", help="folder of a local LeRobot dataset (e.g. ...\\helmo-ia\\so101_formes_v1_test)")
    parser.add_argument("--frames", type=int, default=6)
    parser.add_argument("--draws", type=int, default=6)
    parser.add_argument("--noise-scale", type=float, default=1.0)
    parser.add_argument("--rename", default="", help="JSON dataset key -> model key, when the camera names differ")
    parser.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    args = parser.parse_args()
    rename = json.loads(args.rename) if args.rename else {}

    from lerobot.datasets import LeRobotDataset
    from lerobot.policies.factory import make_pre_post_processors
    from lerobot.policies.smolvla.configuration_smolvla import SmolVLAConfig
    from lerobot.policies.smolvla.modeling_smolvla import SmolVLAPolicy

    cfg = SmolVLAConfig.from_pretrained(args.model)
    cfg.device = args.device
    policy = SmolVLAPolicy.from_pretrained(args.model, config=cfg).eval()
    pre, post = make_pre_post_processors(
        policy.config, pretrained_path=args.model, preprocessor_overrides={"device_processor": {"device": args.device}}
    )
    chunk = policy.config.chunk_size
    root = Path(args.dataset)
    probe = LeRobotDataset(f"helmo-ia/{root.name}", root=root)
    fps = probe.meta.fps
    dataset = LeRobotDataset(
        f"helmo-ia/{root.name}", root=root, delta_timestamps={"action": [i / fps for i in range(chunk)]}
    )
    total = len(dataset)
    print(f"{args.model} | {root.name}: {dataset.meta.total_episodes} épisodes, {total} images | "
          f"chunk {chunk}, flow steps {policy.config.num_steps}, bruit x{args.noise_scale}", flush=True)

    def predict(index: int, noise_scale: float):
        item = dataset[index]
        obs = {rename.get(k, k): v.unsqueeze(0) for k, v in item.items() if k.startswith("observation.")}
        obs["task"] = [item["task"]]
        batch = pre(obs)
        noise = None
        if noise_scale != 1.0:
            shape = (1, chunk, policy.config.max_action_dim)
            noise = policy.model.sample_noise(shape, args.device) * noise_scale
        policy.reset()
        with torch.no_grad():
            actions = policy.predict_action_chunk(batch, noise=noise)
        return post(actions)[0].float().cpu().numpy(), item["action"].numpy()

    # Frames spread over the whole dataset, far enough from the end to have a next chunk.
    step = max(1, (total - 2 * chunk) // max(1, args.frames))
    indexes = [i * step for i in range(args.frames)]
    rows = []
    for index in indexes:
        draws, truth = [], None
        for _ in range(args.draws):
            predicted, truth = predict(index, args.noise_scale)
            draws.append(predicted[:, : truth.shape[1]])
        metrics = chunk_metrics(draws, truth)
        following, _ = predict(min(index + chunk, total - 1), args.noise_scale)
        metrics["saut"] = boundary_jump(draws[0], following[:, : truth.shape[1]])
        rows.append(metrics)
        print(f"  image {index:6d} : erreur {metrics['error']:6.2f}  dispersion {metrics['spread']:6.2f}  "
              f"rugosite {metrics['roughness']:6.3f}  saut {metrics['saut']:5.1f}", flush=True)
    mean = {key: statistics.mean(row[key] for row in rows) for key in rows[0]}
    print(f"MOYENNE        : erreur {mean['error']:6.2f}  dispersion {mean['spread']:6.2f}  "
          f"rugosite {mean['roughness']:6.3f}  saut {mean['saut']:5.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
