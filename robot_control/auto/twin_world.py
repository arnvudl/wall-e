"""The automatic mode in the digital twin: the same controller, with a simulated cell instead of the real one.

`TwinWorld` is both the source (the simulated top camera) and the runner (the simulated arm driven by the model through the
v2 loop: erased pictures, target posture, grasp watch, drop path back to rest). It lets the whole cycle be tried without the
arm, in sync or async mode. Pieces are the four nominal shapes, at most one of each, all conform (the twin has no
defective piece to draw).
"""

from __future__ import annotations

import time
from pathlib import Path

import cv2
import numpy as np

from robot_control.auto.controller import RunResult
from robot_control.target.finish import DEFAULT_FINISH_MODE
from robot_control.target.trial import REST, V2Trial, choose_drop

ROOT = Path(__file__).resolve().parents[2]
VIEWS = ("dessus", "pc", "paysage")


class V2Policy:
    """What `twin.rollout.Rollout.run` calls at each step: the model until the grasp, then the recorded drop path."""

    def __init__(self, scheduler, trial: V2Trial):
        self.scheduler, self.trial, self.tick = scheduler, trial, 0

    def reset(self) -> None:
        self.scheduler.reset()

    @property
    def finished(self) -> bool:
        return self.trial.phase == "fini"

    def act(self, observation):
        self.tick += 1
        trial = self.trial
        if trial.phase == "modele":
            order = self.scheduler.act(observation)
            return None if order is None else trial.after_model(self.tick, observation.state, order)
        if trial.phase == "fin":                     # v4: the end of the grasp is computed, the model is not asked
            return trial.finish_step(self.tick, observation.state)
        if trial.phase in ("depose", "retour"):
            return trial.next_order()
        return trial.path[-1]


