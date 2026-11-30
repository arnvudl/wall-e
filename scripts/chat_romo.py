r"""The fake Romo window of the "double chat": plays Pierre's script against scripts\chat_ia.py on this PC.

python scripts\chat_romo.py               one key press at each step ("n" = piece not detected, "s" = STOP)
python scripts\chat_romo.py --auto        the whole script at once
"""

from __future__ import annotations

import argparse
import socket
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))

from robot_control.link import romo_fake, tcp


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=tcp.DEFAULT_PORT)
    parser.add_argument("--puzzles", type=int, default=1)
    parser.add_argument("--auto", action="store_true", help="dérouler tout le script sans attendre le clavier")
    args = parser.parse_args()
    try:
        with socket.create_connection((tcp.LOCAL_HOST, args.port), timeout=10) as connection:
            connection.settimeout(None)         # Romo waits as long as needed
            if args.auto:
                romo_fake.play(connection, args.puzzles)
            else:
                romo_fake.play(connection, args.puzzles, ask=input)
    except (OSError, EOFError, romo_fake.UnexpectedAnswer) as error:
        print(f"ÉCHEC : {error}")
        return 1
    except KeyboardInterrupt:
        return 1
    print("Script de Pierre terminé sans réponse inattendue.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
