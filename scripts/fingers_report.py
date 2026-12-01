r"""Proposes the "piece held" ranges per pair of fingers from the try journal. It only prints: nothing is written.

Usage: .venv\Scripts\python.exe scripts\fingers_report.py [--closed 1.0]
The journal is robot_control_data\auto\essais.jsonl (one line per try, written by the cell). Copy a proposal into
robot_control_data\link\fingers.json by hand once it rests on enough grasps seen by the camera.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))

from robot_control.link.fingers import suggest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--closed", type=float, default=1.0, help="lecture de la pince fermée à vide (%)")
    parser.add_argument("--journal", type=Path, default=PROJECT / "robot_control_data" / "auto" / "essais.jsonl")
    args = parser.parse_args()
    try:
        lines = args.journal.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        print(f"Journal illisible : {error}")
        return 1
    events = []
    for line in lines:
        try:
            events.append(json.loads(line))
        except ValueError:
            continue
    result = suggest(events, args.closed)
    if not result:
        print("Aucune prise confirmée avec l'ouverture notée : rien à proposer.")
        return 0
    for (fingers, shape), item in sorted(result.items()):
        low, high = item["proposal"]
        note = " REFUSÉ : trop près de la pince fermée à vide" if item["refused"] else ""
        few = "  (peu de prises : à confirmer)" if item["n"] < 5 else ""
        print(f"{fingers:12s} {shape:9s} {item['n']:3d} prises, vues de {item['min']:.1f} à {item['max']:.1f} % -> "
              f"proposé [{low:.1f}, {high:.1f}]{note}{few}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
