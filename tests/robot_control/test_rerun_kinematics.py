"""The arm seen in Rerun must stand where the twin puts it: the forward kinematics read from the URDF must give the same
gripper tip as the MuJoCo twin (same model file, same base pose, same joint offsets)."""

import json

import numpy as np
import pytest

from robot_control.rerun_view.kinematics import ArmKinematics, URDF_FILE, world_from_base

pytestmark = pytest.mark.skipif(not URDF_FILE.is_file(), reason="modèle du SO-101 absent")

BASE = {"x_m": 0.27, "y_m": 0.035, "z_m": 0.0, "yaw_deg": -96.5,
        "joint_offsets_deg": {"shoulder_lift": 3.56, "elbow_flex": 2.33, "wrist_flex": -12.04},
        "tool_offset_m": [-0.0099, -0.0106, 0.0138]}
STATES = [
    [0.0, -105.0, 95.0, 65.0, 0.0, 0.5],
    [20.0, -40.0, 30.0, 70.0, -10.0, 30.0],
    [-35.0, 10.0, -20.0, 40.0, 60.0, 80.0],
]


def test_the_base_transform_is_a_turn_about_z_then_a_move():
    matrix = world_from_base({"x_m": 1.0, "y_m": 2.0, "z_m": 0.5, "yaw_deg": 90.0})
    assert np.allclose(matrix @ [1.0, 0.0, 0.0, 1.0], [1.0, 3.0, 0.5, 1.0])


def test_the_tip_follows_the_base():
    still = ArmKinematics({**BASE, "x_m": 0.0, "y_m": 0.0})
    moved = ArmKinematics({**BASE, "x_m": 0.1, "y_m": -0.2})
    assert np.allclose(moved.tool_point(STATES[1]) - still.tool_point(STATES[1]), [0.1, -0.2, 0.0])


def test_many_states_at_once_match_one_by_one():
    arm = ArmKinematics(BASE)
    together = arm.tool_points(np.array(STATES))
    assert np.allclose(together, [arm.tool_point(s) for s in STATES])


def test_the_tip_is_the_one_of_the_mujoco_twin(tmp_path):
    pytest.importorskip("mujoco")
    from robot_control.twin.sim import MODEL_DIR, TwinSim

    if not (MODEL_DIR / "so101_new_calib.xml").is_file():
        pytest.skip("modèle MuJoCo absent")
    sim = TwinSim(work_dir=tmp_path, arm=BASE, plates_dir=None)
    arm = ArmKinematics(BASE)
    for state in STATES:
        sim.set_state(state)
        assert np.linalg.norm(arm.tool_point(state) - sim.tool_point()) < 1e-3, state


def test_the_calibrated_base_is_read_from_the_repository():
    from robot_control.rerun_view.kinematics import ARM_FILE

    arm = ArmKinematics.from_file(ARM_FILE)
    assert arm.base == json.loads(ARM_FILE.read_text(encoding="utf-8"))
