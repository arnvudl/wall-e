"""The cell in a Rerun recording: the mat (its real top view), the zones, the box, the calibrated cameras as pinholes,
and the SO-101 from its URDF, moved by the joint values we send.

Frames: the world is the entity "world" (z up, metres, origin at ArUco 0, see twin/camera.py). The URDF's links are
named frames ("base_link", ...); the arm's base_link is tied to the world by its calibrated pose (arm_base.json). A
second arm (the twin) gets its own frame prefix so that both can be shown together.
"""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

from robot_control.rerun_view.kinematics import ARM_FILE, URDF_FILE, urdf_radians
from robot_control.twin.arm import JOINTS
from robot_control.twin.camera import Camera
from robot_control.twin.scene import SCENE_FILE

PROJECT = Path(__file__).resolve().parents[2]
CAMERAS_FILE = PROJECT / "calibration" / "twin" / "cameras.json"
TOP_VIEW_FILE = PROJECT / "calibration" / "twin" / "mat_top_view.png"
WORLD = "world"
IMAGE_PLANE_M = 0.08   # how far from its centre each camera's picture is drawn in 3D
ZONE_COLOURS = {"pick": (70, 140, 255), "exchange": (40, 200, 90)}
ZONE_NAMES = {"pick": "zone de prise", "exchange": "zone d'échange"}
# Indexes shared by every view: the frame number of the episode and the time since its start.
FRAME_TIMELINE, TIME_TIMELINE = "image", "temps"


def camera_entity(name: str) -> str:
    return f"{WORLD}/cameras/{name}"


def log_world(rec) -> None:
    import rerun as rr

    rec.log(WORLD, rr.ViewCoordinates.RIGHT_HAND_Z_UP, static=True)


def log_mat(rec, top_view: Path = TOP_VIEW_FILE, cameras_file: Path = CAMERAS_FILE) -> None:
    """The mat as the top camera sees it, straightened to scale (1 px = 1 mm), laid on z = 0."""
    import rerun as rr

    if not Path(top_view).is_file():
        return
    x0, x1, y0, y1 = json.loads(Path(cameras_file).read_text(encoding="utf-8"))["mat_extent"]
    image = cv2.cvtColor(cv2.imread(str(top_view)), cv2.COLOR_BGR2RGB)
    rec.log(f"{WORLD}/tapis", rr.Mesh3D(
        vertex_positions=[[x0, y1, 0.0], [x1, y1, 0.0], [x1, y0, 0.0], [x0, y0, 0.0]],
        triangle_indices=[[0, 2, 1], [0, 3, 2]],
        vertex_normals=[[0, 0, 1]] * 4,
        vertex_texcoords=[[0, 0], [1, 0], [1, 1], [0, 1]],
        albedo_texture=image,
    ), static=True)


def _rectangle(x, y, z=0.002):
    return [[x[0], y[0], z], [x[1], y[0], z], [x[1], y[1], z], [x[0], y[1], z], [x[0], y[0], z]]


def log_scene_objects(rec, scene: dict) -> None:
    import rerun as rr

    for key, zone in scene["zones"].items():
        rec.log(f"{WORLD}/zones/{key}", rr.LineStrips3D([_rectangle(zone["x"], zone["y"])], colors=[ZONE_COLOURS.get(key, (200, 200, 200))],
                                                        radii=0.0015, labels=[ZONE_NAMES.get(key, key)]), static=True)
    box = scene["box"]
    centre = [(box["x"][0] + box["x"][1]) / 2, (box["y"][0] + box["y"][1]) / 2, box["height"] / 2]
    half = [(box["x"][1] - box["x"][0]) / 2, (box["y"][1] - box["y"][0]) / 2, box["height"] / 2]
    rec.log(f"{WORLD}/poubelle", rr.Boxes3D(centers=[centre], half_sizes=[half], colors=[box["color"]], labels=["poubelle"]), static=True)
    markers = scene["markers"]
    rec.log(f"{WORLD}/aruco", rr.Points3D([[m["x"], m["y"], 0.001] for m in markers], labels=[f"ArUco {m['id']}" for m in markers],
                                          colors=[(20, 20, 20)], radii=0.004), static=True)


def camera_pose(camera: Camera) -> tuple[np.ndarray, np.ndarray]:
    """(centre, 3 x 3 rotation camera -> world) of a calibrated camera; its axes are OpenCV's (x right, y down, z ahead)."""
    return camera.centre, camera.rotation.T


