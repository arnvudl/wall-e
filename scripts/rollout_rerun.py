r"""`lerobot-rollout` (synchronous inference) with every trial written to a Rerun file.

What is kept, per control step: the measured joints, the order sent, the time the step took, the pictures (one step out
of three); per chunk the model computes: the 50 planned orders (as the planned value of each joint and as the planned
path of the gripper tip in 3D) and the time the computation took. That is what the 16 October trials lacked to explain
the jerks and the grabs at nothing.

Usage (the menu does it: so101 test-model, "garder l'essai dans Rerun"):
  .venv\Scripts\python.exe scripts\rollout_rerun.py --rrd robot_control_data\rerun\essais\x.rrd [--viewer] -- <lerobot-rollout arguments>
The arm moves: run it only through `so101 test-model`, after the safety check.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def _postprocessed_rows(engine, queued) -> list:
    """The orders still queued in the policy (normalised), in robot units and in the dataset's order of joints."""
    import torch
    from lerobot.policies.utils import make_robot_action

    rows = []
    for action in queued:
        with torch.inference_mode():
            values = engine._postprocessor(action).squeeze(0).cpu()
        named = make_robot_action(values, engine._dataset_features)
        rows.append([float(named[k]) for k in engine._ordered_action_keys])
    return rows


def install_trace(trace) -> None:
    from lerobot.rollout.inference.sync import SyncInferenceEngine
    from lerobot.utils.constants import ACTION

    from robot_control.rerun_view.live import frame_parts

    original = SyncInferenceEngine.get_action
    counter = {"tick": 0}

    def traced(self, obs_frame):
        queues = getattr(self._policy, "_queues", None) or {}
        computes = ACTION in queues and len(queues[ACTION]) == 0
        start = time.perf_counter()
        action = original(self, obs_frame)
        seconds = time.perf_counter() - start
        if action is None or obs_frame is None:
            return action
        tick = counter["tick"]
        counter["tick"] += 1
        try:
            first = action.numpy().tolist()
            if computes:
                try:
                    planned = [first, *_postprocessed_rows(self, list(queues[ACTION]))]
                except Exception:  # an unusual policy: keep the trial going, log what we have
                    planned = [first]
                trace.chunk(tick, planned, seconds)
            state, images = frame_parts(obs_frame)
            if state is not None:
                trace.tick(tick, state, first, images, seconds)
        except Exception as error:  # the trace must never stop the arm
            print(f"(trace Rerun : {error})")
        return action

    SyncInferenceEngine.get_action = traced


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rrd", required=True, type=Path)
    parser.add_argument("--viewer", action="store_true", help="also show the trial live in the Rerun viewer")
    parser.add_argument("--fps", type=float, default=30.0)
    args, rest = parser.parse_known_args()
    rest = [a for a in rest if a != "--"]

    import rerun as rr

    from robot_control.rerun_view.live import ModelTrace
    from robot_control.rerun_view.recording import APPLICATION

    args.rrd.parent.mkdir(parents=True, exist_ok=True)
    rr.init(APPLICATION, recording_id=args.rrd.stem)
    if args.viewer:
        rr.spawn(connect=False, memory_limit="25%")
        rr.set_sinks(rr.FileSink(str(args.rrd)), rr.GrpcSink())
    else:
        rr.save(str(args.rrd))
    cameras = [a.split("=", 1)[1] for a in rest if a.startswith("--robot.cameras=")]
    names = []
    if cameras:
        import re

        names = re.findall(r"([A-Za-z0-9_]+)\s*:\s*\{", cameras[0])
    trace = ModelTrace(rr.get_global_data_recording(), fps=args.fps, camera_names=names or None)
    policy = [a.split("=", 1)[1] for a in rest if a.startswith("--policy.path=")]
    task = [a.split("=", 1)[1] for a in rest if a.startswith("--task=")]
    rr.send_property("essai", rr.AnyValues(modele=policy[0] if policy else "", consigne=task[0] if task else ""))
    install_trace(trace)

    from lerobot.scripts.lerobot_rollout import main as rollout_main

    sys.argv = ["lerobot-rollout", *[a for a in rest if not a.startswith("--display_data")]]
    try:
        rollout_main()
    finally:
        rr.get_global_data_recording().flush()
        print(f"Essai enregistré pour Rerun : {args.rrd}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
