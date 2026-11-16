r"""Find where the follower arm stands on the mat (x, y, heading), without moving anything.

For frames of exported episodes (scripts/export_twin_episode.py) it renders the silhouette of the SO-101 in MuJoCo from the
calibrated top camera, with the joint values recorded in the episode, and moves the base pose until the silhouette covers
the real white arm in the real image (intersection over union). The tape and the markers, white as well, are ignored.

Usage (PowerShell, from the repo; needs MuJoCo: pip install mujoco):
  .venv\Scripts\python.exe scripts\fit_arm_base.py [--stride 20]
Writes calibration/twin/arm_base_silhouette.json. Takes a few minutes (software rendering).
A top view cannot see height errors (a joint zero that is a few degrees off moves the tip by centimetres without changing the
silhouette): the pose used by the twin comes from scripts/fit_arm_pose.py (calibration/twin/arm_base.json); this script is
a cross-check of the base position and heading.
"""
import argparse
import json
import math
import sys
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from robot_control.twin.arm import JOINTS, joints_to_radians  # noqa: E402
from robot_control.twin.fit import silhouette_loss, undistort, white_mask  # noqa: E402
from robot_control.twin.store import load_twin_cameras  # noqa: E402

PROJECT = Path(__file__).resolve().parents[1]
MODEL_DIR = PROJECT / "robot_control_data" / "so101_model_src" / "SO-ARM100" / "Simulation" / "SO101"
DATA = PROJECT / "robot_control_data" / "twin_web"
OUTPUT = PROJECT / "calibration" / "twin" / "arm_base_silhouette.json"
START = np.array([0.28, 0.02, -90.0])  # x (m), y (m), heading (deg): a hand-placed first guess


def main() -> int:
    import mujoco
    from scipy.optimize import minimize

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--stride", type=int, default=20, help="use one exported frame out of N")
    args = parser.parse_args()

    camera = load_twin_cameras(PROJECT / "calibration" / "twin" / "cameras.json").cameras["dessus"]
    width, height = camera.width, camera.height
    x_axis, y_axis = camera.rotation[0], camera.rotation[1]
    fovy = math.degrees(2 * math.atan(height / 2 / camera.f))
    camera_xml = (f'<camera name="dessus" pos="{" ".join(map(str, camera.centre))}" '
                  f'xyaxes="{" ".join(map(str, x_axis))} {" ".join(map(str, -y_axis))}" fovy="{fovy}"/>')
    xml = (MODEL_DIR / "so101_new_calib.xml").read_text(encoding="utf-8")
    xml = xml.replace("<worldbody>", f'<visual><global offwidth="{width}" offheight="{height}"/></visual>\n<worldbody>\n{camera_xml}', 1)
    generated = MODEL_DIR / "twin_dessus.xml"  # next to the meshes so that the relative paths resolve
    generated.write_text(xml, encoding="utf-8")
    model = mujoco.MjModel.from_xml_path(str(generated))
    data = mujoco.MjData(model)
    renderer = mujoco.Renderer(model, height, width)
    renderer.enable_segmentation_rendering()
    base = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "base")
    addresses = [model.jnt_qposadr[mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, n)] for n in JOINTS]

    def silhouette(pose, joints):
        x, y, heading = pose
        model.body_pos[base] = (x, y, 0.0)
        half = math.radians(heading) / 2
        model.body_quat[base] = (math.cos(half), 0, 0, math.sin(half))
        angles = joints_to_radians(joints)
        for address, name in zip(addresses, JOINTS):
            data.qpos[address] = angles[name]
        mujoco.mj_forward(model, data)
        renderer.update_scene(data, camera="dessus")
        return renderer.render()[..., 1] == mujoco.mjtObj.mjOBJ_GEOM

    samples = []  # (episode, undistorted real image, joint values)
    for folder in sorted(p for p in DATA.glob("*") if (p / "meta.json").exists()):
        meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
        for i in range(10, meta["frames"], args.stride):
            image = undistort(cv2.imread(str(folder / meta["files"]["dessus"][i])), camera)
            samples.append((folder.name, image, meta["state"][i]))
    if not samples:
        print("Aucun épisode exporté : lancez scripts/export_twin_episode.py d'abord.")
        return 1
    print(f"{len(samples)} images de {len({s[0] for s in samples})} épisodes")
    white_everywhere = np.median(np.stack([white_mask(s[1]) for s in samples]).astype(np.uint8), 0).astype(bool)
    exclude = cv2.dilate(white_everywhere.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    real = [white_mask(s[1]) for s in samples]

    def loss(pose, subset=None):
        picked = range(len(samples)) if subset is None else subset
        return float(np.mean([silhouette_loss(silhouette(pose, samples[k][2]), real[k], exclude) for k in picked]))

    best = (loss(START), START)
    for dx in (-0.04, 0.0, 0.04):
        for dy in (-0.04, 0.0, 0.04):
            for dyaw in (-10.0, 0.0, 10.0):
                pose = START + [dx, dy, dyaw]
                value = loss(pose)
                if value < best[0]:
                    best = (value, pose)
    simplex = best[1] + np.array([[0, 0, 0], [0.01, 0, 0], [0, 0.01, 0], [0, 0, 2.0]])
    result = minimize(loss, best[1], method="Nelder-Mead", options=dict(xatol=1e-4, fatol=1e-5, initial_simplex=simplex))
    pose = result.x
    print(f"pose : x {pose[0]:.4f} m, y {pose[1]:.4f} m, cap {pose[2]:.2f} deg ; perte (1 - IoU) {result.fun:.3f} "
          f"(position de départ {loss(START):.3f})")
    for name in sorted({s[0] for s in samples}):
        subset = [k for k, s in enumerate(samples) if s[0] == name]
        print(f"  {name} : {loss(pose, subset):.3f}")
    OUTPUT.write_text(json.dumps({
        "x_m": round(float(pose[0]), 4), "y_m": round(float(pose[1]), 4), "z_m": 0.0, "yaw_deg": round(float(pose[2]), 2),
        "loss_1_minus_iou": round(float(result.fun), 3), "frames": len(samples),
        "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "note": "pied du bras follower sur le tapis, repère du jumeau (origine = centre de l'ArUco 0)",
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print("écrit :", OUTPUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
