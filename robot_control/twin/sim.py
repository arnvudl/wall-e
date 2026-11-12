"""The cell as a MuJoCo scene: the SO-101 on the mat, the three calibrated cameras, the pieces. It renders what the real
cameras would see and reads back the joint values, so that a policy can be tried without the arm.

Everything comes from files that the rest of the twin already uses: calibration/twin/scene.json (the cell),
cameras.json (the cameras) and arm_base.json (where the arm stands and the zero of its joints). Kinematics only: no
physics; the arm follows the orders as the real servos do (see servo.py).
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

import cv2
import numpy as np

from robot_control.twin.arm import GRIPPER_CLOSED_DEG, GRIPPER_DEG_PER_PERCENT, JOINTS, joints_to_radians
from robot_control.twin.camera import Camera
from robot_control.twin.fit import distort
from robot_control.twin.look import load_looks
from robot_control.twin.plates import composite
from robot_control.twin.scene import SCENE_FILE, load_scene, write_scene_assets
from robot_control.twin.store import load_twin_cameras

PROJECT = Path(__file__).resolve().parents[2]
MODEL_DIR = PROJECT / "robot_control_data" / "so101_model_src" / "SO-ARM100" / "Simulation" / "SO101"
CAMERAS_FILE = PROJECT / "calibration" / "twin" / "cameras.json"
ARM_FILE = PROJECT / "calibration" / "twin" / "arm_base.json"
CAMERA_NAMES = ("dessus", "pc", "paysage")
PRINTED_PART = "1 0.82 0.12 1"          # the yellow of the CAD export; the real arm is white
WHITE = "0.93 0.93 0.91 1"
IMAGE_SIZE = (640, 360)
PLATES_DIR = PROJECT / "robot_control_data" / "twin_plates"
LOOK_FILE = PROJECT / "calibration" / "twin" / "look.json"


def _rgba(colour, alpha=1.0) -> str:
    return " ".join(f"{c / 255:.4f}" for c in colour) + f" {alpha}"


def _prism(outline: list[tuple[float, float]], height: float) -> tuple[str, str]:
    """Vertices and triangles (MJCF strings) of a prism over a star-shaped outline, from z = 0 to `height`."""
    n = len(outline)
    vertices = [(x, y, 0.0) for x, y in outline] + [(x, y, height) for x, y in outline] + [(0, 0, 0), (0, 0, height)]
    bottom, top = 2 * n, 2 * n + 1
    faces = []
    for k in range(n):
        j = (k + 1) % n
        faces += [(bottom, j, k), (top, n + k, n + j), (k, j, n + j), (k, n + j, n + k)]
    return " ".join(f"{v:.6f}" for p in vertices for v in p), " ".join(str(i) for f in faces for i in f)


def piece_outline(shape: dict, kind: str) -> list[tuple[float, float]]:
    if kind == "circle":
        r = shape["diameter"] / 2
        return [(r * math.cos(2 * math.pi * k / 40), r * math.sin(2 * math.pi * k / 40)) for k in range(40)]
    if kind == "hexagon":
        r = shape["circumradius"]
        return [(r * math.cos(math.pi * k / 3), r * math.sin(math.pi * k / 3)) for k in range(6)]
    if kind == "triangle":
        r = shape["side"] / math.sqrt(3)
        return [(r * math.cos(math.pi / 2 + 2 * math.pi * k / 3), r * math.sin(math.pi / 2 + 2 * math.pi * k / 3)) for k in range(3)]
    points = []
    for k in range(10):
        r = shape["outer_radius"] * (shape["inner_ratio"] if k % 2 else 1.0)
        points.append((r * math.cos(math.pi / 2 + k * math.pi / 5), r * math.sin(math.pi / 2 + k * math.pi / 5)))
    return points


def build_mjcf(scene: dict, cameras: dict[str, Camera], arm: dict, assets_dir: Path) -> str:
    """The MJCF text of the whole cell: the robot's own file with the scene, the cameras and the lights added."""
    xml = (MODEL_DIR / "so101_new_calib.xml").read_text(encoding="utf-8")
    xml = xml.replace('meshdir="assets"', f'meshdir="{(MODEL_DIR / "assets").as_posix()}"')
    xml = xml.replace(f'rgba="{PRINTED_PART}"', f'rgba="{WHITE}"')
    half = math.radians(arm["yaw_deg"]) / 2
    xml = xml.replace('<body name="base" pos="0 0 0" quat="1 0 0 0"',
                      f'<body name="base" pos="{arm["x_m"]} {arm["y_m"]} {arm.get("z_m", 0.0)}" '
                      f'quat="{math.cos(half)} 0 0 {math.sin(half)}"')

    assets, bodies = [], []
    # Flat, unlit-looking surfaces: the cameras of the real cell see an evenly lit table.
    flat = 'specular="0" shininess="0" emission="1"'
    assets.append(f'<texture name="mat_tex" type="2d" file="{(assets_dir / "mat.png").as_posix()}"/>')
    assets.append(f'<material name="mat_mat" texture="mat_tex" {flat}/>')
    table, mat = scene["table"], scene["mat"]
    assets.append(f'<material name="table_mat" rgba="{_rgba(table["color"])}" {flat}/>')
    cx, cy = (table["x"][0] + table["x"][1]) / 2, (table["y"][0] + table["y"][1]) / 2
    bodies.append(f'<geom name="table" type="box" pos="{cx} {cy} {table["top_z"] - 0.02}" '
                  f'size="{(table["x"][1] - table["x"][0]) / 2} {(table["y"][1] - table["y"][0]) / 2} 0.02" material="table_mat" contype="0" conaffinity="0"/>')
    mx, my = (mat["x"][0] + mat["x"][1]) / 2, (mat["y"][0] + mat["y"][1]) / 2
    bodies.append(f'<geom name="mat_body" type="box" pos="{mx} {my} {-mat["thickness"] / 2}" '
                  f'size="{(mat["x"][1] - mat["x"][0]) / 2} {(mat["y"][1] - mat["y"][0]) / 2} {mat["thickness"] / 2}" rgba="{_rgba(mat["color"])}" contype="0" conaffinity="0"/>')
    bodies.append(f'<geom name="mat_top" type="plane" pos="{mx} {my} 0.0001" '
                  f'size="{(mat["x"][1] - mat["x"][0]) / 2} {(mat["y"][1] - mat["y"][0]) / 2} 0.01" material="mat_mat" contype="0" conaffinity="0"/>')
    for k, tape in enumerate(scene["tapes"]):
        tx, ty = (tape["x"][0] + tape["x"][1]) / 2, (tape["y"][0] + tape["y"][1]) / 2
        assets.append(f'<material name="tape{k}" rgba="{_rgba(tape["color"])}" {flat}/>')
        bodies.append(f'<geom type="box" pos="{tx} {ty} 0.0003" size="{(tape["x"][1] - tape["x"][0]) / 2} {(tape["y"][1] - tape["y"][0]) / 2} 0.0001" '
                      f'material="tape{k}" contype="0" conaffinity="0"/>')
    for marker in scene["markers"]:
        side = marker["size"] + 2 * marker["border"]
        assets.append(f'<texture name="marker{marker["id"]}_tex" type="2d" file="{(assets_dir / f"marker_{marker["id"]}.png").as_posix()}"/>')
        assets.append(f'<material name="marker{marker["id"]}" texture="marker{marker["id"]}_tex" {flat}/>')
        bodies.append(f'<geom type="plane" pos="{marker["x"]} {marker["y"]} 0.0005" euler="0 0 {marker["yaw"]}" '
                      f'size="{side / 2} {side / 2} 0.01" material="marker{marker["id"]}" contype="0" conaffinity="0"/>')
    box = scene["box"]
    assets.append(f'<material name="box_mat" rgba="{_rgba(box["color"])}" specular="0" shininess="0"/>')
    wall = box["wall"]
    (bx0, bx1), (by0, by1), height = box["x"], box["y"], box["height"]
    for name, x, y, sx, sy, z, sz in (
        ("bottom", (bx0 + bx1) / 2, (by0 + by1) / 2, (bx1 - bx0) / 2, (by1 - by0) / 2, wall / 2, wall / 2),
        ("front", (bx0 + bx1) / 2, by0 + wall / 2, (bx1 - bx0) / 2, wall / 2, height / 2, height / 2),
        ("back", (bx0 + bx1) / 2, by1 - wall / 2, (bx1 - bx0) / 2, wall / 2, height / 2, height / 2),
        ("left", bx0 + wall / 2, (by0 + by1) / 2, wall / 2, (by1 - by0) / 2, height / 2, height / 2),
        ("right", bx1 - wall / 2, (by0 + by1) / 2, wall / 2, (by1 - by0) / 2, height / 2, height / 2),
    ):
        bodies.append(f'<geom name="box_{name}" type="box" pos="{x} {y} {z}" size="{sx} {sy} {sz}" material="box_mat" contype="0" conaffinity="0"/>')

    # The pieces: one body per shape, moved by the simulator (mocap), parked below the table when not in use.
    for kind, shape in scene["piece_shapes"].items():
        vertices, faces = _prism(piece_outline(shape, kind), scene["piece_height"])
        assets.append(f'<mesh name="piece_{kind}" vertex="{vertices}" face="{faces}"/>')
        assets.append(f'<material name="piece_{kind}" rgba="{_rgba(shape["color"])}" specular="0.1" shininess="0.1"/>')
        bodies.append(f'<body name="piece_{kind}" mocap="true" pos="0 0 -5"><geom type="mesh" mesh="piece_{kind}" '
                      f'material="piece_{kind}" contype="0" conaffinity="0"/></body>')

    for name in CAMERA_NAMES:
        camera = cameras[name]
        rotation = camera.rotation
        bodies.append(f'<camera name="{name}" pos="{" ".join(f"{v:.6f}" for v in camera.centre)}" '
                      f'xyaxes="{" ".join(f"{v:.6f}" for v in rotation[0])} {" ".join(f"{-v:.6f}" for v in rotation[1])}" '
                      f'fovy="{math.degrees(2 * math.atan(camera.height / 2 / camera.f)):.6f}"/>')
    bodies.append('<light directional="true" pos="0.3 -0.3 2" dir="0 0 -1" diffuse="0.7 0.7 0.7" specular="0 0 0" castshadow="false"/>')

    visual = (f'<visual><global offwidth="{IMAGE_SIZE[0]}" offheight="{IMAGE_SIZE[1]}"/>'
              '<headlight ambient="0.45 0.45 0.45" diffuse="0.35 0.35 0.35" specular="0 0 0"/></visual>')
    xml = xml.replace("<worldbody>", visual + "\n  <asset>" + "".join(assets) + "</asset>\n  <worldbody>\n    " + "\n    ".join(bodies), 1)
    return xml


