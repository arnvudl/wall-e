r"""Voir la page du robot SANS le bras, ni les caméras, ni Romo : un état simulé (chargement, puis conversation Romo / WALL-E).

    .venv\Scripts\python.exe scripts\apercu_interface.py            # puis ouvrir http://127.0.0.1:8777
    .venv\Scripts\python.exe scripts\apercu_interface.py --attente 30 # chargement plus long

Rien n'est envoyé au bras : le serveur est le vrai (robot_control/auto/web.py), l'état est inventé. Ctrl+C pour arrêter.
"""

from __future__ import annotations

import argparse
import tempfile
import threading
import time
import webbrowser
from pathlib import Path

import numpy as np

from robot_control.auto.state import AutoState
from robot_control.auto.web import start_in_thread

SCRIPT = [
    ("Romo : reçu : ROMO_ONLINE@", 2), ("Romo : envoyé : IA_ONLINE@", 1), ("Romo : reçu : START@", 3), ("Romo : envoyé : START_OK@", 1),
    ("Romo : reçu : DEMANDE,ETOILE@", 4), ("Pièce 1 : étoile conforme, je la prends.", 3), ("Romo : envoyé : RESERVE_ZONE@", 2),
    ("Romo : reçu : ZONE_OK@", 2), ("Pièce 1 déposée.", 3), ("Romo : envoyé : FORME_PRESENTE,ETOILE,52,48,10@", 2),
    ("Romo : reçu : ZONE_LIBRE@", 3), ("Romo : envoyé : ACK@", 1), ("Romo : reçu : DEMANDE,TRIANGLE@", 5), ("Romo : envoyé : FORME_ABSENTE@", 2),
]


def fake_picture(width: int = 640, height: int = 360) -> np.ndarray:
    import cv2

    image = np.full((height, width, 3), 58, np.uint8)
    cv2.rectangle(image, (40, 30), (width - 40, height - 30), (90, 90, 90), 2)
    cv2.circle(image, (200, 180), 26, (60, 200, 90), -1)
    cv2.rectangle(image, (360, 150), (400, 190), (230, 60, 60), -1)
    cv2.putText(image, "APERCU : IMAGE INVENTEE", (60, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (240, 240, 240), 2)
    return image


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--attente", type=float, default=12.0, help="secondes d'écran de chargement avant l'état prêt (12 par défaut)")
    parser.add_argument("--port", type=int, default=8777)
    args = parser.parse_args()
    state = AutoState(Path(tempfile.mkdtemp(prefix="apercu-")), background=False)
    picture = fake_picture()
    server = start_in_thread(state.folder, args.port, camera=lambda name: picture, journal=state.journal.since)
    url = f"http://127.0.0.1:{args.port}"
    print(f"Aperçu : {url}  (chargement {args.attente:.0f} s, puis état simulé). Ctrl+C pour arrêter.")
    webbrowser.open(url)

    def play() -> None:
        time.sleep(args.attente * 0.5)
        state.set(mode="aperçu", status="arrêté")                                   # 'Cellule' and 'Caméras' done, the model not yet
        state.log("Aperçu : état simulé, le bras n'est pas connecté.")
        time.sleep(args.attente * 0.5)
        state.set(live_controls=True, runtime={"session_id": "apercu", "revision": 1, "prediction_revision": None, "supports_target": False,
                                               "active": {"noise_scale": .55, "num_steps": 10, "inference": "async"},
                                               "requested": {"noise_scale": .55, "num_steps": 10, "inference": "async", "cases": {}}})
        while True:
            for line, pause in SCRIPT:
                state.log(line)
                time.sleep(pause)
            time.sleep(4)

    threading.Thread(target=play, daemon=True).start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()
