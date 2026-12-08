r"""A v2 trial on the arm: `lerobot-rollout` (synchronous inference) with the v2 loop hooked in
(robot_control/target/trial.py):
  - first step: the scene is read (target piece of the instruction's colour, its target posture through the translator,
    the other pieces to erase), from the pictures of the empty cell taken with `so101 vide`;
  - every step: pictures erased as in training, state augmented with the target posture if the model expects it;
  - once the gripper holds the piece: the model is no longer asked, the drop path (calibration/depose) is played.
Optionally the trial is kept for Rerun (--rrd), as in scripts/rollout_rerun.py.

Usage (the menu does it: so101 test-model, mode 4):
  .venv\Scripts\python.exe scripts\rollout_v2.py --case case_1_1 [--rrd FILE] -- <lerobot-rollout arguments>
The arm moves: run it only through `so101 test-model`, after the safety check.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def state_size(engine) -> int:
    """How many state values the model was trained with (the normaliser's statistics of observation.state)."""
    for step in getattr(engine._preprocessor, "steps", []):
        stats = getattr(step, "stats", None) or {}
        state = stats.get("observation.state") if isinstance(stats, dict) else None
        if state is not None and "mean" in state:
            return int(len(state["mean"]))
    return 6


def install_v2(trial_factory, log=print, result_file: Path | None = None, finish_ticks: int = 15,
               control_file: Path | None = None) -> dict:
    """Hook the v2 loop into LeRobot's synchronous inference. `trial_factory(obs_frame, wants_target)` reads the scene on
    the first step and returns (V2Trial, LiveScene). When the trial is over (drop done and arm at rest, or a failed grasp
    and the arm back at rest) the run stops itself, like Ctrl+C, and the result is written to `result_file`."""
    import json
    import signal

    import numpy as np
    import torch
    from lerobot.rollout.inference.sync import SyncInferenceEngine

    original = SyncInferenceEngine.get_action
    shared = {"tick": 0, "trial": None, "scene": None, "phase": None, "done_at": None}
    names = {"modele": "Le modèle approche et saisit.", "fin": "Fin de prise calculée (v4).", "depose": "Pièce tenue : dépose rejouée.",
             "retour": "Pas de prise : la pince monte, puis retour au repos.", "fini": "Terminé : le bras est au repos."}

    def write_result() -> None:
        trial = shared["trial"]
        if result_file is None:
            return
        outcome = trial.outcome if trial is not None else "erreur"
        Path(result_file).write_text(json.dumps({"outcome": outcome or "interrompu", "grasp_tick": getattr(trial, "grasp_tick", None),
                                                 "ticks": shared["tick"]}), encoding="utf-8")

    def v2_get_action(self, obs_frame):
        if obs_frame is None:
            return original(self, obs_frame)
        tick = shared["tick"]
        shared["tick"] += 1
        state = np.asarray(obs_frame["observation.state"], np.float32)[:6]
        if shared["trial"] is None:
            wants_target = state_size(self) > 6
            shared["trial"], shared["scene"] = trial_factory(obs_frame, wants_target)
        trial, scene = shared["trial"], shared["scene"]
        if trial.phase != shared["phase"]:
            shared["phase"] = trial.phase
            log(f"{names[trial.phase]} (pas {tick})")
        if trial.phase == "fini":
            shared["done_at"] = shared["done_at"] if shared["done_at"] is not None else tick
            if tick - shared["done_at"] >= finish_ticks:
                write_result()
                signal.raise_signal(signal.SIGINT)      # stops lerobot-rollout the way Ctrl+C does
            return torch.tensor(trial.path[-1], dtype=torch.float32)
        if control_file is not None and tick % 10 == 0 and trial.phase in ("modele", "fin", "depose"):
            try:
                wanted = bool(json.loads(Path(control_file).read_text(encoding="utf-8")).get("run"))
            except (OSError, ValueError):
                wanted = True
            if not wanted:                                  # "Arrêter" on the page: back to rest at once, then the arm is released
                shared["phase"] = "retour"
                log(f"Arrêt demandé (pas {tick}) : retour au repos.")
                return torch.tensor(trial.abort(state, "arret"), dtype=torch.float32)
        if trial.phase == "fin":
            order = trial.finish_step(tick, state)
            if trial.phase != shared["phase"]:
                shared["phase"] = trial.phase
                log(f"{names[trial.phase]} (pas {tick})")
            return torch.tensor(order, dtype=torch.float32)
        if trial.phase != "modele":
            return torch.tensor(trial.next_order(), dtype=torch.float32)
        frame = dict(obs_frame)
        for key in [k for k in frame if k.startswith("observation.images.")]:
            frame[key] = scene.erase(key.removeprefix("observation.images."), np.asarray(frame[key]))
        frame["observation.state"] = trial.model_state(state)
        action = original(self, frame)
        order = trial.after_model(tick, state, action.numpy())
        if trial.phase != shared["phase"]:
            shared["phase"] = trial.phase
            log(f"{names[trial.phase]} (pas {tick})")
        return torch.tensor(order, dtype=torch.float32)

    SyncInferenceEngine.get_action = v2_get_action
    shared["write_result"] = write_result
    return shared


def make_builder(log=print):
    """`build(obs_frame, wants_target, task, case, target_xy, timeout_s)` -> (V2Trial, LiveScene), and the empty-cell pictures.
    Everything heavy (translator, cameras, kinematics) is loaded once."""
    import cv2
    import numpy as np

    from robot_control.rerun_view.cell import load_cameras
    from robot_control.rerun_view.kinematics import ArmKinematics
    from robot_control.target.collect import colour_of
    from robot_control.target.drops import load_paths, cell_centres, DropPlanner
    from robot_control.target.live_scene import load_empty_cells, read_scene
    from robot_control.target.trial import V2Trial, choose_drop
    from robot_control.twin.grasps import PIECE_CENTRE_Z, piece_position
    from robot_control.twin.store import load_twin_cameras

    from robot_control.target.ik_translator import load_translator

    translator = load_translator()      # v2 polynomial unless SO101_TRANSLATOR=v3
    log('Traducteur : ' + ('v3 (cinématique inverse)' if hasattr(translator, 'theta') else 'v2 (polynôme)') + '.')
    empties = load_empty_cells()
    if not empties:
        log("Pas de photo de la cellule vide (so101 vide) : rien ne sera effacé.")
    stored = load_twin_cameras(ROOT / "calibration" / "twin" / "cameras.json")
    top_view = cv2.imread(str(ROOT / "calibration" / "twin" / "mat_top_view.png"))
    kinematics = ArmKinematics.from_file()
    from robot_control.twin.scene import load_scene

    centres = cell_centres(load_scene()['zones']['exchange'], 2, 2)
    paths = load_paths()
    planner = DropPlanner(paths, centres, kinematics)
    for name in paths.keys() & centres.keys():
        planner.prepare(name)
        log(f"Dépose {name} recentrée en mémoire : X={centres[name][0]*1000:.1f} mm, Y={centres[name][1]*1000:.1f} mm "
            "(cible de pince calculée, position de pièce à vérifier par caméra).")

    def build(obs_frame, wants_target, task, case, target_xy=None, timeout_s=None, prepared_drop=None):
        chosen = choose_drop(task, paths, case)
        drop = prepared_drop if prepared_drop is not None else planner.prepare(chosen.name)
        firsts ={k.removeprefix("observation.images."): np.asarray(v) for k, v in obs_frame.items()
                  if k.startswith("observation.images.")}
        state = np.asarray(obs_frame["observation.state"], float)[:6]
        scene = read_scene(firsts, empties, task, translator, dict(load_cameras()), stored.layout, top_view,
                           [kinematics.base["x_m"], kinematics.base["y_m"]], kinematics.tool_point(state), colour_of,
                           lambda image, camera, colour: piece_position(image, camera, colour, PIECE_CENTRE_Z),
                           target_xy=target_xy)
        log(f"Cible en ({scene.target_xy[0]:.3f} ; {scene.target_xy[1]:.3f}) m, posture cible "
            f"{np.round(scene.target_posture, 1).tolist()} ; {scene.pieces} pièces vues, {scene.erased} effacées ; "
            f"dépose : {drop.name}" + ("" if wants_target else " (modèle sans posture cible)"))
        limit = None if timeout_s is None else int(timeout_s * 30)
        return V2Trial(drop, scene.target_posture if wants_target else None, max_model_ticks=limit), scene

    build.prepare_drop = planner.prepare
    return build, empties


def make_factory(case: str, task: str, log=print, target_xy=None, timeout_s: float | None = None):
    build, _ = make_builder(log)
    return lambda obs_frame, wants_target: build(obs_frame, wants_target, task, case, target_xy, timeout_s)


def install_session(make_loop) -> dict:
    """One process for the whole automatic mode: every tick of LeRobot's control loop goes to a SessionLoop (created on the
    first tick, with the engine that holds the model). Chunks are predicted with `predict_action_chunk`, in a thread (async)."""
    import numpy as np
    import torch
    from lerobot.rollout.inference.sync import SyncInferenceEngine

    holder = {"loop": None, "robot": None}
    import lerobot.rollout.context as rollout_context

    create_engine = rollout_context.create_inference_engine

    def create_engine_and_keep_robot(*args, **kwargs):
        holder["robot"] = kwargs.get("robot_wrapper")          # to set the gripper torque limit from the page
        return create_engine(*args, **kwargs)

    rollout_context.create_inference_engine = create_engine_and_keep_robot

    def erase(scene, view, image):
        return scene.erase(view, np.asarray(image))

    def session_get_action(self, obs_frame):
        if obs_frame is None:
            return None
        if holder["loop"] is None:
            holder["loop"] = make_loop(self)
            holder["loop"].set_force = gripper_force_setter(holder)
        return torch.tensor(holder["loop"].step(obs_frame, erase), dtype=torch.float32)

    SyncInferenceEngine.get_action = session_get_action
    return holder


def gripper_force_setter(holder):
    """percent -> writes the gripper's working torque limit (RAM register, 0-1000). 100 % = 500, the limit LeRobot sets: never more."""
    def set_force(percent: float) -> None:
        wrapper = holder.get("robot")
        if wrapper is None:
            raise RuntimeError("bras pas encore connu")
        value = int(round(500 * max(20.0, min(100.0, float(percent))) / 100.0))
        wrapper.inner.bus.write("Torque_Limit", "gripper", value)
    return set_force


STIFF_P = {"shoulder_lift": 48, "elbow_flex": 48}     # « Stiff arm » (ADR-002): LeRobot sets 16 on every joint


def install_stiff_arm(log=print, gains: dict | None = None) -> None:
    """When the arm connects, write a higher P gain on the shoulder and the elbow, in the same torque-off moment as
    LeRobot's own configuration (SOFollower.configure writes P on each motor: only those two values are changed). The gains
    are read back and printed. LeRobot writes its own values again at the next connection: nothing stays in the servos."""
    from lerobot.robots.so_follower.so_follower import SOFollower

    gains = dict(STIFF_P if gains is None else gains)
    original = SOFollower.configure
    if getattr(original, "_stiff", False):
        return

    def configure(self) -> None:
        write = self.bus.write

        def stiff_write(name, motor, value, *args, **kwargs):
            if name == "P_Coefficient" and motor in gains:
                value = gains[motor]
            return write(name, motor, value, *args, **kwargs)

        self.bus.write = stiff_write
        try:
            original(self)
        finally:
            del self.bus.write                               # back to the class's own method
        try:
            read = {motor: int(self.bus.read("P_Coefficient", motor)) for motor in gains}
            log("Bras raide : gain P relu " + ", ".join(f"{m} {v}" for m, v in read.items()) + " (16 sur les autres).")
        except Exception as error:                           # reading back is a check only
            log(f"Bras raide : gains écrits, relecture impossible ({error}).")

    configure._stiff = True
    SOFollower.configure = configure


def make_grasp_checker(empty_rgb, top_camera, base_xy, radius_m: float = 0.025):
    """(image, piece_xy, shape, tool_xy) -> True when a piece of that shape is still seen within `radius_m` of where it was
    taken (ADR-002, D4: the grasp was false), False when there is none. The pieces along the arm are left out, as always."""
    import numpy as np

    from robot_control.target.conformity import WORK_AREA_M, analyse

    def check(image, piece_xy, shape, tool_xy):
        pieces = analyse(np.asarray(image), empty_rgb, top_camera, base_xy, tool_xy, regions=[WORK_AREA_M], ignore_shapes=frozenset())
        return any(np.linalg.norm(np.asarray(p.centre_m) - np.asarray(piece_xy)) <= radius_m and (shape is None or p.shape == shape)
                   for p in pieces)

    return check


def chunk_predictor(engine, noise_scale=1.0, near_noise_scale=None, runtime=None):
    """frame (erased pictures, state with the target posture, "__task") -> the whole chunk as (steps, 6), like LeRobot's RTC engine."""
    from contextlib import nullcontext
    from copy import copy

    import numpy as np
    import torch
    from lerobot.policies.utils import make_robot_action, prepare_observation_for_inference
    from robot_control.modes.async_inference import flow_noise, validate_noise_scale
    from robot_control.auto.noise import NoiseProfile

    noise_scale = validate_noise_scale(noise_scale)
    profile = NoiseProfile(noise_scale, near_noise_scale)
    import threading
    prediction_lock = threading.Lock()

    def compute(frame, snapshot):
        observation = copy(frame)
        task = observation.pop("__task")
        current_profile = profile
        if snapshot is not None:
            wanted = snapshot['settings']
            current_profile = NoiseProfile(wanted['noise_scale'], wanted['near_noise_scale'])
            engine._policy.config.num_steps = wanted['num_steps']
        scale = current_profile.scale(observation.get('observation.state'))
        autocast = (torch.autocast(device_type=engine._device.type)
                    if engine._device.type == "cuda" and engine._policy.config.use_amp else nullcontext())
        with torch.inference_mode(), autocast:
            observation = prepare_observation_for_inference(observation, engine._device, task, engine._robot_type)
            observation = engine._preprocessor(observation)
            noise = flow_noise(engine._policy, engine._device, scale)
            chunk = engine._policy.predict_action_chunk(observation, noise=noise)
            chunk = engine._postprocessor(chunk).squeeze(0).cpu()
        rows = []
        for action in chunk:
            values = make_robot_action(action, engine._dataset_features)
            rows.append([values[key] for key in engine._ordered_action_keys])
        result = np.array(rows, dtype=float)
        if snapshot is not None:
            from robot_control.target.trial import resample_path

            result = resample_path(result, wanted['speed'])[: wanted['horizon']]     # speed first, then how many steps are played
            runtime.mark_prediction(snapshot, scale)
        return result

    def predict(frame):
        # Resetting a piece may leave an obsolete worker finishing: never race shared processors/GPU state.
        with prediction_lock:
            return compute(frame, runtime.snapshot() if runtime is not None else None)

    return predict


def run_session(args, rest: list[str]) -> int:
    """so101 auto, real arm: the page, the controller and the arm in this one process (the model is loaded once)."""
    import signal

    from robot_control.auto.chunker import LiveChunker
    from robot_control.auto.controller import AutoController
    from robot_control.auto.real import CASES, SHAPE_CASES
    from robot_control.auto.session import Bridge, SessionLoop, SessionRunner, SessionSource
    from robot_control.auto.recorder import Recorder
    from robot_control.auto.state import AutoState
    from robot_control.auto.runtime import RuntimeTuning
    from robot_control.modes.auto_mode import serve_session
    from robot_control.rerun_view.cell import load_cameras
    from robot_control.rerun_view.kinematics import ArmKinematics
    from robot_control.twin.scene import load_scene

    state = AutoState(background=True)          # the control loop never waits for state.json (Windows locks)
    bridge = Bridge()
    build, empties = make_builder(print)
    if not all(name in empties for name in ("dessus", "pc", "paysage")):
        print("Pas de photo de la cellule vide : retirez les pièces, bras au repos, puis menu 3 → 1 (so101 vide).")
        return 1
    kinematics = ArmKinematics.from_file()
    import numpy as np
    from robot_control.target.trial import REST
    rest_tip = [float(v) for v in kinematics.tool_point(np.asarray(REST, float))[:2]]       # where the gripper stays between two pieces
    cameras = load_cameras()
    source = SessionSource(bridge, empties["dessus"], cameras["dessus"], [kinematics.base["x_m"], kinematics.base["y_m"]], rest_tip,
                           side=(empties["paysage"], cameras["paysage"]) if "paysage" in cameras else None)
    controller = AutoController(source, SessionRunner(bridge, prepare_drop=build.prepare_drop), load_scene(), state, CASES, tolerance=args.tolerance, shape_cases=SHAPE_CASES,
                                 ignore_shapes=frozenset() if args.stars else None, measure_deliveries=True)

    def make_loop(engine):
        chunk = int(getattr(engine._policy.config, "chunk_size", 50))
        if args.near_noise_scale is not None and state_size(engine) != 10:
            raise ValueError('Le mode progressif nécessite un modèle avec posture cible (10 valeurs).')
        from robot_control.auto.runtime import load_saved_settings

        supports = state_size(engine) == 10
        saved = load_saved_settings(state.folder, supports)            # « Garder comme défaut » on the page
        initial = {'noise_scale': args.noise_scale, 'near_noise_scale': args.near_noise_scale,
                   'num_steps': engine._policy.config.num_steps, 'inference': args.inference, **saved}
        if not args.stars:
            initial['stars'] = False                                   # --sans-etoiles on the command line wins over the saved settings
        runtime = RuntimeTuning(state.folder, initial, supports_target=supports)
        if saved:
            state.log("Réglages enregistrés relus (page : Garder comme défaut).")
        controller.live_settings = lambda: runtime.snapshot()['settings']      # tries per piece follow the page
        loop = SessionLoop(bridge, build, None, state_size(engine) > 6, control_file=state.control_file, log=state.log,
                           runtime=runtime, publish_runtime=state.set, recorder=Recorder(), record_file=state.folder / 'record.json')
        loop.chunker = LiveChunker(chunk_predictor(engine, args.noise_scale, args.near_noise_scale, runtime), args.inference, chunk=chunk)
        loop.grasp_checker = make_grasp_checker(empties["dessus"], cameras["dessus"], [kinematics.base["x_m"], kinematics.base["y_m"]])
        import torch
        device = str(engine._device)
        state.set(runtime=runtime.status(), device=device,
                  gpu_name=torch.cuda.get_device_name(engine._device) if engine._device.type == 'cuda' else 'CPU',
                  live_controls=True)
        state.log(f"Modèle chargé une fois ({args.inference}, paquets de {chunk} pas, bruit ×{args.noise_scale:g}) : la boucle tourne.")
        state.set(settings={'model': next((a.split('=', 1)[1] for a in rest if a.startswith('--policy.path=')), ''),
                            'inference': args.inference, 'noise_scale': args.noise_scale,
                            'near_noise_scale': args.near_noise_scale})
        if args.near_noise_scale is not None:
            state.log(f'Essai progressif : bruit {args.noise_scale:g} → {args.near_noise_scale:g}, écart de posture 20° → 5°. Non validé sur le bras.')
        return loop

    install_session(make_loop)
    from robot_control.auto.runtime import load_saved_settings

    if load_saved_settings(state.folder).get("stiff_arm"):
        install_stiff_arm(state.log)
        state.log("Bras raide demandé (Garder comme défaut) : gain P 48 sur l'épaule et le coude à la connexion. Essai comparatif, non validé.")
    from robot_control.link.service import RomoLink
    from robot_control.link.dual_camera import production_camera_measure

    from robot_control.link.automation import RomoAutomation

    romo = None
    if args.compare_dji:
        from robot_control.auto.camera_comparison import for_session
        controller.delivery_comparison = for_session(args.compare_dji, bridge, state)
        state.log('MODE COMPARATIF DJI : Romo indisponible, aucune connexion TCP ; pause après chaque dépose conforme.')
    else:
        romo = RomoLink(bridge, production_camera_measure(bridge, log=state.log), stop_robot=lambda: state.set_run(False), log=state.log)
        parallel_file = ROOT / 'robot_control_data/link/automation.json'
        parallel_trash = (json.loads(parallel_file.read_text(encoding='utf-8')).get('parallel_trash') is True
                          if parallel_file.exists() else False)
        controller.coordinator = RomoAutomation(romo, controller, state, parallel_trash=parallel_trash)
        if parallel_trash:
            state.log('Romo : tri des non-conformes pendant la prise de Pierre activé (trajets séparés confirmés).')
    finish = serve_session(controller, state, bridge, args.port, not args.no_page, args.start, args.once,
                           f"réel ({args.inference})", stop=lambda: signal.raise_signal(signal.SIGINT), romo=romo)
    from lerobot.scripts.lerobot_rollout import main as rollout_main

    sys.argv = ["lerobot-rollout", *[a for a in rest if not a.startswith("--display_data")]]
    try:
        rollout_main()
    finally:
        finish()
        state.flush()
    return 0


def main() -> int:
    from robot_control.modes.async_inference import validate_noise_scale
    from robot_control.auto.noise import DEFAULT_AUTO_NOISE, NoiseProfile

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--compare-dji', default=None, help='configuration du comparatif local DJI, sans Romo')
    parser.add_argument("--case", default="case_1_1", help="case de la zone d'échange (calibration/depose)")
    parser.add_argument("--rrd", type=Path, default=None, help="garder l'essai pour Rerun")
    parser.add_argument("--target-xy", type=float, nargs=2, default=None, metavar=("X", "Y"), help="position de la pièce (m, repère ArUco 0)")
    parser.add_argument("--timeout", type=float, default=None, help="secondes pour saisir avant de rentrer au repos")
    parser.add_argument("--result", type=Path, default=None, help="fichier JSON du résultat (mode automatique)")
    parser.add_argument("--control", type=Path, default=None, help="control.json de la page : Arrêter = retour au repos tout de suite")
    parser.add_argument("--session", action="store_true", help="mode automatique : un seul processus, le modèle chargé une fois")
    parser.add_argument("--noise-scale", type=validate_noise_scale, default=DEFAULT_AUTO_NOISE,
                        help="session automatique : bruit initial de 0 à 1 (défaut : 0.8 ; habituel : 1)")
    parser.add_argument('--near-noise-scale', type=validate_noise_scale, default=None,
                        help='session : essai progressif près de la posture cible, désactivé par défaut')
    parser.add_argument("--inference", choices=["sync", "async"], default="async", help="session : inférence des paquets")
    parser.add_argument("--port", type=int, default=8765, help="session : port de la page")
    parser.add_argument("--no-page", action="store_true", help="session : pas de page")
    parser.add_argument("--start", action="store_true", help="session : démarrer tout de suite")
    parser.add_argument("--once", action="store_true", help="session : s'arrêter quand il n'y a plus de pièce")
    parser.add_argument("--etoiles", dest="stars", action="store_true", help="session : traiter aussi les étoiles (ignorées par défaut)")
    parser.add_argument("--tolerance", type=float, default=None, help="session : tolérance de taille d'une pièce conforme")
    args, rest = parser.parse_known_args()
    NoiseProfile(args.noise_scale, args.near_noise_scale)
    rest = [a for a in rest if a != "--"]
    if args.session:
        return run_session(args, rest)
    task =next((a.split("=", 1)[1] for a in rest if a.startswith("--task=")), "")

    shared = install_v2(make_factory(args.case, task, target_xy=args.target_xy, timeout_s=args.timeout), result_file=args.result, control_file=args.control)
    if args.rrd is not None:          # the trace wraps the v2 loop: it sees the orders really sent
        spec = importlib.util.spec_from_file_location("rollout_rerun", ROOT / "scripts" / "rollout_rerun.py")
        trace_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(trace_module)
        import rerun as rr

        from robot_control.rerun_view.live import ModelTrace
        from robot_control.rerun_view.recording import APPLICATION

        args.rrd.parent.mkdir(parents=True, exist_ok=True)
        rr.init(APPLICATION, recording_id=args.rrd.stem)
        rr.save(str(args.rrd))
        trace_module.install_trace(ModelTrace(rr.get_global_data_recording(), camera_names=["dessus", "pc", "paysage"]))

    from lerobot.scripts.lerobot_rollout import main as rollout_main

    sys.argv = ["lerobot-rollout", *[a for a in rest if not a.startswith("--display_data")]]
    try:
        rollout_main()
    finally:
        if args.result is not None and not args.result.exists():
            shared["write_result"]()
        if args.rrd is not None:
            import rerun as rr

            rr.get_global_data_recording().flush()
            print(f"Essai enregistré pour Rerun : {args.rrd}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
