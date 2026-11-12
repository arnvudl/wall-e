"""`so101 auto`: the automatic mode, on the real cell or, with --jumeau, in the digital twin.

The camera sees the pieces, the queue picks the next one, the arm takes it (conform: exchange zone, non-conform: trash),
the page (http://127.0.0.1:8765) shows the queue and has Marche / Arrêter. The terminal prints the same lines.
Before the first run of a session: `so101 vide` (picture of the empty cell, cameras where they stay).
"""

from __future__ import annotations

import webbrowser
from pathlib import Path

from robot_control.auto.controller import AutoController
from robot_control.auto.real import CASES, DEFAULT_MODEL, ArmRunner, CameraSource
from robot_control.auto.state import AutoState
from robot_control.auto.web import start_in_thread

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
            server = start_in_thread(state.folder, port)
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


def run_auto_twin(model: str, pieces_text: str, mode: str, port: int, with_page: bool, start: bool, device: str = "cuda") -> int:
    from robot_control.auto.twin_world import TwinWorld
    from robot_control.twin.scene import load_scene

    world = TwinWorld(model, parse_pieces(pieces_text), mode=mode, device=device)
    state = AutoState()
    world.on_picture = state.save_view                      # the page shows the simulated top view while the arm moves
    controller = AutoController(world, world, load_scene(), state, CASES)
    return _launch(controller, state, port, with_page, start, f"jumeau ({mode})", once=False)


def run_auto_real(follower_port: str, follower_id: str, cameras: dict, backend, model: str, port: int, with_page: bool,
                  start: bool, once: bool, tolerance: float | None) -> int:
    from robot_control.rerun_view.cell import load_cameras
    from robot_control.rerun_view.kinematics import ArmKinematics
    from robot_control.target.live_scene import load_empty_cells
    from robot_control.twin.scene import load_scene

    missing = [name for name in ("dessus", "pc", "paysage") if name not in cameras]
    if missing:
        print(f"Caméras manquantes : {', '.join(missing)} (menu 6 → Caméras).")
        return 1
    empties = load_empty_cells()
    if not all(name in empties for name in ("dessus", "pc", "paysage")):
        print("Pas de photo de la cellule vide : retirez les pièces, bras au repos, puis menu 4 → 4 (so101 vide).")
        return 1
    top_camera = load_cameras()["dessus"]
    kinematics = ArmKinematics.from_file()
    source = CameraSource(cameras["dessus"], empties["dessus"], top_camera, [kinematics.base["x_m"], kinematics.base["y_m"]])
    try:
        import torch

        device = "cuda" if torch.cuda.is_available() else "cpu"
    except Exception:
        device = "cpu"
    if device == "cpu":
        print("Pas de carte graphique : le modèle serait beaucoup trop lent.")
        return 1
    state = AutoState()
    runner = ArmRunner(follower_port, follower_id, cameras, backend, model, device, control_file=state.control_file)
    controller = AutoController(source, runner, load_scene(), state, CASES, tolerance=tolerance)
    print(f"Modèle : {model}. Premier tour : la caméra du dessus regarde le tapis.")
    return _launch(controller, state, port, with_page, start, "réel", once)
