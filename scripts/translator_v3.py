r"""Translator v3: piece position -> grasp posture by inverse kinematics on the calibrated twin (no image, no arm moved).

The v2 translator is a degree-2 polynomial in (x, y). Here the arm of the twin (base pose, joint zeros and tool point fitted by
`fit_arm_pose`) is inverted: pan from the geometry, then lift/elbow/wrist flex so that the tool point reaches the piece with a
tool pitch that is a linear function of the reach (learnt on the demonstrations). A linear correction is learnt on top.
Validation like v2: whole areas of the mat are hidden (k-means), the arm is refitted without them, and the posture is predicted
there. Reports the error per joint (degrees) and the tool point error (mm) per reach band.

Usage: .venv\Scripts\python.exe -I scripts\translator_v3.py [--areas 9] [--refit]
"""
import argparse
import math
import pickle
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import fit_arm_pose as F  # noqa: E402
from robot_control.target.translator import Translator, spatial_groups  # noqa: E402
from robot_control.twin.arm import JOINTS, joints_to_radians  # noqa: E402
from robot_control.twin.grasps import fit_arm_pose  # noqa: E402
from robot_control.twin.store import load_twin_cameras  # noqa: E402

CACHE = F.PROJECT / "outputs" / "translator_v3_points.pkl"


class Arm:
    def __init__(self):
        import mujoco
        self.mj = mujoco
        self.model = mujoco.MjModel.from_xml_path(str(F.MODEL_DIR / "so101_new_calib.xml"))
        self.data = mujoco.MjData(self.model)
        self.base = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, "base")
        self.site = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_SITE, "gripperframe")
        self.addr = [self.model.jnt_qposadr[mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, n)] for n in JOINTS]

    def fk(self, theta, state):
        """-> (tool point xyz, tool pitch = z of the tool axis)."""
        m, d = self.model, self.data
        m.body_pos[self.base] = (theta[0], theta[1], 0.0)
        half = math.radians(theta[2]) / 2
        m.body_quat[self.base] = (math.cos(half), 0, 0, math.sin(half))
        for a, v in zip(self.addr[:5], np.radians(np.asarray(state[:5], float) + theta[3:8])):
            d.qpos[a] = v
        d.qpos[self.addr[5]] = joints_to_radians(state)["gripper"]
        self.mj.mj_forward(m, d)
        xmat = d.site_xmat[self.site].reshape(3, 3)
        return d.site_xpos[self.site] + xmat @ theta[8:11], float(xmat[2, 0])


def reach_of(theta, xy):
    return float(np.hypot(xy[0] - theta[0], xy[1] - theta[1]))


