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


def use_fast_encoding(existing_codecs: set[str] | None) -> bool:
    """Fast settings encode H.264 while recording (save in ~0.1 s instead of
    ~15 s, measured on the lab PC). A dataset already recorded in another codec
    keeps it: LeRobot appends episodes to the same video files."""
    if existing_codecs is None:
        return True
    written = set(existing_codecs) - {None}  # no codec yet: no video written so far
    return not written or written == {"h264"}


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
            f"\n===== {recorder.dataset_label} : {recorder.episode_count} épisode(s) enregistré(s), "
            f"prochain : n°{recorder.episode_count + 1} =====\n"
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
            print(f"Épisode n°{recorder.episode_count} enregistré ({result.seconds:.0f} s).")
        else:
            print("Épisode annulé, rien n'est enregistré.")
