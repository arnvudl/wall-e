r"""Our window of the "double chat" with Romo. No arm and no camera are driven.

Simulation on this PC (start this one first):  python scripts\chat_ia.py --auto
Real Romo (manual only):                       python scripts\chat_ia.py --hote <address of this PC> --port <port>
"""

from __future__ import annotations

import argparse
import queue
import socket
import sys
import threading
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))

from robot_control.link import tcp
from robot_control.link.protocol import Phase


def journal() -> Callable[[str], None]:
    folder = PROJECT / "robot_control_data" / "link"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"journal-{datetime.now():%Y%m%d}.log"

    def log(line: str) -> None:
        text = f"{datetime.now():%H:%M:%S} {line}"
        print(text, flush=True)
        with path.open("a", encoding="utf-8") as file:
            file.write(text + "\n")

    return log


def keyboard() -> queue.Queue[str]:
    lines: queue.Queue[str] = queue.Queue()

    def read() -> None:
        for line in sys.stdin:
            lines.put(line)
        lines.put("defaut")                     # no operator any more

    threading.Thread(target=read, daemon=True).start()
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    side = parser.add_mutually_exclusive_group()
    side.add_argument("--serveur", action="store_true", help="attendre la connexion de Romo (par défaut)")
    side.add_argument("--client", action="store_true", help="se connecter à Romo")
    parser.add_argument("--hote", default=tcp.LOCAL_HOST, help="adresse d'écoute, ou de Romo avec --client")
    parser.add_argument("--port", type=int, default=tcp.DEFAULT_PORT)
    parser.add_argument("--auto", action="store_true", help="répondre tout seul (simulation sur ce PC seulement)")
    args = parser.parse_args()
    log = journal()
    try:
        if args.auto:
            tcp.check_auto(args.hote, args.hote)
        else:
            log("Mode MANUEL. Un message peut faire bouger Romo : ne confirmez « posee » qu'une fois les mains sorties.")
        if args.client:
            connection = socket.create_connection((args.hote, args.port), timeout=10)
        else:
            server = tcp.listen(args.hote, args.port)
            log(f"En attente de Romo sur {args.hote}:{args.port} (Ctrl+C pour quitter)")
            with server:
                connection = tcp.accept_one(server)
        log("connecté")
        state = tcp.run_session(connection, commands=None if args.auto else keyboard(), auto=args.auto, log=log)
    except KeyboardInterrupt:
        return 1
    except (OSError, ValueError) as error:
        log(f"Erreur : {error}")
        return 1
    return 0 if state.phase is Phase.ARRET else 1


if __name__ == "__main__":
    sys.exit(main())
