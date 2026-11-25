r"""v4 (the model approaches, the end of the grasp is computed) in the twin, against the model alone. No arm moved.

The approaches are the real ones (recordings with a note of the piece, 23/11 onwards): the model's real orders are replayed
in the twin (TwinSim + the fitted servo of dynamics.py) through the real trial logic (V2Trial), with the end of the grasp:
  - off        : the model's own orders to the end (SmolVLA alone);
  - serrage    : from the model's first closing, the arm held and the gripper closed firmly (v4, firm grip);
  - geometrie  : from the same moment, the posture of translator v3, then the firm grip (v4, beyond 200 mm).
The twin takes a piece when the gripper tip is within --tolerance-mm of it (horizontally) while the jaws close on it.
Reported by reach band (< 200, 200-250, > 250 mm): grasps in the twin, the gripper's error when it closes, and, for
comparison, what really happened on the arm (the grasp watch of the recording) and the error measured on the arm
(forward kinematics of the calibrated twin, theta of translator v3, against the piece seen by the top camera).
The twin knows the posture it was asked exactly, so the error of geometrie on the real arm is estimated with the held-out
error of v3 (scripts/translator_v3.py --dump), measured on 364 real grasps of the demonstrations.

Usage: .venv\Scripts\python.exe -I scripts\v4_twin.py [--tolerance-mm 10] [--heldout outputs\v4\v3_heldout.json]
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from robot_control.target.drops import load_paths  # noqa: E402
from robot_control.target.finish import finish_target_for  # noqa: E402
from robot_control.target.ik_translator import PIECE_CENTRE_Z, ArmModel, load_translator, reach  # noqa: E402
from robot_control.target.trial import REST, V2Trial, choose_drop  # noqa: E402
from robot_control.twin import dynamics  # noqa: E402
from robot_control.twin.rollout import Rollout  # noqa: E402
from robot_control.twin.sim import TwinSim  # noqa: E402

BANDS = ((0, 200, "< 200 mm"), (200, 250, "200-250 mm"), (250, 10_000, "> 250 mm"))
MODES = ("off", "serrage", "geometrie")


class ReplayTrial:
    """The recorded model orders through V2Trial, then (v4) the computed end of the grasp."""

    def __init__(self, orders, trial: V2Trial):
        self.orders, self.trial, self.index, self.tick = np.asarray(orders, float), trial, 0, 0
        self.closing_state = None           # the joints when the gripper, once open, is first ordered closed (below 10)
        self.opened = False

    @property
    def finished(self) -> bool:
        return self.trial.phase == "fini"

    def act(self, observation):
        trial, state = self.trial, observation.state
        self.tick += 1
        if trial.phase == "modele":
            if self.index >= len(self.orders):
                return trial.abort(state, reason="fin de l'approche enregistrée")
            order = trial.after_model(self.tick, state, self.orders[self.index])
            self.index += 1
        elif trial.phase == "fin":
            order = trial.finish_step(self.tick, state)
        elif trial.phase in ("depose", "retour"):
            order = trial.next_order()
        else:
            order = trial.path[-1]
        self.opened = self.opened or state[5] > 20.0
        if self.closing_state is None and self.opened and trial.phase in ("modele", "fin") and order[5] < 10.0:
            self.closing_state = np.asarray(state, float).copy()
        return order


def approaches(recordings):
    """(record id, piece event, task, real model orders, real states, real grasp) for every noted approach."""
    for folder in recordings:
        data = json.loads((folder / "episode.json").read_text(encoding="utf-8"))
        rows, events = data["rows"], [e for e in data.get("events", []) if e.get("event") == "piece"]
        for k, event in enumerate(events):
            end = events[k + 1]["tick"] if k + 1 < len(events) else rows[-1]["tick"] + 1
            segment = [r for r in rows if event["tick"] <= r["tick"] < end]
            model = [r for r in segment if r["phase"] == "modele"]
            if not model:
                continue
            yield (folder.name, event, model[0]["task"], np.array([r["action"] for r in model], float),
                   np.array([r["state"] for r in model], float), any(r["phase"] == "depose" for r in segment))


def first_closing(states, orders):
    opened = False
    for state, order in zip(states, orders):
        opened = opened or state[5] > 20.0
        if opened and order[5] < 10.0:
            return state
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tolerance-mm", type=float, default=10.0,
                        help="the twin takes the piece within this horizontal distance (default 10: estimated jaw slack)")
    parser.add_argument("--heldout", type=Path, default=ROOT / "outputs" / "v4" / "v3_heldout.json")
    parser.add_argument("--out", type=Path, default=ROOT / "outputs" / "v4" / "v4_twin.json")
    parser.add_argument("--twin-arm", choices=("v3", "fichier"), default="v3",
                        help="v3: the twin's arm placed with the calibration of translator v3 (20/11, held in memory only); "
                             "fichier: calibration/twin/arm_base.json as it is (23/10)")
    args = parser.parse_args()
    if not args.heldout.is_file():
        sys.exit(f"{args.heldout} manque : lancez d'abord scripts\\translator_v3.py --dump {args.heldout}")
    heldout = json.loads(args.heldout.read_text(encoding="utf-8"))
    theta = np.array(heldout["theta"])
    demo_xy = np.array([p["xy_m"] for p in heldout["points"]])
    demo_error = np.array([p["v3_error_mm"] for p in heldout["points"]])
    dynamics.GRASP_RADIUS_M = args.tolerance_mm / 1000.0

    joints = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll")
    placed = None if args.twin_arm == "fichier" else {
        "x_m": theta[0], "y_m": theta[1], "z_m": 0.0, "yaw_deg": theta[2],
        "joint_offsets_deg": dict(zip(joints, theta[3:8].tolist())), "tool_offset_m": theta[8:11].tolist()}
    arm, sim, v3, paths = ArmModel(), TwinSim(plates_dir=None, arm=placed), load_translator("v3"), load_paths()
    recordings = sorted(p.parent for p in (ROOT / "robot_control_data" / "recordings").glob("2026*/episode.json"))
    results = []
    for record, event, task, orders, states, real_grasp in approaches(recordings):
        xy = np.array(event["centre_mm"], float) / 1000.0
        shape = event["shape"]
        row = {"record": record, "shape": shape, "reach_mm": reach(theta, xy) * 1000, "real_grasp": bool(real_grasp)}
        closing = first_closing(states, orders)
        if closing is not None:
            tip, _ = arm.forward(theta, closing)
            row["real_error_mm"] = float(np.hypot(*(tip[:2] - xy)) * 1000)
            row["real_height_mm"] = float((tip[2] - PIECE_CENTRE_Z) * 1000)
        for mode in MODES:
            trial = V2Trial(choose_drop(task, paths, event.get("case") or "case_1_1"), None, max_model_ticks=len(orders) + 30)
            trial.finish_mode = mode
            if mode == "geometrie":
                trial.finish_target, trial.finish_note = finish_target_for(xy, v3, theta[:2])
            policy = ReplayTrial(orders, trial)
            sim.fixed_pieces = {}
            result = Rollout(sim).run(policy, shape, tuple(xy), task, 60.0, {"x": [9, 9], "y": [9, 9]}, list(REST))
            entry = {"grasp": trial.outcome == "depose" and result.pick_tick is not None,
                     "finish": getattr(trial.finisher, "mode", None), "note": trial.finish_note or trial.reason}
            if policy.closing_state is not None:
                sim.set_state(policy.closing_state)
                entry["twin_error_mm"] = float(np.hypot(*(sim.tool_point()[:2] - xy)) * 1000)
            if mode == "geometrie" and trial.finisher is not None and trial.finisher.mode == "geometrie":
                nearest = int(np.argmin(np.hypot(*(demo_xy - xy).T)))
                entry["estimated_real_error_mm"] = float(np.hypot(*demo_error[nearest][:2]))
            elif "real_error_mm" in row:
                entry["estimated_real_error_mm"] = row["real_error_mm"]          # the arm stays where the model brought it
            row[mode] = entry
        results.append(row)

    reaches = np.array([r["reach_mm"] for r in results])
    demo_reach = np.array([p["reach_m"] for p in heldout["points"]]) * 1000
    demo_h = np.hypot(demo_error[:, 0], demo_error[:, 1])
    print(f"{len(results)} real approaches replayed in the twin (arm: {args.twin_arm}); tolerance of the twin's grasp {args.tolerance_mm:g} mm\n")
    summary = []
    for low, high, label in BANDS:
        band = [r for r, d in zip(results, reaches) if low <= d < high]
        demo = demo_h[(demo_reach >= low) & (demo_reach < high)]
        if not band:
            continue
        line = {"band": label, "n": len(band), "real_grasps": sum(r["real_grasp"] for r in band)}
        real = [r["real_error_mm"] for r in band if "real_error_mm" in r]
        line["real_error_median_mm"] = float(np.median(real)) if real else None
        for mode in MODES:
            errors = [r[mode]["estimated_real_error_mm"] for r in band if "estimated_real_error_mm" in r[mode]]
            line[mode] = {"twin_grasps": sum(r[mode]["grasp"] for r in band),
                          "error_median_mm": float(np.median(errors)) if errors else None,
                          "within_tolerance": int(sum(e <= args.tolerance_mm for e in errors)),
                          "geometric": sum(r[mode]["finish"] == "geometrie" for r in band)}
        line["v3_heldout"] = {"n": int(len(demo)), "median_mm": float(np.median(demo)) if len(demo) else None,
                              "within_tolerance_share": float(np.mean(demo <= args.tolerance_mm)) if len(demo) else None}
        summary.append(line)
        print(f"{label}: {len(band)} approaches; on the arm {line['real_grasps']}/{len(band)} grasps, "
              f"gripper at {line['real_error_median_mm']:.1f} mm (median) when the model closes")
        for mode in MODES:
            m = line[mode]
            print(f"    {mode:10s} twin grasps {m['twin_grasps']:2d}/{len(band)}   error (arm, measured or estimated) median "
                  f"{m['error_median_mm']:5.1f} mm, within {args.tolerance_mm:g} mm: {m['within_tolerance']}/{len(band)}"
                  + (f"   (geometry used {m['geometric']}x)" if mode == "geometrie" else ""))
        v = line["v3_heldout"]
        if v["n"]:
            print(f"    v3 held out on {v['n']} demonstration grasps: median {v['median_mm']:.1f} mm, "
                  f"within {args.tolerance_mm:g} mm: {v['within_tolerance_share'] * 100:.0f} %")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"tolerance_mm": args.tolerance_mm, "twin_arm": args.twin_arm, "summary": summary, "approaches": results}, indent=1,
                                   ensure_ascii=False), encoding="utf-8")
    print("\nwritten:", args.out)


if __name__ == "__main__":
    main()
