"""The `pickplace` mode: a guided recording session for the good-piece
pick-and-place demonstrations. One series of episodes per start position, the
first series creates the dataset, the next ones resume it, and every series is
written to a journal (the project asks to keep a trace of the attempts).

Not exercised against real hardware yet — see docs/etape-1-enregistrement.md.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Callable

from lerobot.utils.constants import HF_LEROBOT_HOME

from robot_control.modes.record import DATASET_ORG


def dataset_exists(dataset_name: str, home: Path = HF_LEROBOT_HOME) -> bool:
    return (home / DATASET_ORG / f"so101_{dataset_name}").exists()


def _journal(path: Path, position: int, episodes: int, code: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    status = "ok" if code == 0 else f"ERREUR (code {code})"
    with path.open("a", encoding="utf-8") as file:
        file.write(f"{datetime.now():%Y-%m-%d %H:%M} position {position} : {episodes} épisodes demandés, {status}\n")


def run_pickplace(
    record_series: Callable[[int, bool], int],
    dataset_exists: Callable[[], bool],
    journal_path: Path,
    positions: int = 5,
    episodes_per_position: int = 10,
    input_fn: Callable[[str], str] = input,
) -> int:
    resume = dataset_exists()
    for position in range(1, positions + 1):
        answer = input_fn(
            f"\n=== Position {position}/{positions} ===\n"
            f"Posez la pièce sur le repère {position}. Entre deux épisodes, vous aurez le temps de la remettre.\n"
            "Entrée = lancer la série, q = arrêter : "
        ).strip().lower()
        if answer == "q":
            print("Session arrêtée. Relancez pour reprendre : les épisodes déjà faits sont conservés.")
            return 0
        code = record_series(episodes_per_position, resume)
        _journal(journal_path, position, episodes_per_position, code)
        if code != 0:
            print(f"L'enregistrement s'est arrêté avec une erreur (code {code}). Voir {journal_path}.")
            return code
        resume = True
    print(f"\nTerminé : {positions} positions enregistrées. Relisez les épisodes avant l'entraînement (menu Record vidéo).")
    return 0