def log_camera(rec, name: str, camera: Camera, static: bool = True) -> None:
    """A calibrated camera as a pinhole in the world: its pictures logged under it are drawn in 3D, and the 3D content
    is projected into its 2D view (the arm over the real picture shows how good the calibration is)."""
    import rerun as rr

    centre, rotation = camera_pose(camera)
    rec.log(camera_entity(name), rr.Transform3D(translation=centre, mat3x3=rotation), static=static)
    rec.log(camera_entity(name), rr.Pinhole(focal_length=float(camera.f), width=camera.width, height=camera.height,
                                            image_plane_distance=IMAGE_PLANE_M), static=True)


def load_cameras(dataset: str | None = None, episode: int | None = None, cameras_file: Path = CAMERAS_FILE) -> dict[str, Camera]:
    """The calibrated cameras; the PC camera is moved now and then, so its pose is the one measured for that episode."""
    from robot_control.twin.store import load_twin_cameras

    if not Path(cameras_file).is_file():
        return {}
    stored = load_twin_cameras(cameras_file)
    cameras = dict(stored.cameras)
    if dataset is not None and episode is not None:
        try:
            cameras["pc"] = stored.moved_camera(dataset, episode)
        except KeyError:
            pass
    return cameras


def load_scene(path: Path = SCENE_FILE) -> dict | None:
    return json.loads(Path(path).read_text(encoding="utf-8")) if Path(path).is_file() else None


class ArmModel:
    """The SO-101 URDF in a recording. `prefix` names the frames and the entities: "" for the real arm, "jumeau" for
    the twin, so both can stand in the same scene."""

    def __init__(self, rec, base: dict, prefix: str = "", urdf: Path = URDF_FILE):
        import rerun as rr

        self.rec, self.base, self.prefix = rec, base, prefix
        self.frame_prefix = f"{prefix}_" if prefix else ""
        self.entity = f"{WORLD}/{prefix or 'bras'}"
        self.tree = rr.urdf.UrdfTree.from_file_path(urdf, self.entity, frame_prefix=self.frame_prefix or None,
                                                    static_transform_entity_path=f"/tf_static/{prefix or 'bras'}")
        self.joints = {j.name: j for j in self.tree.joints() if j.joint_type in ("revolute", "continuous")}
        self.offsets = base.get("joint_offsets_deg", {})

    @classmethod
    def from_file(cls, rec, prefix: str = "", path: Path = ARM_FILE) -> "ArmModel":
        return cls(rec, json.loads(Path(path).read_text(encoding="utf-8")), prefix)

    def log_model(self) -> None:
        import rerun as rr

        self.tree.log_urdf_to_recording(self.rec)
        yaw = float(self.base["yaw_deg"])
        self.rec.log(f"{self.entity}_pied", rr.Transform3D(
            translation=[self.base["x_m"], self.base["y_m"], self.base.get("z_m", 0.0)],
            rotation_axis_angle=rr.RotationAxisAngle(axis=[0, 0, 1], degrees=yaw),
            parent_frame=f"tf#/{WORLD}", child_frame=f"{self.frame_prefix}base_link"), static=True)

    def visual_paths(self) -> list[str]:
        paths = []
        for joint in self.tree.joints():
            for link in {joint.parent_link, joint.child_link}:
                paths += self.tree.get_visual_geometry_paths(link)
        return sorted(set(paths))

    def send_motion(self, states, indexes) -> None:
        """Joint values (N x 6, LeRobot units) at N moments of `indexes` (rerun TimeColumns), in one go per joint."""
        import rerun as rr

        angles = urdf_radians(states, self.offsets)
        for name in JOINTS:
            joint = self.joints.get(name)
            if joint is None:
                continue
            lower, upper = joint.limit_lower, joint.limit_upper
            values = np.clip(angles[name], lower, upper) if upper > lower else angles[name]
            self.rec.send_columns(f"/tf/{self.prefix or 'bras'}/{name}", indexes=indexes,
                                  columns=joint.compute_transform_columns(values.tolist(), clamp=False))

    def log_state(self, state) -> None:
        """One set of joint values at the current time of the recording (live use)."""
        angles = urdf_radians(np.asarray(state, float)[None], self.offsets)
        for name in JOINTS:
            joint = self.joints.get(name)
            if joint is None:
                continue
            value = float(np.clip(angles[name][0], joint.limit_lower, joint.limit_upper))
            self.rec.log(f"/tf/{self.prefix or 'bras'}/{name}", joint.compute_transform(value, clamp=False))


def time_indexes(frames, timestamps):
    import rerun as rr

    return [rr.TimeColumn(FRAME_TIMELINE, sequence=np.asarray(frames, np.int64)),
            rr.TimeColumn(TIME_TIMELINE, duration=np.asarray(timestamps, float))]