class TwinWorld:
    def __init__(self, model: str, pieces: dict, mode: str = "sync", noise: float = 1.0, latency_s: float = 0.45,
                 device: str = "cuda", grasp_timeout_s: float = 25.0, near_noise: float | None = None):
        from robot_control.modes.target_prep import TRANSLATOR_FILE
        from robot_control.rerun_view.kinematics import ArmKinematics
        from robot_control.target.drops import load_paths
        from robot_control.target.translator import Translator
        from robot_control.twin.model_policy import SmolVLAChunks
        from robot_control.twin.scene import load_scene
        from robot_control.twin.sim import TwinSim
        from robot_control.twin.store import load_twin_cameras

        self.sim, self.scene = TwinSim(), load_scene()
        self.chunks = SmolVLAChunks(model, device=device, noise_scale=noise, near_noise_scale=near_noise)
        from robot_control.target.ik_translator import load_translator
        self.translator, self.paths = load_translator(), load_paths()
        self.mode, self.latency, self.timeout = mode, max(1, round(latency_s * 30)), grasp_timeout_s
        self.pieces = {shape: tuple(xy) for shape, xy in pieces.items()}
        self.layout = load_twin_cameras(ROOT / "calibration" / "twin" / "cameras.json").layout
        self.top_view = cv2.imread(str(ROOT / "calibration" / "twin" / "mat_top_view.png"))
        kinematics = ArmKinematics.from_file()
        self.base_xy, self.tip_xy = [kinematics.base["x_m"], kinematics.base["y_m"]], [0.26, -0.10]
        self.top_camera = self.sim.cameras["dessus"]
        self.sim.set_state(REST)
        self.sim.place_pieces({})
        self.empties = {view: self._rgb(image) for view, image in self.sim.render().items()}
        self.empty = self.empties["dessus"]
        self.log = print
        self.on_picture = None      # called with the simulated top view (RGB) each time the model looks
        self.runtime = self.on_runtime = None
        self.finish = DEFAULT_FINISH_MODE          # v4 without the page (runtime None): "off", "serrage" or "geometrie"

    @staticmethod
    def _rgb(image: np.ndarray) -> np.ndarray:
        return np.ascontiguousarray(image[:, :, ::-1])

    def views(self) -> dict:
        """The three simulated pictures of the cell as it is now, the arm at rest (RGB)."""
        self.sim.set_state(REST)
        self.sim.fixed_pieces = {}
        self.sim.place_pieces(self.pieces)
        return {view: self._rgb(image) for view, image in self.sim.render().items()}

    def snapshot(self) -> np.ndarray:
        return self.views()["dessus"]

    def detect(self) -> list:
        """The pieces the twin knows it has put on the mat (the simulated picture is too unlike the real ones for the colour
        analysis calibrated on real episodes: the twin tests the queue, the model and the drop, not the detection)."""
        from robot_control.target.conformity import SHAPE_OF_COLOUR, PieceInfo
        from robot_control.twin.sim import piece_outline

        colour_of_shape = {shape: colour for colour, shape in SHAPE_OF_COLOUR.items()}
        height = self.scene["piece_height"]
        infos = []
        for shape, (x, y) in self.pieces.items():
            outline = np.array(piece_outline(self.scene["piece_shapes"][shape], shape), float) + [x, y]
            pixels = self.top_camera.project(np.c_[outline, np.full(len(outline), height)])
            infos.append(PieceInfo(0, (x, y), pixels, 0.0, shape, colour_of_shape[shape], True, []))
        infos.sort(key=lambda info: float(info.outline_px[:, 0].mean()))
        for number, info in enumerate(infos, start=1):
            info.number = number
        return infos

    def run(self, piece, case: str) -> RunResult:
        from robot_control.target.collect import colour_of
        from robot_control.target.live_scene import read_scene
        from robot_control.twin.grasps import PIECE_CENTRE_Z, piece_position
        from robot_control.twin.rollout import ChunkScheduler, Rollout

        shape = piece.shape
        if shape is None or not piece.conform or shape not in self.pieces:
            return RunResult(False, "pièce non conforme : le jumeau ne sait pas la dessiner")
        started = time.time()
        if self.runtime is not None:
            self.mode = self.runtime.begin_piece()
        task = piece.task
        views = self.views()
        scene = read_scene(views, self.empties, task, self.translator, dict(self.sim.cameras), self.layout, self.top_view,
                           self.base_xy, self.tip_xy, colour_of,
                           lambda image, camera, colour: piece_position(image, camera, colour, PIECE_CENTRE_Z),
                           target_xy=piece.centre_m, refit_side=False)
        self.chunks.target = scene.target_posture if self.chunks.state_size() > 6 else None
        trial = V2Trial(choose_drop(task, self.paths, case), self.chunks.target, max_model_ticks=int(self.timeout * 30))
        finish = self.runtime.snapshot()['settings'].get('finish', DEFAULT_FINISH_MODE) if self.runtime is not None else self.finish
        trial.finish_mode = finish
        if finish == "geometrie":
            from robot_control.target.finish import finish_target_for
            from robot_control.target.ik_translator import load_translator

            v3 = load_translator("v3")
            trial.finish_target, trial.finish_note = finish_target_for(piece.centre_m, v3, v3.theta[:2])

        computed = 0
        def predict(observation):
            nonlocal computed
            preparation_start = time.perf_counter()
            images = observation.images
            if self.on_picture is not None:
                self.on_picture(self._rgb(images["dessus"]))
            observation._images = {view: self._rgb(scene.erase(view, self._rgb(image))) for view, image in images.items()}
            preparation_ms = (time.perf_counter() - preparation_start) * 1000
            snapshot = self.runtime.snapshot() if self.runtime is not None else None
            if snapshot is not None:
                from robot_control.auto.noise import NoiseProfile
                settings = snapshot['settings']
                self.chunks.noise_profile = NoiseProfile(settings['noise_scale'], settings['near_noise_scale'])
                self.chunks.policy.config.num_steps = settings['num_steps']
            compute_start = time.perf_counter()
            orders = self.chunks(observation)
            computed += 1
            if snapshot is not None:
                values = np.asarray(observation.state, float)[:6]
                if self.chunks.target is not None:
                    values = np.concatenate([values, self.chunks.target])
                self.runtime.mark_prediction(snapshot, self.chunks.noise_profile.scale(values))
                if self.on_runtime is not None:
                    self.on_runtime(runtime=self.runtime.status(), telemetry={
                        'calculation_ms': (time.perf_counter() - compute_start) * 1000,
                        'preparation_ms': preparation_ms, 'queue_actions': len(scheduler.queue),
                        'queue_seconds': len(scheduler.queue) / 30, 'chunks_calculated': computed,
                        'loop_hz': None, 'phase': trial.phase})
            return orders

        scheduler = ChunkScheduler(predict, mode=self.mode, chunk=self.chunks.chunk_size, latency_ticks=self.latency)
        policy = V2Policy(scheduler, trial)
        self.sim.fixed_pieces = {other: xy for other, xy in self.pieces.items() if other != shape}
        result = Rollout(self.sim).run(policy, shape, piece.centre_m, task, 120.0, self.scene["zones"]["exchange"], list(REST))
        self.pieces[shape] = tuple(float(v) for v in result.piece_end)
        self.sim.fixed_pieces = {}
        ok = trial.outcome == "depose"
        return RunResult(ok, f"{scene.erased} pièce(s) effacée(s) ; saisie au pas {trial.grasp_tick}" if ok else "pas de prise à temps",
                         time.time() - started)
