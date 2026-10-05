"""The `rec` mode: record demonstrations one episode at a time from a small menu.

  1. Enregistrer un épisode   (starts recording; press 2 to stop and save it,
                               d to throw it away)
  3. Quitter                  (saves the dataset and disconnects)

The menu logic lives here and is tested with a fake recorder; the LeRobot glue
(cameras, arms, dataset) is in `robot_control/hardware/recorder.py` and has not
been exercised beyond what was run at the lab.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable, Protocol


def clean_dataset_name(name: str) -> str:
    """Dataset names become folder names and Hugging Face repo ids, where '/'
    means "sub-folder": keep only letters, digits, '_' and '-'."""
    name = re.sub(r"[/\\]+", "-", name.strip())
    name = re.sub(r"\s+", "_", name)
    name = re.sub(r"[^A-Za-z0-9_-]", "", name)
    return name.strip("-_")


@dataclass
class EpisodeResult:
    status: str  # "saved" or "discarded"
    seconds: float


class Recorder(Protocol):
    episode_count: int
    dataset_label: str

    def record_episode(self) -> EpisodeResult: ...


def run_rec_menu(recorder: Recorder, input_fn: Callable[[str], str] = input) -> None:
    while True:
        print(
            f"\n===== Enregistrement : {recorder.dataset_label} ({recorder.episode_count} épisode(s)) =====\n"
            "  1. Enregistrer un épisode\n"
            "  2. Stopper l'enregistrement (pendant un épisode)\n"
            "  3. Quitter et sauvegarder"
        )
        choice = input_fn("> ").strip().lower()
        if choice in ("3", "q"):
            return
        if choice == "2":
            print("Aucun épisode en cours : tapez 1 pour en lancer un. Le 2 sert à stopper un épisode déjà lancé.")
            continue
        if choice != "1":
            print("Choix inconnu : 1, 2 ou 3.")
            continue

        try:
            result = recorder.record_episode()
        except Exception as error:
            print(f"\nErreur pendant l'épisode : {error}\nLa session s'arrête, ce qui est déjà enregistré est conservé.")
            return
        if result.status == "saved":
            print(f"Épisode enregistré ({result.seconds:.0f} s). Total : {recorder.episode_count}.")
        else:
            print("Épisode annulé, rien n'est enregistré.")
