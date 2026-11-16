r"""Offline replay of LeRobot's asynchronous client with a real SmolVLA model, without the arm.

It plays the client's queue logic tick by tick (30 Hz, measured inference time, a chunk requested when the queue falls
under the threshold, the new chunk merged on the overlap) and prints how smooth the executed action stream is: shake
("hf"), biggest step, steps over 8 degrees, ticks where the arm holds. Observations are the operator's recorded frames,
so this measures the stream, not the task (it is not a closed loop).

Usage (PowerShell, from the repo):
  .venv\Scripts\python.exe scripts\replay_async.py [--model Wall-E-Romo/smolvla_formes_v1] [--dataset so101_CERCLE_1]
      [--episodes 3 40 75]
"""
import argparse
import math
import sys
import time
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("--model", default="Wall-E-Romo/smolvla_formes_v1")
parser.add_argument("--dataset", default="so101_CERCLE_1")
parser.add_argument("--episodes", type=int, nargs="+", default=[3, 40, 75])
args = parser.parse_args()
MODEL = args.model
DS = Path.home() / ".cache" / "huggingface" / "lerobot" / "helmo-ia" / args.dataset
EPISODES = args.episodes
dev = "cuda" if torch.cuda.is_available() else "cpu"
FPS = 30

from lerobot.datasets import LeRobotDataset
from lerobot.policies.factory import make_pre_post_processors
from lerobot.policies.smolvla.configuration_smolvla import SmolVLAConfig
from lerobot.policies.smolvla.modeling_smolvla import SmolVLAPolicy

cfg = SmolVLAConfig.from_pretrained(MODEL); cfg.device = dev
policy = SmolVLAPolicy.from_pretrained(MODEL, config=cfg).eval()
pre, post = make_pre_post_processors(policy.config, pretrained_path=MODEL, preprocessor_overrides={"device_processor": {"device": dev}})
chunk = policy.config.chunk_size
ds = LeRobotDataset(f"helmo-ia/{args.dataset}", root=DS, delta_timestamps={"action": [i / FPS for i in range(chunk)]})
ep = np.array(ds.hf_dataset["episode_index"])

cache, times = {}, []
def predict(frame, noise_scale):
    key = (frame, noise_scale)
    if key not in cache:
        item = ds[frame]
        obs = {k: v.unsqueeze(0) for k, v in item.items() if k.startswith("observation.")}; obs["task"] = [item["task"]]
        g = torch.Generator(device=dev); g.manual_seed(frame * 31 + 7)
        noise = torch.randn((1, chunk, policy.config.max_action_dim), device=dev, generator=g) * noise_scale
        policy.reset(); t0 = time.perf_counter()
        with torch.no_grad(): a = policy.predict_action_chunk(pre(obs), noise=noise)
        torch.cuda.synchronize(); times.append(time.perf_counter() - t0)
        cache[key] = post(a)[0].float().cpu().numpy()[:, :6]
    return cache[key]

# warm-up then measure latency
predict(100, 1.0); times.clear()
for f in (110, 120, 130): predict(f, 0.5)
LAT = float(np.median(times)); print(f"inference time on this GPU: {LAT*1000:.0f} ms (median of 3)", flush=True)
LAT_TICKS = max(1, math.ceil(LAT * FPS))

AGG = {"wavg": lambda old, new, i, n: 0.3 * old + 0.7 * new,
       "ramp": lambda old, new, i, n: (1 - (i + 1) / (n + 1)) * old + ((i + 1) / (n + 1)) * new,
       "latest": lambda old, new, i, n: new}

def simulate(first, last, mode, K, noise, agg="wavg", thr=0.5, latency_ticks=LAT_TICKS):
    """returns executed stream (one action per 30 Hz tick, held when the queue is empty) and the operator actions"""
    queue = {}          # action index -> action
    latest = first - 1  # index of the last executed action
    pending = None      # (arrival tick, obs frame index, chunk)
    out, ticks = [], 0
    while latest < last - K and ticks < 4000:
        ticks += 1
        if pending and ticks >= pending[0]:
            _, frame, acts = pending; pending = None
            overlap = [i for i in range(K) if frame + i > latest and (frame + i) in queue]
            for i in range(K):
                idx = frame + i
                if idx <= latest: continue
                if idx in queue:
                    j = overlap.index(i)
                    queue[idx] = AGG[agg](queue[idx], acts[i], j, len(overlap))
                else:
                    queue[idx] = acts[i]
        ready = (len(queue) == 0) if mode == "sync" else (len(queue) / K <= thr)
        if pending is None and ready:
            frame = max(latest, first)
            pending = (ticks + latency_ticks, frame, predict(frame, noise)[:K])
        if queue:
            idx = min(queue); out.append(queue.pop(idx)); latest = idx
        elif out:
            out.append(out[-1])          # arm holds its last target
    return np.array(out)

def stats(a):
    d = np.abs(np.diff(a, axis=0))
    k = np.ones(5) / 5
    sm = np.stack([np.convolve(a[:, j], k, "same") for j in range(6)], 1)[3:-3]
    hf = float(np.sqrt(((a[3:-3] - sm) ** 2).mean()))
    return dict(hf=hf, p99=float(np.percentile(d.max(1), 99)), mx=float(d.max()), big=int((d.max(1) > 8).sum()),
                hold=int((d.max(1) == 0).sum()), n=len(a))

configs = [
    ("operator (reference)", None),
    ("SYNC  K50 noise1  (v1 test)", dict(mode="sync", K=50, noise=1.0)),
    ("async K50 wavg  noise1 (LeRobot)", dict(mode="async", K=50, noise=1.0, agg="wavg")),
    ("async K50 ramp  noise1", dict(mode="async", K=50, noise=1.0, agg="ramp", thr=0.7)),
    ("async K50 ramp  noise0.3 (ours)", dict(mode="async", K=50, noise=0.3, agg="ramp", thr=0.7)),
    ("async K50 ramp  noise0.1", dict(mode="async", K=50, noise=0.1, agg="ramp", thr=0.7)),
]
print(f"{'config':32s} {'hf':>6} {'p99 step':>9} {'max step':>9} {'steps>8deg':>11} {'hold ticks':>11} {'ticks':>6}")
for name, c in configs:
    rows = []
    for e in EPISODES:
        idx = np.where(ep == e)[0]; first, last = int(idx[0]), int(idx[-1])
        if c is None:
            a = np.stack([ds.hf_dataset[int(i)]["action"] for i in idx]).astype(float)
        else:
            a = simulate(first, last, **c)
        rows.append(stats(a))
    m = {k: np.mean([r[k] for r in rows]) for k in rows[0]}
    print(f"{name:32s} {m['hf']:6.3f} {m['p99']:9.2f} {m['mx']:9.2f} {m['big']:11.1f} {m['hold']:11.1f} {m['n']:6.0f}", flush=True)
