"""Forward kinematics of the SO-101, read from its URDF, in the world frame of the twin (see twin/camera.py).

Rerun draws the arm from the same URDF (its links follow the joint transforms we send), but the gripper tip itself is
needed as numbers: to draw its path over an episode and the path a model plans with each chunk of orders.

LeRobot values -> URDF angles: `twin.arm.joints_to_radians`, after adding the joint zero offsets measured by
`scripts/fit_arm_pose.py` (calibration/twin/arm_base.json). The tip is the URDF `gripper_frame_link`, moved by the
measured tool offset, exactly as `twin.sim.TwinSim.tool_point` does with the MuJoCo site.
"""

from __future__ import annotations

import json
import math
import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from robot_control.twin.arm import GRIPPER_CLOSED_DEG, GRIPPER_DEG_PER_PERCENT, JOINTS

PROJECT = Path(__file__).resolve().parents[2]
URDF_FILE = PROJECT / "robot_control_data" / "so101_model_src" / "SO-ARM100" / "Simulation" / "SO101" / "so101_new_calib.urdf"
ARM_FILE = PROJECT / "calibration" / "twin" / "arm_base.json"
TOOL_LINK = "gripper_frame_link"


def _rotation_rpy(roll: float, pitch: float, yaw: float) -> np.ndarray:
    cr, sr, cp, sp, cy, sy = math.cos(roll), math.sin(roll), math.cos(pitch), math.sin(pitch), math.cos(yaw), math.sin(yaw)
    return np.array([
        [cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr],
        [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr],
        [-sp, cp * sr, cp * cr],
    ])


def _rotations_about(axis: np.ndarray, angles: np.ndarray) -> np.ndarray:
    """N x 3 x 3 rotations of `angles` (radians) about a unit axis (Rodrigues)."""
    x, y, z = axis / np.linalg.norm(axis)
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    s, c = np.sin(angles)[:, None, None], np.cos(angles)[:, None, None]
    return np.eye(3) + s * k + (1 - c) * (k @ k)


def world_from_base(base: dict) -> np.ndarray:
    """4 x 4 pose of the arm's base_link in the world: a turn of `yaw_deg` about z, then the move (x_m, y_m, z_m)."""
    yaw = math.radians(base["yaw_deg"])
    matrix = np.eye(4)
    matrix[:3, :3] = _rotation_rpy(0.0, 0.0, yaw)
    matrix[:3, 3] = [base["x_m"], base["y_m"], base.get("z_m", 0.0)]
    return matrix


@dataclass(frozen=True)
class _Joint:
    name: str
    kind: str
    child: str
    origin: np.ndarray  # 4 x 4, parent link -> joint frame at zero
    axis: np.ndarray


def _read_chain(urdf: Path, tip: str) -> list[_Joint]:
    """The joints from the root link down to `tip`, in order."""
    root = ElementTree.parse(urdf).getroot()
    by_child = {}
    for element in root.findall("joint"):
        origin = element.find("origin")
        xyz = [float(v) for v in (origin.get("xyz", "0 0 0") if origin is not None else "0 0 0").split()]
        rpy = [float(v) for v in (origin.get("rpy", "0 0 0") if origin is not None else "0 0 0").split()]
        matrix = np.eye(4)
        matrix[:3, :3] = _rotation_rpy(*rpy)
        matrix[:3, 3] = xyz
        axis_element = element.find("axis")
        axis = np.array([float(v) for v in (axis_element.get("xyz") if axis_element is not None else "1 0 0").split()])
        child = element.find("child").get("link")
        by_child[child] = (element.find("parent").get("link"), _Joint(element.get("name"), element.get("type"), child, matrix, axis))
    chain, link = [], tip
    while link in by_child:
        parent, joint = by_child[link]
        chain.append(joint)
        link = parent
    chain = chain[::-1]
    if chain and chain[-1].child == TOOL_LINK:
        # The tool offset was measured in the frame of the MuJoCo site "gripperframe", which is turned 90 degrees about y
        # (quat 0.707 0 0.707 0), where the URDF dummy link is turned 180 degrees: same point, other axes.
        last = chain[-1]
        origin = last.origin.copy()
        origin[:3, :3] = _rotation_rpy(0.0, math.pi / 2, 0.0)
        chain[-1] = _Joint(last.name, last.kind, last.child, origin, last.axis)
    return chain


def urdf_radians(states: np.ndarray, offsets_deg: dict) -> dict[str, np.ndarray]:
    """LeRobot values (N x 6: five joints in degrees, gripper 0-100) -> URDF joint name -> N angles in radians."""
    states = np.atleast_2d(np.asarray(states, float))
    angles = {name: np.radians(states[:, k] + offsets_deg.get(name, 0.0)) for k, name in enumerate(JOINTS[:5])}
    angles["gripper"] = np.radians(GRIPPER_CLOSED_DEG + GRIPPER_DEG_PER_PERCENT * states[:, 5])
    return angles


class ArmKinematics:
    """Gripper tip of the follower arm, in the twin's world frame, for LeRobot joint values."""

    def __init__(self, base: dict, urdf: Path = URDF_FILE):
        self.base = base
        self.offsets = base.get("joint_offsets_deg", {})
        self.tool_offset = np.asarray(base.get("tool_offset_m", [0.0, 0.0, 0.0]), float)
        self.world_from_base = world_from_base(base)
        self.chain = _read_chain(Path(urdf), TOOL_LINK)

    @classmethod
    def from_file(cls, path: Path = ARM_FILE, urdf: Path = URDF_FILE) -> "ArmKinematics":
        return cls(json.loads(Path(path).read_text(encoding="utf-8")), urdf)

    def tool_poses(self, states) -> np.ndarray:
        """N x 4 x 4 world poses of the tool link (without the tool offset)."""
        angles = urdf_radians(states, self.offsets)
        count = len(next(iter(angles.values())))
        pose = np.repeat(self.world_from_base[None], count, 0)
        for joint in self.chain:
            pose = pose @ joint.origin
            if joint.kind in ("revolute", "continuous"):
                turn = np.repeat(np.eye(4)[None], count, 0)
                turn[:, :3, :3] = _rotations_about(joint.axis, angles[joint.name])
                pose = pose @ turn
        return pose

    def tool_points(self, states) -> np.ndarray:
        """N x 3 gripper tips (between the jaws), metres, world frame."""
        poses = self.tool_poses(states)
        return poses[:, :3, 3] + poses[:, :3, :3] @ self.tool_offset

    def tool_point(self, state) -> np.ndarray:
        return self.tool_points(np.asarray(state, float)[None])[0]