def ik(arm, theta, target, pitch, guess):
    """Posture (pan, lift, elbow, wrist flex, LeRobot degrees) whose tool point is `target` at tool pitch `pitch`."""
    pan0 = math.degrees(math.atan2(target[1] - theta[1], target[0] - theta[0]))

    def residual(q):
        state = np.array([q[0], q[1], q[2], q[3], 0.0, 30.0])
        tip, p = arm.fk(theta, state)
        return np.concatenate([(tip - target) / 0.002, [(p - pitch) / 0.02]])

    start = np.array([guess[0], guess[1], guess[2], guess[3]], float)
    return least_squares(residual, start, x_scale=10.0).x


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--areas", type=int, default=9)
    parser.add_argument("--refit", action="store_true", help="decode the images again instead of the cache")
    args = parser.parse_args()
    arm = Arm()
    if CACHE.exists() and not args.refit:
        points = pickle.loads(CACHE.read_bytes())
    else:
        camera = load_twin_cameras(F.PROJECT / "calibration" / "twin" / "cameras.json").cameras["dessus"]
        points = [p for n in F.DATASET_PIECES for p in F.grasp_points(n, camera)]
        CACHE.parent.mkdir(exist_ok=True)
        CACHE.write_bytes(pickle.dumps(points))
    pts = np.array([p.target[:2] for p in points])
    states = np.array([p.state[:4] for p in points])
    print(f"{len(points)} grasp points")
    groups = spatial_groups(pts, args.areas)
    fwd = lambda t, s: arm.fk(t, s)[0]  # noqa: E731
    err_deg, err_mm, err_v2, err_v2mm, rows, where = [], [], [], [], [], []
    for g in np.unique(groups):
        hide = groups == g
        train = [p for p, h in zip(points, hide) if not h]
        if len(train) < 30:
            continue
        theta = fit_arm_pose(train, fwd, F.START).theta
        # approach pitch vs reach on the training points
        reach = np.array([reach_of(theta, p.target[:2]) for p in train])
        pitch = np.array([arm.fk(theta, p.state)[1] for p in train])
        c = np.polyfit(reach, pitch, 1)
        v2 = Translator.fit(pts[~hide], states[~hide], 2)
        # IK on the training points to learn the linear correction (posture residual vs position)
        ik_train = np.array([ik(arm, theta, p.target, np.polyval(c, reach_of(theta, p.target[:2])), v2.predict(p.target[:2])[0]) for p in train])
        resid = states[~hide] - ik_train
        design = np.column_stack([np.ones((~hide).sum()), (pts[~hide] - pts[~hide].mean(0))])
        coef = np.linalg.lstsq(design, resid, rcond=None)[0]
        for i in np.where(hide)[0]:
            p = points[i]
            r = reach_of(theta, p.target[:2])
            q = ik(arm, theta, p.target, np.polyval(c, r), v2.predict(p.target[:2])[0])
            q = q + np.concatenate([[1.0], pts[i] - pts[~hide].mean(0)]) @ coef
            err_deg.append(np.abs(q - states[i]))
            err_v2.append(np.abs(v2.predict(p.target[:2])[0] - states[i]))
            tip, _ = arm.fk(theta, np.array([*q, p.state[4], p.state[5]]))
            err_mm.append(np.linalg.norm(tip - p.target) * 1000)
            q2 = v2.predict(p.target[:2])[0]
            tip2, _ = arm.fk(theta, np.array([*q2, p.state[4], p.state[5]]))
            err_v2mm.append(np.linalg.norm(tip2 - p.target) * 1000)
            rows.append(r)
            where.append(pts[i])
    err_deg, err_v2, err_mm, err_v2mm, rows = map(np.array, (err_deg, err_v2, err_mm, err_v2mm, rows))
    where = np.array(where)
    zone = (where[:, 0] > 0.0377) & (where[:, 0] < 0.1756) & (where[:, 1] > -0.2304) & (where[:, 1] < -0.0908)
    print(f"v2's own zone (x 0.04-0.18, y -0.23..-0.09): n={zone.sum()} tip error median/90th: v2 {np.median(err_v2mm[zone]):.1f}/{np.percentile(err_v2mm[zone],90):.1f} mm, v3 {np.median(err_mm[zone]):.1f}/{np.percentile(err_mm[zone],90):.1f} mm")
    print("unseen areas, mean abs error (deg: pan lift elbow wflex)")
    print("  v2 polynomial :", err_v2.mean(0).round(2))
    print("  v3 IK         :", err_deg.mean(0).round(2))
    for lo, hi in ((0, .2), (.2, .25), (.25, .5)):
        m = (rows >= lo) & (rows < hi)
        if m.any():
            print(f"  reach {lo*1000:.0f}-{hi*1000:.0f} mm n={m.sum():3d}: v2 {err_v2[m].mean(0).round(1)}  v3 {err_deg[m].mean(0).round(1)}  tip error median/90th: v2 {np.median(err_v2mm[m]):.1f}/{np.percentile(err_v2mm[m],90):.1f} mm, v3 {np.median(err_mm[m]):.1f}/{np.percentile(err_mm[m],90):.1f} mm")


if __name__ == "__main__":
    main()
