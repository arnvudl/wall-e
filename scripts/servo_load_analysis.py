r"""Does the follower's tracking error (order - measure) grow with the arm's extension? Fits it against the gravity torque.

Reads the real recordings (helmo-ia datasets), keeps the frames where the arm is nearly still (|velocity| small), so the
gap order - state is the steady-state error of the servo's P loop, and regresses it on the gravity torque proxy of each
joint (cosine of the cumulative link angle), for the shoulder and the elbow.
Usage: .venv\Scripts\python.exe -I scripts\servo_load_analysis.py [datasets...]
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path.home() / ".cache" / "huggingface" / "lerobot" / "helmo-ia"
DEFAULT = ["CERCLE_V2", "HEX_V2", "STAR_V2", "TRIANGLE_V2"]


def load(name):
    frames = [pd.read_parquet(p) for p in sorted((ROOT / f"so101_{name}" / "data").rglob("*.parquet"))]
    df = pd.concat(frames, ignore_index=True)
    return (np.stack(df["observation.state"].map(np.asarray)), np.stack(df["action"].map(np.asarray)),
            df["episode_index"].to_numpy())


def gravity_features(state):
    """Torque proxies (deg inputs): lift about the shoulder, elbow about the elbow, assuming 0 deg lift = arm vertical."""
    lift, elbow = np.radians(state[:, 1]), np.radians(state[:, 2])
    return np.cos(lift) , np.cos(lift + elbow)


def main():
    names = sys.argv[1:] or DEFAULT
    S, A, E = zip(*[load(n) for n in names])
    S, A, E = np.concatenate(S), np.concatenate(A), np.concatenate(E)
    vel = np.vstack([np.zeros((1, 6)), np.diff(S, axis=0)])
    still = (np.abs(vel[:, :4]).max(axis=1) < 0.15) & (np.abs(A[:, :4] - S[:, :4]).max(axis=1) < 8)
    print(f"{len(S)} frames, {still.sum()} nearly still")
    err = (A - S)[still]
    st = S[still]
    # reach proxy: forward-kinematics horizontal reach of the SO-101 (link 0.1159 / 0.1350 m), planar, lift from vertical
    l1, l2 = 0.1159, 0.1350
    lift, elbow = np.radians(st[:, 1]), np.radians(st[:, 2])
    reach = l1 * np.sin(lift) + l2 * np.sin(lift + elbow)
    for j, joint in enumerate(["pan", "lift", "elbow", "wflex"]):
        c, g1 = np.polyfit(reach, err[:, j], 1)[::-1], None
        r = np.corrcoef(reach, err[:, j])[0, 1]
        bins = np.quantile(reach, [0, .25, .5, .75, 1])
        means = [err[(reach >= lo) & (reach <= hi), j].mean() for lo, hi in zip(bins[:-1], bins[1:])]
        print(f"{joint:6s} corr(err, reach)={r:+.2f}  mean err by reach quartile: " + " ".join(f"{m:+.2f}" for m in means))
    print("reach quartile edges (m):", np.round(np.quantile(reach, [0, .25, .5, .75, 1]), 3))


if __name__ == "__main__":
    main()
