r"""Rank the checkpoints of a training on our own test set (episodes no training ever saw), where the GPU and the
network are: on the Runpod pod, after the training. Needs only LeRobot (stand-alone: the repository is not on the pod).

For each model repo (the checkpoints <job>_step<N> on Hugging Face, plus the final <job>):
  - the training loss on the test set, with the same noise and flow times for every checkpoint (comparable numbers);
  - the open-loop error of the actions: the chunk each checkpoint predicts at sampled frames against the operator's
    orders, mean absolute error in degrees per joint, over the first 15 steps (half a second) and the whole chunk;
  - the base angle (shoulder_pan) error, the joint that tells two neighbouring pieces apart.
Results: a table on screen and eval_<job>.json, also sent to the private repo <job>_journal.

Usage on the pod (after `hf auth login`):
  python eval_checkpoints.py Wall-E-Romo/smolvla_formes_v2_cible_reg --test Wall-E-Romo/so101_formes_v2_cible_test
        [--also Wall-E-Romo/smolvla_formes_v2_cible_step2190 ...] [--every 15] [--batch 16]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

RENAME = {"observation.images.dessus": "observation.images.camera1", "observation.images.pc": "observation.images.camera2",
          "observation.images.paysage": "observation.images.camera3"}
JOINTS = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"]


def checkpoints_of(base: str) -> list[str]:
    from huggingface_hub import HfApi

    org, job = base.split("/")
    found = [m.id for m in HfApi().list_models(author=org) if re.fullmatch(rf"{re.escape(job)}_step\d+", m.id.split("/")[-1])]
    found.sort(key=lambda r: int(r.rsplit("step", 1)[1]))
    return found + [base]


def evaluate(repo: str, test_repo: str, every: int, batch_size: int, device: str) -> dict:
    import numpy as np
    import torch
    from lerobot.configs.policies import PreTrainedConfig
    from lerobot.datasets import LeRobotDataset, LeRobotDatasetMetadata
    from lerobot.datasets.factory import resolve_delta_timestamps
    from lerobot.policies.factory import make_policy, make_pre_post_processors

    meta = LeRobotDatasetMetadata(test_repo)
    config = PreTrainedConfig.from_pretrained(repo)
    config.pretrained_path = repo
    config.device = device
    dataset = LeRobotDataset(test_repo, delta_timestamps=resolve_delta_timestamps(config, meta))
    policy = make_policy(cfg=config, ds_meta=meta, rename_map=RENAME).eval()
    pre, post = make_pre_post_processors(
        policy_cfg=config, pretrained_path=repo,
        preprocessor_overrides={"device_processor": {"device": device}, "rename_observations_processor": {"rename_map": RENAME}})
    indices = list(range(0, len(dataset), every))
    generator = torch.Generator(device=device)
    losses, short, whole = [], [], []
    for start in range(0, len(indices), batch_size):
        items = [dataset[i] for i in indices[start:start + batch_size]]
        raw = torch.utils.data.default_collate(items)
        batch = pre(raw)
        generator.manual_seed(1000 + start)          # same noise and flow times for every checkpoint
        shape = batch["action"].shape
        noise = torch.randn(shape[0], shape[1], policy.config.max_action_dim, generator=generator, device=device)
        time = torch.rand(shape[0], generator=generator, device=device) * 0.999 + 0.001
        with torch.no_grad():
            loss, _ = policy.forward(batch, noise=noise, time=time)
            losses.append(float(loss) * shape[0])
            generator.manual_seed(5000 + start)
            plan_noise = torch.randn(shape[0], policy.config.chunk_size, policy.config.max_action_dim, generator=generator, device=device)
            planned = post(policy.predict_action_chunk(batch, noise=plan_noise)).float().cpu().numpy()[..., :6]
        truth = raw["action"].float().numpy()[..., :6]
        valid = ~raw["action_is_pad"].numpy() if "action_is_pad" in raw else np.ones(truth.shape[:2], bool)
        horizon = min(planned.shape[1], truth.shape[1])
        error = np.abs(planned[:, :horizon] - truth[:, :horizon])
        mask = valid[:, :horizon, None]
        short.append(((error[:, :15] * mask[:, :15]).sum((0, 1)), mask[:, :15].sum()))
        whole.append(((error * mask).sum((0, 1)), mask.sum()))
    mae = lambda parts: (sum(p[0] for p in parts) / max(1, sum(p[1] for p in parts))).tolist()  # noqa: E731
    return {"repo": repo, "frames": len(indices), "test_loss": sum(losses) / len(indices),
            "mae_05s_deg": dict(zip(JOINTS, mae(short))), "mae_chunk_deg": dict(zip(JOINTS, mae(whole)))}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model", help="the final model repo; its _step<N> checkpoints are found on Hugging Face")
    parser.add_argument("--test", required=True)
    parser.add_argument("--also", nargs="*", default=[], help="other models to put in the same table")
    parser.add_argument("--every", type=int, default=15)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--no-steps", action="store_true", help="only the final model (and --also), not its checkpoints")
    args = parser.parse_args()

    repos = ([args.model] if args.no_steps else checkpoints_of(args.model)) + args.also
    results = []
    for repo in repos:
        result = evaluate(repo, args.test, args.every, args.batch, args.device)
        results.append(result)
        print(f"{repo.split('/')[-1]:42s} perte test {result['test_loss']:.4f} | 0,5 s : base {result['mae_05s_deg']['shoulder_pan']:.2f}°, "
              f"épaule {result['mae_05s_deg']['shoulder_lift']:.2f}°, coude {result['mae_05s_deg']['elbow_flex']:.2f}° | "
              f"bloc entier : base {result['mae_chunk_deg']['shoulder_pan']:.2f}°", flush=True)
    job = args.model.split("/")[-1]
    out = Path(f"eval_{job}.json")
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    best = min(results, key=lambda r: r["test_loss"])
    print(f"\nMeilleure perte sur le test : {best['repo']} ({best['test_loss']:.4f}). Résultats : {out}")
    try:
        from huggingface_hub import HfApi

        HfApi().upload_file(path_or_fileobj=str(out), path_in_repo=out.name, repo_id=f"{args.model}_journal", repo_type="model")
        print(f"Envoyé dans {args.model}_journal")
    except Exception as error:   # the table is on screen and in the file anyway
        print(f"(envoi impossible : {error})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
