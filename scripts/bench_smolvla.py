r"""Time one SmolVLA action chunk on this PC: 1 proposal, 8 proposals in one batch, and 2 calls (contrast).

Usage (PowerShell, from the repo):  .venv\Scripts\python.exe scripts/bench_smolvla.py [cuda|cpu] [model repo]
Random images: this measures speed only, not behaviour. The arm is not used."""
import sys
import time

import torch
from lerobot.policies.factory import make_pre_post_processors
from lerobot.policies.smolvla.modeling_smolvla import SmolVLAPolicy

device = sys.argv[1] if len(sys.argv) > 1 else ("cuda" if torch.cuda.is_available() else "cpu")
repo = sys.argv[2] if len(sys.argv) > 2 else "Wall-E-Romo/smolvla_formes_v1"
from lerobot.policies.smolvla.configuration_smolvla import SmolVLAConfig
cfg = SmolVLAConfig.from_pretrained(repo); cfg.device = device
policy = SmolVLAPolicy.from_pretrained(repo, config=cfg).eval()
pre, _ = make_pre_post_processors(policy.config, pretrained_path=repo, preprocessor_overrides={"device_processor": {"device": device}})
print("appareil", device, "| chunk", policy.config.chunk_size, "n_action_steps", policy.config.n_action_steps, "num_steps", policy.config.num_steps, flush=True)


def observation(n):
    obs = {f"observation.images.{v}": torch.rand(n, 3, 480, 640) for v in ("globale", "gauche", "droite")}
    obs["observation.state"] = torch.rand(n, 6)
    obs["task"] = ["Pick the orange circle and place it in the exchange zone"] * n
    return pre(obs)


def timed(n, repeats=3):
    batch = observation(n)
    times = []
    for _ in range(repeats):
        policy.reset()
        t = time.perf_counter()
        with torch.no_grad():
            policy.predict_action_chunk(batch)
        if device == "cuda":
            torch.cuda.synchronize()
        times.append(time.perf_counter() - t)
    return min(times)


timed(1, 1)  # warm-up
one = timed(1)
eight = timed(8, 2)
print(f"1 proposition : {one*1000:.0f} ms", flush=True)
print(f"8 propositions (un lot) : {eight*1000:.0f} ms", flush=True)
print(f"contraste (2 appels) : {2*one*1000:.0f} ms ; 8 propositions + contraste : {2*eight*1000:.0f} ms", flush=True)
print(f"durée du geste couvert par un paquet : {policy.config.n_action_steps/30:.2f} s à 30 images/s", flush=True)
