r"""Try a trained model in the digital twin (MuJoCo), without the arm, and keep the trial as a Rerun file.

The simulated arm follows the model's orders with the real servos' lag (twin/dynamics.py); the three simulated cameras
render what the real ones would see. A model trained with the target posture gets the translator's posture of the
piece (calibration/traducteur_v2.json), as in a v2 trial on the arm. The Rerun file holds the arm in 3D in the cell,
the three pictures, each chunk the model planned (as a gripper-tip path) and the moment of the grasp.

Usage (PowerShell, from the repo; needs MuJoCo and the SO-101 model, see CHANGELOG):
  .venv\Scripts\python.exe scripts\twin_trial.py Wall-E-Romo/smolvla_formes_v2_cible --shape hexagon --piece 0.10 -0.15
        [--seconds 20] [--mode sync|async] [--noise 0.3] [--every 3] [--out FILE.rrd]
Writes robot_control_data/rerun/jumeau/<model>_<shape>_<x>_<y>.rrd and prints whether the piece was taken.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SHAPE_TASKS = {"circle": "Pick the orange circle", "hexagon": "Pick the yellow hexagon", "star": "Pick the green star",
               "triangle": "Pick the red triangle"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model")
    parser.add_argument("--shape", default="circle", choices=sorted(SHAPE_TASKS))
    parser.add_argument("--piece", type=float, nargs=2, default=[0.115, -0.165], metavar=("X", "Y"))
    parser.add_argument("--seconds", type=float, default=20.0)
    parser.add_argument("--mode", choices=["sync", "async"], default="sync")
    parser.add_argument("--noise", type=float, default=0.3)
    parser.add_argument("--latency", type=float, default=0.45, help="seconds the model takes on the arm's PC")
    parser.add_argument("--every", type=int, default=3, help="pictures every N steps (about 1 s of rendering each)")
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    import cv2
    import rerun as rr

    from robot_control.modes.target_prep import TRANSLATOR_FILE
    from robot_control.rerun_view import cell
    from robot_control.rerun_view.kinematics import ArmKinematics
    from robot_control.rerun_view.recording import APPLICATION, JPEG_QUALITY, PLAN_COLOUR, TWIN_COLOUR, episode_blueprint, log_tool_path
    from robot_control.target.translator import Translator
    from robot_control.twin.model_policy import SmolVLAChunks
    from robot_control.twin.rollout import ChunkScheduler, Rollout
    from robot_control.twin.scene import load_scene
    from robot_control.twin.sim import TwinSim

    sim, scene = TwinSim(), load_scene()
    chunks = SmolVLAChunks(args.model, device=args.device, noise_scale=args.noise)
    task = SHAPE_TASKS[args.shape]
    if chunks.state_size() > 6:
        chunks.target = Translator.load(TRANSLATOR_FILE).predict(args.piece)[0]
        print(f"Modèle avec posture cible : {np.round(chunks.target, 1).tolist()}")
    plans: list[tuple[int, np.ndarray]] = []
    tick_of = {"tick": 0}

    def predict(observation):
        orders = chunks(observation)
        plans.append((tick_of["tick"], orders))
        return orders

    latency = max(1, round(args.latency * 30))
    scheduler = ChunkScheduler(predict, mode=args.mode, chunk=chunks.chunk_size, latency_ticks=latency)
    original_act = scheduler.act

    def act(observation):
        tick_of["tick"] = scheduler.tick + 1
        return original_act(observation)

    scheduler.act = act
    rest = [0.0, -105.0, 95.0, 65.0, 0.0, 0.5]
    with tempfile.TemporaryDirectory(prefix="essai_jumeau_") as folder:
        result = Rollout(sim).run(scheduler, args.shape, args.piece, task, args.seconds, scene["zones"]["exchange"], rest,
                                  record_to=Path(folder), record_every=args.every)
        meta = json.loads((Path(folder) / "meta.json").read_text(encoding="utf-8"))
        name = f"{args.model.split('/')[-1]}_{args.shape}_{args.piece[0]:.3f}_{args.piece[1]:.3f}"
        out = args.out or ROOT / "robot_control_data" / "rerun" / "jumeau" / f"{name}.rrd"
        out.parent.mkdir(parents=True, exist_ok=True)
        rec = rr.RecordingStream(APPLICATION, recording_id=name)
        rec.save(str(out))
        cell.log_world(rec)
        cell.log_mat(rec)
        cell.log_scene_objects(rec, scene)
        for camera_name, camera in sim.cameras.items():
            cell.log_camera(rec, camera_name, camera)
        for position in range(meta["frames"]):
            tick = position * args.every
            rec.set_time(cell.FRAME_TIMELINE, sequence=tick)
            rec.set_time(cell.TIME_TIMELINE, duration=tick / 30)
            for camera_name in meta["cameras"]:
                image = cv2.imread(str(Path(folder) / meta["files"][camera_name][position]))
                rec.log(f"{cell.camera_entity(camera_name)}/image", rr.Image(cv2.cvtColor(image, cv2.COLOR_BGR2RGB)).compress(jpeg_quality=JPEG_QUALITY))
        # A contact sheet to look at without Rerun: the three views at the start, halfway to the grasp, at the grasp, at the end.
        last = meta["frames"] - 1
        grasp = min(last, (result.pick_tick or last * args.every) // args.every)
        moments = sorted({0, grasp // 2, grasp, last})
        rows = [np.hstack([cv2.imread(str(Path(folder) / meta["files"][c][m])) for m in moments]) for c in ("dessus", "pc", "paysage")]
        sheet = np.vstack(rows)
        sheet = cv2.resize(sheet, (sheet.shape[1] // 2, sheet.shape[0] // 2), interpolation=cv2.INTER_AREA)
        cv2.imwrite(str(out.with_suffix(".jpg")), sheet, [cv2.IMWRITE_JPEG_QUALITY, 85])
    arm = cell.ArmModel.from_file(rec)
    arm.log_model()
    ticks = np.arange(len(result.states))
    arm.send_motion(result.states, cell.time_indexes(ticks, ticks / 30))
    kinematics = ArmKinematics(arm.base)
    log_tool_path(rec, f"{cell.WORLD}/pince", kinematics.tool_points(result.states), TWIN_COLOUR, ticks, ticks / 30)
    rec.log(f"{cell.WORLD}/piece_depart", rr.Points3D([[*args.piece, 0.007]], colors=[(255, 140, 20)], radii=0.012,
                                                     labels=[args.shape]), static=True)
    for tick, orders in plans:
        rec.set_time(cell.FRAME_TIMELINE, sequence=tick)
        rec.set_time(cell.TIME_TIMELINE, duration=tick / 30)
        rec.log(f"{cell.WORLD}/plan", rr.LineStrips3D([kinematics.tool_points(orders)], colors=[PLAN_COLOUR], radii=0.0015))
    if result.pick_tick is not None:
        rec.set_time(cell.FRAME_TIMELINE, sequence=result.pick_tick)
        rec.log("evenements", rr.TextLog("la pince tient la pièce", level=rr.TextLogLevel.INFO))
    rec.send_property("essai", rr.AnyValues(modele=args.model, forme=args.shape, x=args.piece[0], y=args.piece[1],
                                            prise=result.pick_tick is not None, blocs=len(plans)))
    rec.send_blueprint(episode_blueprint(["dessus", "pc", "paysage"], {"dessus", "pc", "paysage"}))
    rec.flush()
    rec.disconnect()
    tip = kinematics.tool_points(result.states)
    closest = float(np.min(np.linalg.norm(tip[:, :2] - np.asarray(args.piece), axis=1)) * 100)
    print(f"{'PRISE' if result.pick_tick is not None else 'PAS DE PRISE'} : "
          f"{'à ' + str(round(result.pick_tick / 30, 1)) + ' s' if result.pick_tick is not None else ''} ; "
          f"bout de pince au plus près à {closest:.1f} cm de la pièce ; {len(plans)} blocs ; fichier : {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
