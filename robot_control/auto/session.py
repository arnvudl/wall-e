"""The automatic mode on the real arm, in ONE process: the model is loaded once and the pieces follow each other.

Two threads share a `Bridge`:
  - the control loop (LeRobot's, 30 Hz) calls `SessionLoop.step(obs_frame)` each tick: it keeps the last top pictures,
    holds the arm when nothing is asked, and runs the trial of the piece the controller asked for;
  - the controller thread (AutoController, the same as in the twin) looks at the pictures, picks the next piece and waits
    in `SessionRunner.run` until the control loop says how the trial ended.
"""

from __future__ import annotations

import json
import threading
import time
from collections import deque
from pathlib import Path

import numpy as np

from robot_control.auto.controller import RunResult
from robot_control.link.panel import arm_is_at_rest
from robot_control.target.drops import dive_mm, lower_posture
from robot_control.target.finish import DEFAULT_FINISH_MODE
from robot_control.target.grasp_roll import roll_candidates, snap_roll


ARM_BASE_FILE = Path(__file__).resolve().parents[2] / "calibration" / "twin" / "arm_base.json"
_ARM_BASE: list = []


def _base_radius_mm(aim_xy) -> float | None:
    """Horizontal distance (mm) from the arm's base (calibration/twin/arm_base.json, mat frame) to the aimed point, or None
    when the calibration cannot be read (then only the constant « Grasp lower » applies)."""
    if not _ARM_BASE:
        try:
            base = json.loads(ARM_BASE_FILE.read_text(encoding="utf-8"))
            _ARM_BASE.append((float(base["x_m"]), float(base["y_m"])))
        except (OSError, ValueError, KeyError, TypeError):
            return None
    try:
        dx, dy = float(aim_xy[0]) - _ARM_BASE[0][0], float(aim_xy[1]) - _ARM_BASE[0][1]
    except (TypeError, ValueError, IndexError):
        return None
    return float(np.hypot(dx, dy) * 1000.0)


class Bridge:
    """What the two threads exchange: the last top pictures, the piece to take, the outcome."""

    def __init__(self, frames: int = 7):
        self.frames: deque = deque(maxlen=frames)
        self.frame_count = 0
        self.views: dict = {}                 # the last picture of the other cameras (a reference: no copy, no encoding here)
        self.lock = threading.Lock()
        self.request = None                   # (piece, case)
        self.result: RunResult | None = None
        self.done = threading.Event()
        self.quit = threading.Event()
        self.motion_locked = threading.Event()      # set while Romo is on (link/service.py): no trial, no OFF
        self.arm_at_rest = False                    # measured by the control loop at every tick

    def push(self, image) -> None:
        self.frames.append(np.asarray(image))
        self.frame_count += 1

    def latest(self, name: str):
        """For the page: the last picture of a camera ('pc', 'paysage'), or None. Encoded only when the page asks."""
        return self.views.get(name)

    def snapshot(self, wait_s: float = 900.0, fresh: bool = False) -> np.ndarray:
        """Median of the last pictures (noise and flicker go), RGB. The first call waits for the model and the arm to load."""
        end = time.monotonic() + wait_s
        initial = self.frame_count
        while len(self.frames) < 3 or (fresh and self.frame_count-initial < self.frames.maxlen):
            if time.monotonic() > end or self.quit.is_set():
                raise RuntimeError("Caméra du dessus : pas d'image (le bras est-il connecté ?)")
            time.sleep(0.05)
        return np.median(np.stack(list(self.frames)), axis=0).astype(np.uint8)

    def submit(self, piece, case: str) -> None:
        with self.lock:
            self.result = None
            self.done.clear()
            self.request = (piece, case)

    def take_request(self):
        with self.lock:
            request, self.request = self.request, None
            return request

    def finish(self, result: RunResult) -> None:
        self.result = result
        self.done.set()


