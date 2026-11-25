r"""Translator v3 (inverse kinematics on the calibrated twin) against the v2 polynomial. No arm moved, nothing sent.

Compares, on the grasp points of the four v2 datasets, the error at the tool point (mm, through the same calibrated arm):
  - v2 as shipped (calibration/traducteur_v2.json): partly fitted on these very demonstrations, so favourable to it;
  - v2 refitted on the points of its own zone only, with whole areas hidden (k-means): the fair polynomial baseline;
  - v3 with whole areas hidden (the arm is recalibrated without them too).
Reported for the zone of v2 (x 0.04-0.18, y -0.23..-0.09) and for the whole mat, by reach band.
--export fits v3 on every point and writes calibration/traducteur_v3.json (used only with SO101_TRANSLATOR=v3).

Usage: .venv\Scripts\python.exe -I scripts\translator_v3.py [--areas 9] [--refit] [--export]
"""
import argparse
import pickle
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import fit_arm_pose as F  # noqa: E402
from robot_control.target.ik_translator import V2_FILE, V3_FILE, ArmModel, fit_ik_translator, reach  # noqa: E402
from robot_control.target.translator import Translator, spatial_groups  # noqa: E402
from robot_control.twin.grasps import fit_arm_pose  # noqa: E402
from robot_control.twin.store import load_twin_cameras  # noqa: E402

CACHE = F.PROJECT / "outputs" / "translator_v3_points.pkl"
ZONE = (0.0377, 0.1756, -0.2304, -0.0908)      # zone_m of traducteur_v2.json


def in_zone(xy):
    return ZONE[0] < xy[0] < ZONE[1] and ZONE[2] < xy[1] < ZONE[3]


def summary(label, errors):
    errors = np.asarray(errors)
    print(f"    {label:34s} n={len(errors):3d}  median {np.median(errors):5.1f}  90th {np.percentile(errors, 90):5.1f}  max {errors.max():5.1f} mm")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--areas", type=int, default=9)
    parser.add_argument("--refit", action="store_true", help="decode the images again instead of the cache")
    parser.add_argument("--export", action="store_true")
    parser.add_argument("--dump", type=Path, help="write the held-out v3 error of every point (json: xy, reach, error xyz in mm)")
    args = parser.parse_args()
    arm = ArmModel()
    if CACHE.exists() and not args.refit:
        points = pickle.loads(CACHE.read_bytes())
    else:
        camera = load_twin_cameras(F.PROJECT / "calibration" / "twin" / "cameras.json").cameras["dessus"]
        points = [p for n in F.DATASET_PIECES for p in F.grasp_points(n, camera)]
        CACHE.parent.mkdir(exist_ok=True)
        CACHE.write_bytes(pickle.dumps(points))
    xy = np.array([p.target[:2] for p in points])
    states = np.array([p.state[:4] for p in points])
    zone = np.array([in_zone(p) for p in xy])
    v2_shipped = Translator.load(V2_FILE)
    print(f"{len(points)} grasp points, {zone.sum()} in the zone of v2")
    forward = lambda t, s: arm.forward(t, s)[0]  # noqa: E731

    def tip_error(theta, i, posture):
        tip, _ = arm.forward(theta, np.array([*posture, points[i].state[4], points[i].state[5]]))
        return float(np.linalg.norm(tip - points[i].target) * 1000)

    full = fit_arm_pose(points, forward, F.START).theta
    shipped = np.array([tip_error(full, i, v2_shipped.predict(xy[i])[0]) for i in range(len(points))])
    groups = spatial_groups(xy, args.areas)
    v2r, v3r = np.zeros(len(points)), np.zeros(len(points))
    v3_vectors = np.zeros((len(points), 3))
    for g in np.unique(groups):
        hide = groups == g
        train = [p for p, h in zip(points, hide) if not h]
        theta = fit_arm_pose(train, forward, F.START).theta
        train_zone = np.array([in_zone(p) for p in xy[~hide]])
        v2 = Translator.fit(xy[~hide][train_zone], states[~hide][train_zone], 2)
        v3 = fit_ik_translator(train, theta, Translator.fit(xy[~hide], states[~hide], 2), arm)
        for i in np.where(hide)[0]:
            v2r[i] = tip_error(theta, i, v2.predict(xy[i])[0])
            v3r[i] = tip_error(theta, i, v3.predict(xy[i])[0])
            tip, _ = arm.forward(theta, np.array([*v3.predict(xy[i])[0], points[i].state[4], points[i].state[5]]))
            v3_vectors[i] = (tip - points[i].target) * 1000
    ry = np.array([reach(full, p) for p in xy])
    print("tip error through the calibrated arm (whole areas hidden for the refits):")
    for title, mask in (("zone of v2", zone), ("whole mat", np.ones(len(points), bool)),
                        *((f"reach {lo*1000:.0f}-{hi*1000:.0f} mm", (ry >= lo) & (ry < hi)) for lo, hi in ((0, .2), (.2, .25), (.25, .5)))):
        if mask.any():
            print(f"  {title}")
            summary("v2 as shipped (favourable)", shipped[mask])
            summary("v2 refit on its zone", v2r[mask])
            summary("v3 (IK)", v3r[mask])
    if args.dump:
        import json
        args.dump.parent.mkdir(parents=True, exist_ok=True)
        args.dump.write_text(json.dumps({"theta": full.tolist(), "points": [
            {"xy_m": xy[i].tolist(), "reach_m": float(ry[i]), "v3_error_mm": v3_vectors[i].round(2).tolist()}
            for i in range(len(points))]}), encoding="utf-8")
        print("written:", args.dump)
    if args.export:
        area = tuple(float(v) for v in (xy[:, 0].min(), xy[:, 0].max(), xy[:, 1].min(), xy[:, 1].max()))
        v3 = fit_ik_translator(points, full, Translator.fit(xy, states, 2), arm, area=area)
        v3.save(V3_FILE, extra={"date": datetime.now().strftime("%Y-%m-%d %H:%M"), "points": len(points),
                                "note": "traducteur v3 (cinématique inverse sur le jumeau), essai : SO101_TRANSLATOR=v3. Jamais essayé sur le bras."})
        print("written:", V3_FILE)


if __name__ == "__main__":
    main()
