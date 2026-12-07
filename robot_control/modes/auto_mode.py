"""`so101 auto`: the automatic mode, on the real cell or, with --jumeau, in the digital twin.

The camera sees the pieces, the queue picks the next one, the arm takes it (conform: exchange zone, non-conform: trash),
the page (http://127.0.0.1:8765) shows the queue and has Marche / Arrêter. The terminal prints the same lines.
Before the first run of a session: `so101 vide` (picture of the empty cell, cameras where they stay).
"""

from __future__ import annotations

import webbrowser

from robot_control.auto.controller import AutoController
from robot_control.auto.real import CASES, SHAPE_CASES
from robot_control.auto.state import AutoState
from robot_control.auto.web import start_in_thread
from robot_control.modes.async_inference import validate_noise_scale
from robot_control.auto.noise import DEFAULT_AUTO_NOISE, NoiseProfile

DEFAULT_TWIN_PIECES = "circle:0.12:-0.15 hexagon:0.06:-0.22 triangle:0.16:-0.20"


def parse_pieces(text: str) -> dict:
    """"circle:0.12:-0.15 star:0.06:-0.22" -> {"circle": (0.12, -0.15), "star": (0.06, -0.22)}"""
    pieces = {}
    for item in text.split():
        shape, x, y = item.split(":")
        if shape not in ("circle", "hexagon", "star", "triangle"):
            raise ValueError(f"Forme inconnue : {shape} (circle, hexagon, star, triangle)")
        pieces[shape] = (float(x), float(y))
    return pieces


def _launch(controller: AutoController, state: AutoState, port: int, with_page: bool, start: bool, mode: str, once: bool) -> int:
    original_log = state.log

    def log(line: str) -> None:
        print(line, flush=True)
        original_log(line)

    state.log = log
    state.set(mode=mode, status="arrêté")
    state.set_run(start)
    server = None
    if with_page:
        try:
            server = start_in_thread(state.folder, port, journal=state.journal.since, observation=state.comparison_snapshot)
            url = f"http://127.0.0.1:{port}"
            print(f"Page : {url}  ({'en marche' if start else 'cliquer sur Marche pour démarrer'})")
            webbrowser.open(url)
        except OSError as error:
            print(f"Page indisponible ({error}) : le mode automatique continue dans le terminal.")
    if not with_page and not start:
        print("Sans page, il faut --demarrer pour que le robot travaille.")
    try:
        controller.run(stop_when_empty=once)
    except KeyboardInterrupt:
        print("\nArrêté (Ctrl+C).")
    finally:
        state.set(status="arrêté")
        state.set_run(False)
        if server is not None:
            server.shutdown()
    print(f"Bilan : {controller.delivered} déposée(s), {controller.trashed} jetée(s), {controller.failed} échec(s).")
    return 0


def run_auto_twin(model: str, pieces_text: str, mode: str, port: int, with_page: bool, start: bool, device: str = "cuda",
                  noise_scale: float = DEFAULT_AUTO_NOISE, near_noise_scale: float | None = None) -> int:
    from robot_control.auto.twin_world import TwinWorld
    from robot_control.twin.scene import load_scene

    NoiseProfile(noise_scale, near_noise_scale)
    world = TwinWorld(model, parse_pieces(pieces_text), mode=mode, device=device, noise=validate_noise_scale(noise_scale),
                      near_noise=near_noise_scale)
    state = AutoState()
    world.on_picture = state.save_view                      # the page shows the simulated top view while the arm moves
    if hasattr(world, 'chunks'):
        from robot_control.auto.runtime import RuntimeTuning
        import torch

        world.runtime = RuntimeTuning(state.folder, {'noise_scale': noise_scale, 'near_noise_scale': near_noise_scale,
            'num_steps': world.chunks.policy.config.num_steps, 'inference': mode}, supports_target=world.chunks.state_size() == 10)
        world.on_runtime = state.set
        state.set(runtime=world.runtime.status(), live_controls=True,
                  settings={'model': model}, device=world.chunks.device,
                  gpu_name=torch.cuda.get_device_name() if world.chunks.device == 'cuda' else 'CPU')
    controller = AutoController(world, world, load_scene(), state, CASES, shape_cases=SHAPE_CASES)
    return _launch(controller, state, port, with_page, start, f"jumeau ({mode})", once=False)