class TwinSim:
    """The cell in MuJoCo. `state` values are in LeRobot units (five joints in degrees, gripper 0-100)."""

    def __init__(self, work_dir: Path | None = None, scene: dict | None = None, cameras: dict[str, Camera] | None = None,
                 arm: dict | None = None, plates_dir: Path | None = PLATES_DIR):
        import tempfile

        import mujoco

        self._mujoco = mujoco
        self.scene = scene or load_scene(SCENE_FILE)
        self.cameras = dict(cameras or load_twin_cameras(CAMERAS_FILE).cameras)
        self.arm = arm or json.loads(ARM_FILE.read_text(encoding="utf-8"))
        self.work_dir = Path(work_dir) if work_dir else Path(tempfile.mkdtemp(prefix="twin_sim_"))
        assets = self.work_dir / "assets"
        write_scene_assets(self.scene, assets)
        path = self.work_dir / "twin.xml"
        path.write_text(build_mjcf(self.scene, self.cameras, self.arm, assets), encoding="utf-8")
        self.model = mujoco.MjModel.from_xml_path(str(path))
        self.data = mujoco.MjData(self.model)
        self._renderer = mujoco.Renderer(self.model, IMAGE_SIZE[1], IMAGE_SIZE[0])
        names = mujoco.mjtObj
        self._joint_address = [self.model.jnt_qposadr[mujoco.mj_name2id(self.model, names.mjOBJ_JOINT, n)] for n in JOINTS]
        self._site = mujoco.mj_name2id(self.model, names.mjOBJ_SITE, "gripperframe")
        self._offsets = np.array([self.arm.get("joint_offsets_deg", {}).get(n, 0.0) for n in JOINTS[:5]])
        self._tool = np.array(self.arm.get("tool_offset_m", [0.0, 0.0, 0.0]))
        self._pieces = {k: self.model.body_mocapid[mujoco.mj_name2id(self.model, names.mjOBJ_BODY, f"piece_{k}")]
                        for k in self.scene["piece_shapes"]}
        self._dynamic_geoms = self._find_moving_geoms()
        self.plates = self._load_plates(plates_dir) if plates_dir else {}
        self.looks = load_looks(LOOK_FILE)
        pc_file = Path(plates_dir) / "pc_camera.json" if plates_dir else None
        if pc_file is not None and pc_file.is_file() and self.plates:      # the PC plate was taken with that pose of the camera
            self.set_camera("pc", Camera.from_dict(json.loads(pc_file.read_text(encoding="utf-8"))))
        self.fixed_pieces: dict = {}
        self.set_state([0.0] * 6)

    def _find_moving_geoms(self) -> np.ndarray:
        """The geoms of the arm and of the pieces: what moves, and so what is drawn over the real background."""
        mj = self._mujoco
        base = mj.mj_name2id(self.model, mj.mjtObj.mjOBJ_BODY, "base")
        ids = []
        for geom in range(self.model.ngeom):
            body = self.model.geom_bodyid[geom]
            chain = [body]
            while chain[-1] != 0:
                chain.append(self.model.body_parentid[chain[-1]])
            is_arm = base in chain
            is_piece = mj.mj_id2name(self.model, mj.mjtObj.mjOBJ_BODY, body).startswith("piece_")
            if is_arm or is_piece:
                ids.append(geom)
        return np.array(ids)

    @staticmethod
    def _load_plates(folder: Path) -> dict:
        plates = {}
        for name in CAMERA_NAMES:
            image, known = Path(folder) / f"{name}.png", Path(folder) / f"{name}_known.png"
            if image.is_file() and known.is_file():
                plates[name] = (cv2.imread(str(image)), cv2.imread(str(known), cv2.IMREAD_GRAYSCALE) > 127)
        return plates

    # --- the arm -----------------------------------------------------------------------------------------------------------
    def set_state(self, values) -> None:
        values = np.asarray(values, float)
        angles = joints_to_radians(np.r_[values[:5] + self._offsets, values[5]])
        for address, name in zip(self._joint_address, JOINTS):
            self.data.qpos[address] = angles[name]
        self._mujoco.mj_forward(self.model, self.data)

    def state(self) -> np.ndarray:
        q = np.array([self.data.qpos[a] for a in self._joint_address])
        return np.r_[np.degrees(q[:5]) - self._offsets, (math.degrees(q[5]) - GRIPPER_CLOSED_DEG) / GRIPPER_DEG_PER_PERCENT]

    def tool_point(self) -> np.ndarray:
        """The tip of the gripper (between the jaws), in the twin's world frame."""
        return self.data.site_xpos[self._site] + self.data.site_xmat[self._site].reshape(3, 3) @ self._tool

    # --- the pieces ---------------------------------------------------------------------------------------------------------
    def place_piece(self, shape: str, xy, z: float = 0.0, yaw: float = 0.0) -> None:
        """Show the piece of that shape there. The others stay where `fixed_pieces` ({shape: (x, y)}) puts them, or are
        parked under the table (the default: one piece at a time)."""
        for kind, mocap in self._pieces.items():
            if kind == shape:
                position = (xy[0], xy[1], z)
            elif kind in self.fixed_pieces:
                position = (self.fixed_pieces[kind][0], self.fixed_pieces[kind][1], 0.0)
            else:
                position = (0, 0, -5)
            self.data.mocap_pos[mocap] = position
            half = (yaw if kind == shape else 0.0) / 2
            self.data.mocap_quat[mocap] = (math.cos(half), 0, 0, math.sin(half))
        self._mujoco.mj_forward(self.model, self.data)

    def place_pieces(self, pieces: dict) -> None:
        """Show several pieces at once: {shape: (x, y)}; the others are parked."""
        for kind, mocap in self._pieces.items():
            xy = pieces.get(kind)
            self.data.mocap_pos[mocap] = (0, 0, -5) if xy is None else (xy[0], xy[1], 0.0)
        self._mujoco.mj_forward(self.model, self.data)

    # --- the cameras --------------------------------------------------------------------------------------------------------
    def set_camera(self, name: str, camera: Camera) -> None:
        """Move a camera (the PC camera is not in the same place from one series of episodes to the next)."""
        self.cameras[name] = camera
        index = self._mujoco.mj_name2id(self.model, self._mujoco.mjtObj.mjOBJ_CAMERA, name)
        rotation = camera.rotation
        self.model.cam_pos[index] = camera.centre
        xaxis, yaxis = rotation[0], -rotation[1]
        zaxis = np.cross(xaxis, yaxis)
        matrix = np.stack([xaxis, yaxis, zaxis], 1).ravel()
        quaternion = np.zeros(4)
        self._mujoco.mju_mat2Quat(quaternion, matrix)
        self.model.cam_quat[index] = quaternion
        self._mujoco.mj_forward(self.model, self.data)

    def _as_the_camera_sees_it(self, image: np.ndarray, name: str, interpolation=cv2.INTER_LINEAR) -> np.ndarray:
        # MuJoCo puts the principal point at W/2 between pixels, the calibration at pixel W/2 (OpenCV): half a pixel apart.
        shifted = cv2.warpAffine(image, np.float32([[1, 0, 0.5], [0, 1, 0.5]]), IMAGE_SIZE, flags=interpolation)
        return distort(shifted, self.cameras[name])

    def moving_masks(self) -> dict[str, np.ndarray]:
        """Per camera, the pixels covered by the arm or a piece (True), in the picture the real camera would record."""
        masks = {}
        self._renderer.enable_segmentation_rendering()
        try:
            for name in CAMERA_NAMES:
                self._renderer.update_scene(self.data, camera=name)
                seg = self._renderer.render()
                moving = np.isin(seg[..., 0], self._dynamic_geoms) & (seg[..., 1] == self._mujoco.mjtObj.mjOBJ_GEOM)
                masks[name] = self._as_the_camera_sees_it(moving.astype(np.uint8) * 255, name) > 127
        finally:
            self._renderer.disable_segmentation_rendering()
        return masks

    def render(self, plates: bool = True) -> dict[str, np.ndarray]:
        """The three images (BGR, 640 x 360) as the real cameras would record them, lens distortion included. With real
        background plates (see plates.py) only the arm and the piece are drawn over the photo of the empty cell."""
        images = {}
        for name in CAMERA_NAMES:
            self._renderer.update_scene(self.data, camera=name)
            images[name] = self._as_the_camera_sees_it(cv2.cvtColor(self._renderer.render(), cv2.COLOR_RGB2BGR), name)
        if plates and self.plates:
            masks = self.moving_masks()
            for name, (plate, known) in self.plates.items():
                drawn = self.looks[name].apply(images[name]) if name in self.looks else images[name]
                images[name] = composite(drawn, masks[name], plate, known)
        return images
