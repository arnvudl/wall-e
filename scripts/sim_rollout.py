r"""Try the arm or a model in the digital twin (MuJoCo), without the real arm.

  replay : plays the recorded orders of real episodes in the simulator and compares with what really happened (a check
           of the simulator: trajectory of the arm, taking the piece, dropping it in the exchange zone).
  model  : lets a SmolVLA model drive the simulated arm from the three simulated cameras (see robot_control/twin/model_policy.py).

Usage (PowerShell, from the repo; needs MuJoCo and the SO-101 model, see CHANGELOG):
  .venv\Scripts\python.exe scripts\sim_rollout.py replay CERCLE_V2 [--episodes 0 10 20 ...] [--record]
  .venv\Scripts\python.exe scripts\sim_rollout.py model Wall-E-Romo/smolvla_formes_v1 --shape circle --piece 0.115 -0.165
        [--mode async|sync] [--noise 0.3] [--seconds 30] [--latency 0.45] [--record NAME]
Recordings go to robot_control_data/twin_web/<NAME>/ and open in scripts/twin_viewer.py like the real episodes.
"""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from robot_control.twin.grasps import DATASET_PIECES, PIECE_CENTRE_Z, grasp_frames, piece_position  # noqa: E402
from robot_control.twin.rollout import ChunkScheduler, ReplayPolicy, Rollout  # noqa: E402
from robot_control.twin.scene import load_scene  # noqa: E402
from robot_control.twin.sim import TwinSim  # noqa: E402

ROOT = Path.home() / ".cache" / "huggingface" / "lerobot" / "helmo-ia"
DATA = Path(__file__).resolve().parents[1] / "robot_control_data" / "twin_web"


def replay(args) -> int:
    from lerobot.datasets import LeRobotDataset

    shape, colour = DATASET_PIECES[args.dataset]
    sim, scene = TwinSim(), load_scene()
    dataset = LeRobotDataset(f"helmo-ia/so101_{args.dataset}", root=ROOT / f"so101_{args.dataset}")
    episodes = np.array(dataset.hf_dataset["episode_index"])
    chosen = args.episodes or list(np.unique(episodes)[:: max(1, len(np.unique(episodes)) // 12)])
    camera = sim.cameras["dessus"]
    rows = []
    for episode in chosen:
        indices = np.where(episodes == episode)[0]
        part = dataset.hf_dataset.select(indices.tolist())
        states = np.stack([np.asarray(v, float) for v in part["observation.state"]])
        orders = np.stack([np.asarray(v, float) for v in part["action"]])
        first = dataset[int(indices[0])]["observation.images.dessus"]
        start = piece_position((first.permute(1, 2, 0).numpy() * 255).astype(np.uint8)[:, :, ::-1].copy(), camera, colour, PIECE_CENTRE_Z)
        real = grasp_frames(states, orders)
        if start is None or real is None:
            print(f"épisode {episode} : pièce ou saisie introuvable, ignoré")
            continue
        folder = DATA / f"SIM_replay_{args.dataset}_ep{int(episode):03d}" if args.record else None
        result = Rollout(sim).run(ReplayPolicy(orders), shape, start, f"replay {args.dataset} {episode}", len(orders) / 30, scene["zones"]["exchange"],
                                  states[0], record_to=folder, name=f"replay{episode}")
        error = np.abs(result.states - states[: len(result.states)])
        rows.append((int(episode), result.success, error.mean(), np.abs(error).max(), result.pick_tick, real[0], result.release_tick, real[1]))
        print(f"épisode {episode:3d} : {'réussi ' if result.success else 'échec  '} écart du bras {error.mean():4.2f}° (max {error.max():5.1f}°) | "
              f"saisie à {result.pick_tick} (réel {real[0]}) | dépôt à {result.release_tick} (réel {real[1]})")
    if rows:
        print(f"\n{len(rows)} épisodes rejoués : {sum(r[1] for r in rows)} réussis ; écart moyen du bras {np.mean([r[2] for r in rows]):.2f}°")
    return 0


def model(args) -> int:
    from robot_control.twin.model_policy import SmolVLAChunks

    sim, scene = TwinSim(), load_scene()
    chunks = SmolVLAChunks(args.model, device=args.device, noise_scale=args.noise)
    latency = max(1, round((args.latency if args.latency is not None else chunks.measure_latency(sim)) * 30))
    print(f"latence du modèle : {latency} images ({latency / 30:.2f} s), mode {args.mode}, bruit ×{args.noise}")
    scheduler = ChunkScheduler(chunks, mode=args.mode, chunk=chunks.chunk_size, latency_ticks=latency, threshold=0.7)
    task = args.task or f"Pick the {args.shape} and place it in the exchange zone"
    rest = [0.0, -105.0, 95.0, 65.0, 0.0, 0.5]
    folder = DATA / args.record if args.record else None
    result = Rollout(sim).run(scheduler, args.shape, args.piece, task, args.seconds, scene["zones"][args.zone], rest, record_to=folder, name=args.record or "run")
    print(f"{'RÉUSSI' if result.success else 'ÉCHEC'} : pièce en ({result.piece_end[0]:.3f}, {result.piece_end[1]:.3f}) ; saisie à {result.pick_tick} ; "
          f"dépôt à {result.release_tick} ; {result.stalled_ticks} images d'attente")
    if folder:
        print("enregistré :", folder)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    r = sub.add_parser("replay")
    r.add_argument("dataset", choices=list(DATASET_PIECES))
    r.add_argument("--episodes", type=int, nargs="*")
    r.add_argument("--record", action="store_true")
    m = sub.add_parser("model")
    m.add_argument("model")
    m.add_argument("--shape", default="circle", choices=["circle", "hexagon", "triangle", "star"])
    m.add_argument("--piece", type=float, nargs=2, default=[0.115, -0.165], metavar=("X", "Y"))
    m.add_argument("--task", default="")
    m.add_argument("--zone", default="exchange")
    m.add_argument("--mode", choices=["sync", "async"], default="async")
    m.add_argument("--noise", type=float, default=0.3)
    m.add_argument("--seconds", type=float, default=30.0)
    m.add_argument("--latency", type=float, default=None, help="seconds the model takes (measured if omitted)")
    m.add_argument("--device", default="cuda")
    m.add_argument("--record", default="")
    args = parser.parse_args()
    return replay(args) if args.command == "replay" else model(args)


if __name__ == "__main__":
    sys.exit(main())