class SessionSource:
    """For AutoController.look(): the top camera as seen by the running control loop."""

    def __init__(self, bridge: Bridge, empty_rgb, top_camera, base_xy, tip_xy=(0.26, -0.10), side=None):
        self.bridge, self.empty, self.top_camera, self.base_xy, self.tip_xy = bridge, empty_rgb, top_camera, base_xy, tip_xy
        self._side = side                                  # (empty picture, calibrated camera) of the side camera, or None

    def side(self):
        """The side camera's latest picture with its empty photo and camera, for the cross-check; None until it sends pictures."""
        image = self.bridge.latest("paysage")
        if self._side is None or image is None:
            return None
        return np.asarray(image), self._side[0], self._side[1]

    def snapshot(self) -> np.ndarray:
        return self.bridge.snapshot()

    def delivery_snapshot(self) -> np.ndarray:
        """Wait for a full buffer acquired after the completed drop, outside the control tick."""
        return self.bridge.snapshot(wait_s=2.0, fresh=True)


class SessionRunner:
    """For AutoController: hand a piece to the control loop and wait until its trial is over."""

    def __init__(self, bridge: Bridge, prepare_drop=None):
        self.bridge = bridge
        self.prepare_drop = prepare_drop

    def run(self, piece, case: str) -> RunResult:
        if self.prepare_drop is not None:
            dx, dy = getattr(piece, 'drop_offsets_mm', (0., 0.))
            destination = 'poubelle' if not piece.conform else case
            try:
                piece.prepared_drop = self.prepare_drop(destination, dx, dy)
            except (ValueError, KeyError) as error:
                return RunResult(False, f"Dépose refusée avant prise : {error}", stopped=True)
        self.bridge.submit(piece, case)
        while not self.bridge.done.wait(0.2):
            if self.bridge.quit.is_set():
                return RunResult(False, "session fermée", 0.0, stopped=True)
        return self.bridge.result


def result_of(outcome: str, seconds: float, details: dict | None = None) -> RunResult:
    reason = (details or {}).get("reason") or ""
    if outcome == "depose":
        return RunResult(True, "", seconds, details=details)
    if outcome == "arret":
        return RunResult(False, "arrêté : le bras est rentré au repos", seconds, stopped=True, details=details)
    if outcome == "echec":
        why = reason or "prise vide ou délai dépassé"
        return RunResult(False, f"{why}, le bras est rentré au repos", seconds, retryable=True, details=details)
    return RunResult(False, f"fin inattendue ({outcome or 'inconnue'}) : vérifiez le bras avant de relancer", seconds, details=details)


NAMES = {"modele": "Le modèle approche et saisit.", "fin": "Fin de prise calculée (v4) : le modèle n'est plus consulté.",
         "depose": "Pièce tenue : dépose rejouée.",
         "retour": "Retrait : la pince monte, puis retour au repos.", "fini": "Terminé : le bras est au repos."}
CHECK_DISTANCE_M = 0.08       # the camera check of the grasp waits until the gripper is this far from where the piece was


LATE_TICK_S = 0.040           # a tick (33.3 ms at 30 Hz) that came more than 20 % late
OPEN_GRIPPER = 30.0           # the drop paths open the gripper to 23-36
RELEASE_OPEN_TICKS = 20       # 0.7 s with the gripper open before the arm moves


