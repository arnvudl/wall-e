r"""Place the follower arm in the twin from the pieces it grasped: base pose on the mat, zero of each joint, tool point.

For each recorded episode it finds when the gripper closed on the piece and when it let go (gripper signal), and where the
piece was at the start and at the end (top camera). At those moments the tip of the gripper must be on the piece: a 3D
constraint that fixes the base pose and the offset between LeRobot's joint zeros and the 3D model's zeros. Nothing is moved.

Usage (PowerShell, from the repo; needs MuJoCo and the SO-101 model, see CHANGELOG):
  .venv\Scripts\python.exe scripts\fit_arm_pose.py [--datasets CERCLE_V2 HEX_V2 STAR_V2 TRIANGLE_V2] [--hold-out TRIANGLE_V2]
Fits on the datasets that are not held out, reports the error on the held-out ones, then refits on everything and writes
calibration/twin/arm_base.json. Takes a minute or two (decoding the first and last image of each episode).
"""
import argparse
import json
import math
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from robot_control.twin.arm import JOINTS, joints_to_radians  # noqa: E402
from robot_control.twin.grasps import GREEN, ORANGE, RED, YELLOW, GraspPoint, fit_arm_pose, grasp_frames, piece_position  # noqa: E402
from robot_control.twin.store import load_twin_cameras  # noqa: E402

PROJECT = Path(__file__).resolve().parents[1]
MODEL_DIR = PROJECT / "robot_control_data" / "so101_model_src" / "SO-ARM100" / "Simulation" / "SO101"
OUTPUT = PROJECT / "calibration" / "twin" / "arm_base.json"
ROOT = Path.home() / ".cache" / "huggingface" / "lerobot" / "helmo-ia"
COLOURS = {"CERCLE_V2": ORANGE, "HEX_V2": YELLOW, "STAR_V2": GREEN, "TRIANGLE_V2": RED}
PIECE_CENTRE_Z = 0.0067  # metres: the pieces are about 13 mm high
START = np.array([0.28, 0.02, -90.0, 0, 0, 0, 0, 0, 0, 0, 0])


def grasp_points(dataset_name: str, camera) -> list[GraspPoint]:
    from lerobot.datasets import LeRobotDataset

    dataset = LeRobotDataset(f"helmo-ia/so101_{dataset_name}", root=ROOT / f"so101_{dataset_name}")
    episodes = np.array(dataset.hf_dataset["episode_index"])
    colour = COLOURS[dataset_name]

    def top_image(index):
        tensor = dataset[int(index)]["observation.images.dessus"]
        return (tensor.permute(1, 2, 0).numpy() * 255).astype(np.uint8)[:, :, ::-1].copy()

    points = []
    for episode in np.unique(episodes):
        indices = np.where(episodes == episode)[0]
        rows = dataset.hf_dataset.select(indices.tolist())
        state = np.stack([np.asarray(v, float) for v in rows["observation.state"]])
        action = np.stack([np.asarray(v, float) for v in rows["action"]])
        frames = grasp_frames(state, action)
        if frames is None:
            continue
        start = piece_position(top_image(indices[0]), camera, colour, PIECE_CENTRE_Z)
        end = piece_position(top_image(indices[-1]), camera, colour, PIECE_CENTRE_Z)
        for frame, xy in ((frames[0], start), (frames[1], end)):
            if xy is not None:
                points.append(GraspPoint(state[frame], np.array([xy[0], xy[1], PIECE_CENTRE_Z])))
    return points


def make_forward():
    import mujoco

    model = mujoco.MjModel.from_xml_path(str(MODEL_DIR / "so101_new_calib.xml"))
    data = mujoco.MjData(model)
    base = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, "base")
    site = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_SITE, "gripperframe")
    addresses = [model.jnt_qposadr[mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_JOINT, n)] for n in JOINTS]

    def forward(theta, state):
        model.body_pos[base] = (theta[0], theta[1], 0.0)
        half = math.radians(theta[2]) / 2
        model.body_quat[base] = (math.cos(half), 0, 0, math.sin(half))
        angles = np.radians(np.asarray(state[:5], float) + theta[3:8])
        for address, value in zip(addresses[:5], angles):
            data.qpos[address] = value
        data.qpos[addresses[5]] = joints_to_radians(state)["gripper"]
        mujoco.mj_forward(model, data)
        return data.site_xpos[site] + data.site_xmat[site].reshape(3, 3) @ theta[8:11]

    return forward


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--datasets", nargs="+", default=list(COLOURS))
    parser.add_argument("--hold-out", nargs="*", default=["TRIANGLE_V2"], help="datasets only used to check the fit")
    args = parser.parse_args()

    camera = load_twin_cameras(PROJECT / "calibration" / "twin" / "cameras.json").cameras["dessus"]
    points = {}
    for name in args.datasets:
        if (ROOT / f"so101_{name}").exists():
            points[name] = grasp_points(name, camera)
            print(f"{name} : {len(points[name]) // 2} saisies exploitables ({len(points[name])} points)")
    forward = make_forward()
    train = [p for n, ps in points.items() if n not in args.hold_out for p in ps]
    fit = fit_arm_pose(train, forward, START)
    print(f"ajustement sur {len(train)} points : erreur {fit.rms_before_mm:.1f} mm -> {fit.rms_mm:.1f} mm")
    for name in args.hold_out:
        if name in points and points[name]:
            check = fit_arm_pose(points[name], forward, fit.theta, offset_sigma_deg=1e9, tool_sigma_m=1e9)
            error = float(np.sqrt(np.mean([(forward(fit.theta, p.state) - p.target) ** 2 for p in points[name]])) * 1000)
            print(f"  jeu non utilisé {name} : {error:.1f} mm (avec la pose de départ : {check.rms_before_mm:.1f} mm)")

    everything = [p for ps in points.values() for p in ps]
    final = fit_arm_pose(everything, forward, fit.theta)
    theta = final.theta
    print(f"ajustement final sur {len(everything)} points : {final.rms_mm:.1f} mm")
    print("décalages des articulations (deg) :", dict(zip(JOINTS[:5], theta[3:8].round(2))))
    OUTPUT.write_text(json.dumps({
        "x_m": round(float(theta[0]), 4), "y_m": round(float(theta[1]), 4), "z_m": 0.0, "yaw_deg": round(float(theta[2]), 2),
        "joint_offsets_deg": {n: round(float(v), 2) for n, v in zip(JOINTS[:5], theta[3:8])},
        "tool_offset_m": [round(float(v), 4) for v in theta[8:11]],
        "rms_mm": round(final.rms_mm, 1), "points": len(everything),
        "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "note": "pied du bras follower et zéros des articulations dans le repère du jumeau (origine = centre de l'ArUco 0) ; "
                "à ajouter aux valeurs LeRobot avant de les donner au modèle 3D",
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print("écrit :", OUTPUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
