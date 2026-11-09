"""A model trial on the arm, written to a Rerun file while it runs: what the arm did, what the model planned with each
chunk (the path of the gripper tip in 3D and the planned value of every joint), how long each computation took.

`ModelTrace` only logs; scripts/rollout_rerun.py hooks it into LeRobot's synchronous inference (`lerobot-rollout`).
"""

from __future__ import annotations

import numpy as np

from robot_control.rerun_view import cell
from robot_control.rerun_view.kinematics import ArmKinematics
from robot_control.rerun_view.recording import PLAN_COLOUR, JPEG_QUALITY, MEASURE_COLOUR, ORDER_COLOUR, episode_blueprint, series_styles
from robot_control.twin.arm import JOINTS

IMAGE_PREFIX = "observation.images."


class ModelTrace:
    def __init__(self, rec, fps: float = 30.0, image_every: int = 3, camera_names: list[str] | None = None):
        import rerun as rr

        self.rec, self.fps, self.image_every = rec, fps, max(1, image_every)
        cell.log_world(rec)
        scene = cell.load_scene()
        if scene is not None:
            cell.log_mat(rec)
            cell.log_scene_objects(rec, scene)
        self.cameras = cell.load_cameras()
        for name, camera in self.cameras.items():
            cell.log_camera(rec, name, camera)
        self.arm = cell.ArmModel.from_file(rec)
        self.arm.log_model()
        self.kinematics = ArmKinematics(self.arm.base)
        series_styles(rec, with_plan=True)
        rec.log(f"{cell.WORLD}/plan", rr.LineStrips3D.from_fields(colors=[PLAN_COLOUR], radii=0.0015), static=True)
        rec.log(f"{cell.WORLD}/pince/pointe", rr.Points3D.from_fields(colors=[MEASURE_COLOUR], radii=0.006), static=True)
        rec.log(f"{cell.WORLD}/pince_ordre/pointe", rr.Points3D.from_fields(colors=[ORDER_COLOUR], radii=0.004), static=True)
        names = camera_names or sorted(self.cameras)
        rec.send_blueprint(episode_blueprint(names, set(self.cameras) & set(names), plan=True))
        self.chunks = 0

    def _at(self, tick: int) -> None:
        self.rec.set_time(cell.FRAME_TIMELINE, sequence=int(tick))
        self.rec.set_time(cell.TIME_TIMELINE, duration=tick / self.fps)

    def tick(self, tick: int, state, order, images: dict | None = None, seconds: float | None = None) -> None:
        """One control step: the measured joints, the order sent, and (one step out of `image_every`) the pictures."""
        import rerun as rr

        self._at(tick)
        state, order = np.asarray(state, float).ravel(), np.asarray(order, float).ravel()
        self.arm.log_state(state)
        self.rec.log(f"{cell.WORLD}/pince/pointe", rr.Points3D([self.kinematics.tool_point(state)]))
        self.rec.log(f"{cell.WORLD}/pince_ordre/pointe", rr.Points3D([self.kinematics.tool_point(order)]))
        for k, name in enumerate(JOINTS):
            self.rec.log(f"courbes/{name}/ordre", rr.Scalars(order[k]))
            self.rec.log(f"courbes/{name}/mesure", rr.Scalars(state[k]))
            self.rec.log(f"ecart/{name}", rr.Scalars(order[k] - state[k]))
        if seconds is not None:
            self.rec.log("modele/pas_ms", rr.Scalars(seconds * 1000))
        if images and tick % self.image_every == 0:
            for key, picture in images.items():
                name = key.removeprefix(IMAGE_PREFIX)
                entity = f"{cell.camera_entity(name)}/image" if name in self.cameras else f"cameras/{name}"
                self.rec.log(entity, rr.Image(np.asarray(picture)).compress(jpeg_quality=JPEG_QUALITY))

    def chunk(self, tick: int, orders, seconds: float) -> None:
        """A new chunk of orders from the model, computed in `seconds`: its planned tip path, and the planned value of
        every joint at the steps where it will be played (one per tick from now)."""
        import rerun as rr

        orders = np.atleast_2d(np.asarray(orders, float))
        self.chunks += 1
        self._at(tick)
        self.rec.log("modele/calcul_s", rr.Scalars(seconds))
        self.rec.log("evenements", rr.TextLog(f"bloc {self.chunks} : {len(orders)} ordres, calculé en {seconds:.2f} s",
                                              level=rr.TextLogLevel.INFO))
        self.rec.log(f"{cell.WORLD}/plan", rr.LineStrips3D([self.kinematics.tool_points(orders)]))
        ticks = np.arange(tick, tick + len(orders))
        indexes = cell.time_indexes(ticks, ticks / self.fps)
        for k, name in enumerate(JOINTS):
            self.rec.send_columns(f"courbes/{name}/prevu", indexes=indexes, columns=rr.Scalars.columns(scalars=orders[:, k]))


def frame_parts(obs_frame: dict) -> tuple[np.ndarray | None, dict]:
    """(joint values, pictures) of a LeRobot dataset frame (`build_dataset_frame`)."""
    state = obs_frame.get("observation.state")
    images = {k: v for k, v in obs_frame.items() if k.startswith(IMAGE_PREFIX)}
    return (None if state is None else np.asarray(state, float)), images