class SessionLoop:
    """The control loop's side. `builder(obs_frame, wants_target, task, case, target_xy)` -> (V2Trial, scene);
    `chunker`: LiveChunker whose predict reads `self.task`; `erase(scene, key, image)` is the training-time masking."""

    def __init__(self, bridge: Bridge, builder, chunker, wants_target: bool, control_file: Path | None = None,
                 log=print, finish_ticks: int = 15, runtime=None, publish_runtime=None, recorder=None, record_file: Path | None = None):
        self.bridge, self.builder, self.chunker, self.wants_target = bridge, builder, chunker, wants_target
        self.control_file, self.log, self.finish_ticks = control_file, log, finish_ticks
        self.task = ""
        self.trial = self.scene = None
        self.hold = None
        self.tick = 0
        self.phase = None
        self.done_at = None
        self.rest_ticks = 0
        self.trash_speed, self.exchange_speed = 0.7, 0.6
        self.started = 0.0
        self.runtime, self.publish_runtime = runtime, publish_runtime
        self._last_publish = self._last_step = 0.0
        self._intervals = deque(maxlen=30)
        self._periods, self._durations, self.late_ticks = deque(maxlen=600), deque(maxlen=600), 0   # 20 s of ticks
        self.erase_on, self.gripper_speed, self.gripper_force = True, 1.0, 100.0
        self.recorder, self.record_file = recorder, record_file       # Rec / Stop / keep or delete, asked from the page
        self.pending_recording, self._finishing = None, False
        self._release_asked, self._release, self._last_order = False, None, None
        self.roll_candidates, self._roll_gap = None, 0.0
        self.set_force = None                 # callable(percent): the arm's process sets the gripper torque limit
        self._force_sent, self._last_gripper, self._steps = 100.0, None, 0
        # ADR-002: the closed gripper's reading at rest, and the camera check of the grasp during the drop.
        self._idle_gripper = deque(maxlen=15)
        self.gripper_zero = None
        self.grasp_checker = None             # callable(image, piece_xy, shape, tool_xy) -> True (still there) / False / None
        self._pick = None
        self._check = None                    # None, "running", or the checker's answer
        self._check_note = None
        self.one_grip, self.retreat_lift_m, self.grasp_check = True, 0.06, True
        self.finish_mode = DEFAULT_FINISH_MODE              # v4 (target/finish.py): "off", "serrage" or "geometrie", from the page
        self._fingers = None                  # the fingers fitted on this PC, read at the first piece
        self.close_s = 0.2                    # seconds of the slow part of a gentle close (page: Close time)
        self._finish_translator = None        # translator v3, loaded the first time the geometric finish is asked

    def wanted(self) -> bool:
        if self.control_file is None:
            return True
        try:
            return bool(json.loads(Path(self.control_file).read_text(encoding="utf-8")).get("run"))
        except (OSError, ValueError):
            return True

    def _note_phase(self) -> None:
        if self.trial.phase != self.phase:
            if self.phase == "modele" and self.roll_candidates:
                self.log(f"Triangle roll : écart maximal entre le roulis demandé par le modèle et celui envoyé : {self._roll_gap:.0f} degrés.")
            if self.trial.phase in ("fin", "depose", "retour"):
                self.chunker.reset()
            self.phase = self.trial.phase
            self.log(f"{NAMES[self.phase]} (pas {self.tick})")

    def _closed_reading(self, state) -> float | None:
        """What the closed gripper reads at rest: the median of the last idle readings (the arm at rest, gripper ordered
        closed), else the reading now. None when the gripper is open (above 20): nothing can be said."""
        readings = list(self._idle_gripper) or [float(state[5])]
        value = float(np.median(readings))
        return None if value > 20.0 else value

    def _start(self, obs_frame, request) -> bool:
        from robot_control.target.trial import CLOSED_AT_REST, GRIPPER_ZERO_MAX, GraspWatch

        piece, case = request
        state = np.asarray(obs_frame["observation.state"], np.float32)[:6]
        zero = self._closed_reading(state)
        if zero is not None and zero > GRIPPER_ZERO_MAX:
            self.log(f"Pince fermée lue à {zero:.1f} % au repos (attendu sous {GRIPPER_ZERO_MAX:g} %) : aucun essai. Vérifiez la "
                     "calibration de la pince (Plus → 3 → Réinstaller les calibrations du dépôt) et que rien ne la bloque.")
            self.bridge.finish(RunResult(False, f"pince fermée lue à {zero:.1f} % au repos : calibration de la pince à vérifier",
                                         stopped=True, details={"gripper_zero": round(zero, 1)}))
            return False
        self.gripper_zero = CLOSED_AT_REST if zero is None else zero
        self.task = piece.task
        aim = getattr(piece, "grasp_xy", None) or piece.centre_m          # a triangle can be aimed towards its tip
        prepared = getattr(piece, 'prepared_drop', None)
        kwargs = {} if prepared is None else {'prepared_drop': prepared}
        self.trial, self.scene = self.builder(obs_frame, self.wants_target, piece.task, case, aim, **kwargs)
        settings = self.runtime.snapshot()['settings'] if self.runtime is not None else {}
        radius = _base_radius_mm(aim)                                  # distance of the aimed point from the arm's base
        constant = float(settings.get('grasp_lower', 0.0))
        lower = constant if radius is None else dive_mm(constant, radius, float(settings.get('dive_from_mm', 200.0)),
                                                        float(settings.get('dive_per_100mm', 0.0)))
        started_target = None if getattr(self.trial, "target", None) is None else [round(float(v), 2) for v in np.asarray(self.trial.target).ravel()]
        if lower > 0 and getattr(self.trial, "target", None) is not None:     # « Grasp lower » and the dive: aim lower than the translator says
            from robot_control.target.trial import _kinematics

            self.trial.target = lower_posture(self.trial.target, np.asarray(obs_frame["observation.state"], np.float32), lower / 1000.0, _kinematics())
            where = "" if radius is None else f" (pièce à {radius:.0f} mm de la base)"
            self.log(f"Posture cible abaissée de {lower:g} mm{where}.")
        if self.recorder is not None and self.recorder.active:        # what this approach was about, for reading the recording afterwards
            self.recorder.note({"event": "piece", "shape": getattr(piece, "shape", None), "conform": getattr(piece, "conform", None), "case": case,
                                "centre_mm": [round(float(v) * 1000, 1) for v in piece.centre_m], "aim_mm": [round(float(v) * 1000, 1) for v in aim],
                                "target_posture": started_target, "target_posture_used": None if getattr(self.trial, "target", None) is None else
                                [round(float(v), 2) for v in np.asarray(self.trial.target).ravel()], "grasp_lower_mm": round(lower, 2),
                                "base_radius_mm": None if radius is None else round(radius, 1)})
        base = getattr(piece, "roll_base", None)                      # a triangle's roll, if asked on the page (grasp_roll.py)
        self.roll_candidates = None if base is None else roll_candidates(base)
        self._roll_gap = 0.0
        if getattr(self.trial, "max_model_ticks", None) is None:
            self.trial.max_model_ticks = 30 * 30
        self.chunker.reset()
        if self.runtime is not None:
            offsets = getattr(piece, 'drop_offsets_mm', None)
            triangle = getattr(piece, 'triangle_settings', None)
            piece_settings = {}
            if offsets is not None:
                piece_settings['drop_offsets'] = offsets
            if triangle is not None:
                piece_settings['triangle_settings'] = triangle
            self.chunker.mode = self.runtime.begin_piece(**piece_settings)
        self.trial.gripper_zero = self.gripper_zero
        self._fit_fingers(self.trial, piece)
        self._apply_try_settings(self.trial)
        self._prepare_finish(self.trial, aim)
        self._pick = (tuple(float(v) for v in piece.centre_m), getattr(piece, "shape", None))
        self._check, self._check_note = None, None
        self._idle_gripper.clear()
        self.tick, self.phase, self.done_at, self.started = 0, None, None, time.time()
        self.rest_ticks = 0
        return True

    def _fit_fingers(self, trial, piece) -> None:
        """The "held" range of the fingers fitted on this PC, for the shape of this piece (file of this PC, never inventing a value)."""
        from robot_control.link.fingers import FINGERS_FILE, Fingers, FingersRefused, SHAPE_NAME, load_fingers
        from robot_control.target.trial import GraspWatch

        if self._fingers is None:
            try:
                self._fingers = load_fingers(FINGERS_FILE, closed_reading_now=self.gripper_zero)
                ranges = ", ".join(f"{shape} {low:g}-{high:g} %" for shape, (low, high) in self._fingers.held.items())
                self.log(f"Doigts : {self._fingers.name}, pièce tenue mesurée ({ranges}).")
            except FingersRefused as error:
                self._fingers = Fingers.default()
                self.log(f"Doigts : plages « pièce tenue » NON mesurées pour ces doigts ({error}). Règle d'avant : 5 à 20 % "
                         "(réglée pour les anciens doigts). Voir scripts/fingers_report.py.")
        trial.fingers = self._fingers
        trial.shape_name = SHAPE_NAME.get(str(getattr(piece, "shape", None)))
        trial.watch = GraspWatch(zero=self.gripper_zero, fingers=trial.fingers, shape=trial.shape_name)

    def _apply_try_settings(self, trial) -> None:
        if self.runtime is not None:
            live = self.runtime.snapshot()['settings']
            self.one_grip = bool(live.get('one_grip', True))
            self.retreat_lift_m = float(live.get('retreat_lift', 6.0)) / 100.0
            self.grasp_check = bool(live.get('grasp_check', True))
            self.finish_mode = str(live.get('finish', DEFAULT_FINISH_MODE))
            self.close_s = float(live.get('close_s', 0.2))
        trial.max_grips = 1 if self.one_grip else None
        trial.close_s = self.close_s
        trial.retreat_lift_m = self.retreat_lift_m

    def _prepare_finish(self, trial, aim) -> None:
        """v4: the mode of the end of the grasp for this try, and for "geometrie" the posture computed by translator v3."""
        from robot_control.target.finish import finish_target_for

        trial.finish_mode, trial.finish_target, trial.finish_note = self.finish_mode, None, ""
        if self.finish_mode != "geometrie":
            return
        try:
            if self._finish_translator is None:
                from robot_control.target.ik_translator import load_translator

                self._finish_translator = load_translator("v3")
            translator = self._finish_translator
            trial.finish_target, trial.finish_note = finish_target_for(np.asarray(aim, float)[:2], translator, translator.theta[:2])
        except Exception as error:                            # no v3 file, no MuJoCo: the firm grip alone, never a stop
            trial.finish_note = f"géométrie indisponible ({error}) : serrage seul"
        self.log(f"Fin de prise v4 : {trial.finish_note}.")

    def _details(self, trial) -> dict:
        return {"reason": getattr(trial, "reason", "") or None, "gripper_zero": None if self.gripper_zero is None else round(self.gripper_zero, 1),
                "grips": getattr(trial, "grips", None), "grasp_tick": getattr(trial, "grasp_tick", None), "camera": self._check_note,
                "fingers": getattr(getattr(trial, "fingers", None), "name", None), "held_opening": getattr(trial, "held_opening", None),
                "finish": getattr(trial, "finish_mode", "off"), "finish_note": getattr(trial, "finish_note", "") or None}

    def _camera_check(self, trial, state):
        """During the drop (ADR-002, D4): once the gripper is CHECK_DISTANCE_M away from where the piece stood, the top camera
        looks there, in a thread. Still there while the gripper is still closed: a false grasp, the drop is given up."""
        if self.grasp_checker is None or not self.grasp_check or self._pick is None:
            return None
        if self._check is None:
            from robot_control.target.trial import _kinematics

            try:
                tool = np.asarray(_kinematics().tool_point(np.asarray(state, float)), float)[:2]
            except (OSError, ValueError, KeyError):
                self._check, self._check_note = "off", "indéterminé (cinématique absente)"
                return None
            if np.linalg.norm(tool - np.asarray(self._pick[0])) < CHECK_DISTANCE_M or not self.bridge.frames:
                return None
            self._check = "running"
            image = np.asarray(self.bridge.frames[-1]).copy()
            pick, shape = self._pick
            trial_now = trial

            def run() -> None:
                try:
                    answer = self.grasp_checker(image, pick, shape, tuple(tool))
                except Exception as error:                    # a failed picture analysis must not stop the arm
                    answer, self._check_note = None, f"indéterminé ({error})"
                if self.trial is trial_now:
                    self._check = answer
                    if answer is True:
                        self._check_note = "pièce restée à sa place"
                    elif answer is False:
                        self._check_note = "pièce partie"
                    elif self._check_note is None:
                        self._check_note = "indéterminé"

            threading.Thread(target=run, daemon=True).start()
            return None
        if self._check is True and trial.phase == "depose":
            self._check = "acted"
            upcoming = np.asarray(trial.path[min(trial.step, len(trial.path) - 1)], float)
            if upcoming[5] < 15.0:                            # the gripper is still closed: nothing will be dropped
                self.log("Vérification caméra : la pièce est restée à sa place. Dépose abandonnée, l'essai compte comme raté.")
                return trial.abort(state, "echec", reason="caméra : pièce restée sur le tapis (fausse prise)")
            self.log("Vérification caméra : la pièce est restée à sa place (la pince s'ouvrait déjà).")
        return None

    def step(self, obs_frame, erase) -> np.ndarray:
        started = time.perf_counter()
        if self._last_step:
            self._intervals.append(started - self._last_step)
            self._periods.append(started - self._last_step)
            if started - self._last_step > LATE_TICK_S:
                self.late_ticks += 1
        self._last_step = started
        self._steps += 1
        if self.runtime is not None and self._steps % 10 == 1:
            self._live_gripper_and_erase()
        if self.control_file is not None and self._steps % 3 == 1:        # OFF from the page, read 10 times a second
            self._release_asked = self._read_release()
        order = self._step(obs_frame, erase)
        if self._release is None:
            order = self._limit_gripper(order, obs_frame)
        else:
            order = np.asarray(order, np.float32)
        self._last_order = np.asarray(order, np.float32).copy()
        self._durations.append(time.perf_counter() - started)
        if self.recorder is not None:
            if self._steps % 10 == 1 and self.record_file is not None:
                self._poll_record()
            if self.recorder.active and not self._finishing:
                self.recorder.add(obs_frame, order, self.phase or "repos", self.task)
        if self.runtime is not None and self.publish_runtime is not None and started - self._last_publish >= .5:
            self._last_publish = started
            telemetry = self.chunker.telemetry()
            telemetry['loop_hz'] = 1 / (sum(self._intervals) / len(self._intervals)) if self._intervals else None
            telemetry.update(self.tick_timing())
            telemetry['phase'] = self.trial.phase if self.trial is not None else 'repos'
            self.publish_runtime(runtime=self.runtime.status(), telemetry=telemetry)
        return order

    def tick_timing(self) -> dict:
        """The last 20 s of ticks: the period between two ticks (the hardware included) and the time our own step takes, in ms."""
        if not self._periods or not self._durations:
            return {}
        periods, durations = np.array(self._periods) * 1000, np.array(self._durations) * 1000
        return {'period_p95_ms': float(np.percentile(periods, 95)), 'period_max_ms': float(periods.max()),
                'step_p95_ms': float(np.percentile(durations, 95)), 'step_max_ms': float(durations.max()), 'late_ticks': self.late_ticks}

    def _read_release(self) -> bool:
        try:
            return bool(json.loads(Path(self.control_file).read_text(encoding="utf-8")).get("release"))
        except (OSError, ValueError):
            return False

    def _release_step(self, state) -> np.ndarray:
        """OFF: open the gripper where it is (a held piece falls), hold 0.7 s, then fold back to the start pose with the gripper open
        until the end. The arm stays powered. The trial in progress, if any, ends as stopped."""
        from robot_control.target.trial import REST, RETURN_TICKS, resample_path

        if self._release is None:
            joints = (self._last_order if self._last_order is not None else state)[:5]
            self._release = {"tick": 0, "joints": np.asarray(joints, np.float32).copy(), "path": None}
            self.chunker.reset()
            self.log("OFF : la pince lâche, puis retour à la position de départ.")
        release = self._release
        if release["tick"] < RELEASE_OPEN_TICKS:
            release["tick"] += 1
            return np.concatenate([release["joints"], [OPEN_GRIPPER]]).astype(np.float32)
        if release["path"] is None:
            weights = np.linspace(0.0, 1.0, RETURN_TICKS)[:, None]
            path = (1 - weights) * np.concatenate([release["joints"], [OPEN_GRIPPER]]) + weights * REST
            path[:, 5] = np.where(weights[:, 0] < 0.8, OPEN_GRIPPER, REST[5])
            release["path"], release["step"] = resample_path(path, self.exchange_speed), 0
        path = release["path"]
        order = path[min(release["step"], len(path) - 1)]
        release["step"] += 1
        if release["step"] >= len(path):
            self._finish_release()
        return np.asarray(order, np.float32)

    def _finish_release(self) -> None:
        from robot_control.auto.state import read_json, write_json
        from robot_control.target.trial import REST

        self._release, self._release_asked = None, False
        self.hold = np.asarray(REST, np.float32).copy()
        self.chunker.reset()
        if self.trial is not None:
            self.trial = None
            self.bridge.take_request()
            self.bridge.finish(RunResult(False, "OFF : pièce lâchée, retour à la position de départ", 0.0, stopped=True))
        else:
            self.bridge.take_request()
        control = read_json(self.control_file, {})
        control.pop("release", None)
        write_json(self.control_file, {**control, "run": False})
        self.log("OFF : le bras est à la position de départ.")

    def _publish_recording(self) -> None:
        if self.publish_runtime is not None:
            self.publish_runtime(recording={**self.recorder.status(), "pending": self.pending_recording})

    def _poll_record(self) -> None:
        """The page's Rec / Stop / Garder / Supprimer, read 3 times a second from record.json."""
        from robot_control.auto.state import read_json, write_json

        command = read_json(self.record_file, {})
        recorder, want, decision = self.recorder, bool(command.get("want")), command.get("decision")
        if want and not recorder.active and not self._finishing:
            self.pending_recording = None
            recorder.start({"settings": self.runtime.snapshot()['settings'] if self.runtime else {}})
            self.log("Enregistrement démarré.")
        elif not want and recorder.active and not self._finishing:
            self._finishing = True                               # the writer's last pictures and the file are finished off the control loop

            def finish() -> None:
                info = recorder.stop()
                self.pending_recording, self._finishing = info, False
                self.log(f"Enregistrement arrêté : {info['seconds']:g} s, {info['images']} images. Garder ou supprimer ?")
                self._publish_recording()

            threading.Thread(target=finish, daemon=True).start()
        if decision and self.pending_recording:
            info, self.pending_recording = self.pending_recording, None
            try:
                if decision == "keep":
                    self.log(f"Enregistrement gardé : {recorder.keep(info['id'])}")
                elif decision == "delete":
                    recorder.delete(info["id"])
                    self.log("Enregistrement supprimé (corbeille).")
            except Exception as error:                           # a failed move or recycle must not stop the arm
                self.log(f"Enregistrement {info['id']} : {error}")
        if decision:
            write_json(self.record_file, {"want": False, "decision": None})
        self._publish_recording()

    def _live_gripper_and_erase(self) -> None:
        """Settings that act on every tick, read 3 times a second: erasing, gripper speed and gripper force."""
        live = self.runtime.snapshot()['settings']
        self.erase_on, self.gripper_speed = live['erase'], live['gripper_speed']
        self.gripper_force = live['gripper_force']
        if self.set_force is not None and abs(self.gripper_force - self._force_sent) > 0.5:
            try:
                self.set_force(self.gripper_force)
                self._force_sent = self.gripper_force
                self.log(f"Force de la pince réglée à {self.gripper_force:g} %.")
            except Exception as error:               # a failed register write must not stop the arm's loop
                self._force_sent = self.gripper_force
                self.log(f"Force de la pince non réglée : {error}")

    def _limit_gripper(self, order, obs_frame) -> np.ndarray:
        """Gripper speed below 1: its target moves at most 6 units x speed a tick (the demonstrations' 99th percentile is 4)."""
        order = np.asarray(order, np.float32).copy()
        if self.gripper_speed < 1.0:
            previous = self._last_gripper
            if previous is None:
                previous = float(np.asarray(obs_frame["observation.state"], np.float32)[5])
            step = 6.0 * self.gripper_speed
            order[5] = previous + float(np.clip(order[5] - previous, -step, step))
        self._last_gripper = float(order[5])
        return order

    def _step(self, obs_frame, erase) -> np.ndarray:
        """The order (6 joint values) for this tick."""
        state = np.asarray(obs_frame["observation.state"], np.float32)[:6]
        image = obs_frame.get("observation.images.dessus")
        if image is not None:
            self.bridge.push(image)
        for name in ("pc", "paysage"):
            other = obs_frame.get(f"observation.images.{name}")
            if other is not None:
                self.bridge.views[name] = other
        if self.hold is None:
            self.hold = state.copy()
        self.bridge.arm_at_rest = arm_is_at_rest(state, busy=self.trial is not None or self._release is not None
                                                 or self.bridge.request is not None)
        if self.bridge.motion_locked.is_set() and self.trial is None and self._release is None:
            self._release_asked = False
            if self.bridge.take_request() is not None:
                self.bridge.finish(RunResult(False, "Romo est activé : le bras reste immobile (éteindre Romo sur la page)",
                                             stopped=True))
            return self.hold
        if self._release is not None or self._release_asked:
            return self._release_step(state)
        if self.trial is None:
            request = self.bridge.take_request()
            if request is None:
                if self.hold[5] < 3.0 or not self._idle_gripper:      # at rest, gripper ordered closed: its reading is the zero
                    self._idle_gripper.append(float(state[5]))
                return self.hold                            # nothing asked: the arm stays where it is (at rest)
            if not self._start(obs_frame, request):
                return self.hold
        trial, tick = self.trial, self.tick
        self.tick += 1
        if self.runtime is not None and tick % 10 == 0:         # live settings that act on every tick, read 3 times a second
            live = self.runtime.snapshot()['settings']
            self.chunker.threshold = live['threshold']
            self.trash_speed, self.exchange_speed = live['trash_speed'], live['exchange_speed']
            trial.max_model_ticks = int(live['grasp_timeout'] * 30)      # give up on the grasp after this long (30 ticks a second)
            trial.lift_m = float(live['carry_lift']) / 100.0             # the drop is carried this much higher (cm on the page)
            self._apply_try_settings(trial)
        trial.speed = self.trash_speed if getattr(getattr(trial, 'drop', None), 'name', '') == 'poubelle' else self.exchange_speed
        self._note_phase()
        if trial.phase == "fini":
            self.done_at = self.done_at if self.done_at is not None else tick
            if trial.outcome == "echec":
                # Re-observe only after measured joints settle and the camera buffer refreshes.
                at_rest = np.max(np.abs(state[:5] - np.asarray(trial.path[-1])[:5])) <= 5.0
                self.rest_ticks = self.rest_ticks + 1 if at_rest else 0
                if self.rest_ticks < max(self.finish_ticks, self.bridge.frames.maxlen):
                    if tick - self.done_at >= 90:
                        self.hold = state.copy()
                        self.trial = None
                        self.bridge.finish(RunResult(False, "repos non atteint : vérifiez le bras avant de relancer", stopped=True))
                        return self.hold
                    return np.asarray(trial.path[-1], np.float32)
            if tick - self.done_at >= self.finish_ticks:
                self.hold = np.asarray(trial.path[-1], np.float32)
                self.trial = None
                self.bridge.finish(result_of(trial.outcome, time.time() - self.started, self._details(trial)))
            return np.asarray(trial.path[-1], np.float32)
        if tick % 10 == 0 and trial.phase in ("modele", "fin", "depose") and not self.wanted():
            self.chunker.reset()
            self.phase = "retour"
            self.log(f"Arrêt demandé (pas {tick}) : retour au repos.")
            return np.asarray(trial.abort(state, "arret"), np.float32)
        if trial.phase == "depose":
            aborted = self._camera_check(trial, state)
            if aborted is not None:
                self.chunker.reset()
                self._note_phase()
                return np.asarray(aborted, np.float32)
        if trial.phase == "fin":
            order = np.asarray(trial.finish_step(tick, state), np.float32)
            self._note_phase()
            return order
        if trial.phase != "modele":
            return np.asarray(trial.next_order(), np.float32)

        def make_frame():
            frame = dict(obs_frame)
            for key in [k for k in frame if k.startswith("observation.images.")]:
                if self.erase_on:
                    frame[key] = erase(self.scene, key.removeprefix("observation.images."), np.asarray(frame[key]))
            frame["observation.state"] = trial.model_state(state)
            frame["__task"] = self.task                     # read (and removed) by the predictor, in its thread
            return frame

        action = self.chunker.act(make_frame)
        if action is None:                                  # no chunk yet (the first one is being computed): hold the arm
            if trial.max_model_ticks is not None and tick >= trial.max_model_ticks:
                order = trial.abort(state)
                self._note_phase()
                return np.asarray(order, np.float32)
            return state
        order = np.asarray(trial.after_model(tick, state, np.asarray(action, np.float32)), np.float32)
        self._note_phase()
        if self.roll_candidates and trial.phase == "modele":          # only the roll, only while the model is still approaching
            previous = float(self._last_order[4]) if self._last_order is not None else float(state[4])
            order = order.copy()
            asked = float(order[4])
            order[4] = snap_roll(asked, previous, self.roll_candidates)
            self._roll_gap = max(self._roll_gap, abs(float(order[4]) - asked))
        return order