def serve_session(controller: AutoController, state: AutoState, bridge, port: int, with_page: bool, start: bool, once: bool,
                  mode: str, stop, romo=None) -> callable:
    """The page and the controller in background threads of the arm's process. Returns `finish()` to call when the arm's
    loop ends. `stop()` ends the arm's loop (used with --une-fois when no piece is left)."""
    import threading

    original_log = state.log

    def log(line: str) -> None:
        print(line, flush=True)
        original_log(line)

    state.log = log
    state.set(mode=mode, status="arrêté")
    state.set_run(start)
    server = None
    if with_page:
        try:
            server = start_in_thread(state.folder, port, camera=getattr(bridge, "latest", None),
                                     romo=romo, journal=state.journal.since,
                                     observation=state.comparison_snapshot)
            url = f"http://127.0.0.1:{port}"
            print(f"Page : {url}  ({'en marche' if start else 'cliquer sur Marche pour démarrer'})")
            webbrowser.open(url)
        except OSError as error:
            print(f"Page indisponible ({error}) : le mode automatique continue dans le terminal.")
    if not with_page and not start:
        print("Sans page, il faut --demarrer pour que le robot travaille.")

    def work() -> None:
        try:
            controller.run(stop_when_empty=once)
        except Exception as error:                      # a crash of the controller must not leave the arm running unseen
            log(f"Le contrôleur s'est arrêté : {error}")
        stop()

    threading.Thread(target=work, daemon=True).start()

    def finish() -> None:
        if romo is not None:
            romo.off()                  # closes the port; a dialogue in progress ends in a fault, announced to Romo
        bridge.quit.set()
        state.set(status="arrêté")
        state.set_run(False)
        if server is not None:
            server.shutdown()
        print(f"Bilan : {controller.delivered} déposée(s), {controller.trashed} jetée(s), {controller.failed} échec(s).")

    return finish


def run_auto_real(follower_port: str, follower_id: str, cameras: dict, backend, model: str, port: int, with_page: bool,
                  start: bool, once: bool, tolerance: float | None, inference: str = "async", call=None,
                  noise_scale: float = DEFAULT_AUTO_NOISE, near_noise_scale: float | None = None,
                  with_stars: bool = False, compare_dji: str | None = None) -> int:
    """One process for the whole session (scripts/rollout_v2.py --session): the model is loaded once, the pieces follow each other."""
    import subprocess
    import sys
    noise_scale = validate_noise_scale(noise_scale)
    NoiseProfile(noise_scale, near_noise_scale)

    from robot_control.auto.real import V2_SCRIPT
    from robot_control.modes.test_model import rollout_command
    from robot_control.modes.train_commands import CAMERA_RENAME_SMOLVLA
    from robot_control.target.live_scene import load_empty_cells

    missing = [name for name in ("dessus", "pc", "paysage") if name not in cameras]
    if missing:
        print(f"Caméras manquantes : {', '.join(missing)} (menu 2 → 4).")
        return 1
    empties = load_empty_cells()
    if not all(name in empties for name in ("dessus", "pc", "paysage")):
        print("Pas de photo de la cellule vide : retirez les pièces, bras au repos, puis menu 2 → 2 (so101 vide).")
        return 1
    try:
        import torch

        device = "cuda" if torch.cuda.is_available() else "cpu"
    except Exception:
        device = "cpu"
    if device == "cpu":
        print("Pas de carte graphique : le modèle serait beaucoup trop lent.")
        return 1
    command = rollout_command(model, "smolvla", follower_port, follower_id, cameras, backend, device, task="Pick up the piece",
                              duration_s=0, rename_map=CAMERA_RENAME_SMOLVLA)
    argv = [sys.executable, str(V2_SCRIPT), "--session", "--inference", inference, "--port", str(port)]
    argv += ["--noise-scale", str(noise_scale)]
    if near_noise_scale is not None:
        argv += ["--near-noise-scale", str(near_noise_scale)]
    argv += ["--no-page"] * (not with_page) + ["--start"] * start + ["--once"] * once
    if compare_dji:
        argv += ["--compare-dji", str(compare_dji)]
    if with_stars:
        argv.append("--etoiles")
    if tolerance is not None:
        argv += ["--tolerance", str(tolerance)]
    argv += ["--", *command]
    print(f"Modèle : {model} ({inference}, bruit ×{noise_scale:g}). Il se charge une fois ; la page s'ouvre quand le bras est connecté.")
    return (call or subprocess.call)(argv)
