"""The `push` mode: send a recorded dataset to the Hugging Face Hub (private),
check that every file arrived with the same size, and optionally move the
local copy to the Windows Recycle Bin to free disk space.

The flow is tested with a fake hub; `LeRobotHub` below is the real glue.
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Protocol

from robot_control.modes.record import DATASET_ORG

# LeRobot writes raw frames here while recording; they are never uploaded.
TEMPORARY_DIRS = ("images/",)


@dataclass
class LocalDataset:
    name: str
    root: Path
    episodes: int
    size_mb: float


def list_local_datasets(home: Path) -> list[LocalDataset]:
    base = Path(home) / DATASET_ORG
    if not base.exists():
        return []
    found = []
    for root in sorted(base.iterdir()):
        info = root / "meta" / "info.json"
        if not info.exists():
            continue
        episodes = json.loads(info.read_text(encoding="utf-8")).get("total_episodes", 0)
        size = sum(p.stat().st_size for p in root.rglob("*") if p.is_file()) / 1e6
        found.append(LocalDataset(root.name.removeprefix("so101_"), root, episodes, size))
    return found


def default_repo_id(name: str, org: str) -> str:
    return f"{org}/so101_{name.lower()}"


def local_file_sizes(root: Path) -> dict[str, int]:
    sizes = {}
    for path in Path(root).rglob("*"):
        rel = path.relative_to(root).as_posix()
        if path.is_file() and not rel.startswith(TEMPORARY_DIRS):
            sizes[rel] = path.stat().st_size
    return sizes


def compare_upload(local: dict[str, int], remote: dict[str, int]) -> tuple[list[str], list[str]]:
    missing = [f for f in local if f not in remote]
    different = [f for f in local if f in remote and remote[f] != local[f]]
    return missing, different


def repo_id_from_answer(answer: str, suggested: str) -> str:
    """Accepts what people paste: empty (keep the suggestion), a Hugging Face URL, or just the
    organisation; a lone organisation keeps the suggested dataset name."""
    text = answer.strip().rstrip("/")
    for prefix in ("https://huggingface.co/", "http://huggingface.co/", "huggingface.co/"):
        if text.startswith(prefix):
            text = text[len(prefix):]
    if text.startswith("datasets/"):
        text = text[len("datasets/"):]
    if not text:
        return suggested
    if "/" not in text:
        return f"{text}/{suggested.split('/')[-1]}"
    return text


class Hub(Protocol):
    def push(self, root: Path, repo_id: str) -> None: ...
    def remote_sizes(self, repo_id: str) -> dict[str, int]: ...
    def trash(self, path: Path) -> None: ...


def run_push(home: Path, org: str, hub: Hub, input_fn: Callable[[str], str] = input) -> int:
    datasets = list_local_datasets(home)
    if not datasets:
        print(f"Aucun enregistrement local dans {Path(home) / DATASET_ORG}.")
        return 1

    print("\nEnregistrements sur ce PC :")
    for i, ds in enumerate(datasets, start=1):
        print(f"  {i}. {ds.name:<25} {ds.episodes:>4} épisodes   {ds.size_mb:>7.0f} Mo")
    choice = input_fn("Lequel envoyer (numéro) : ").strip()
    if not choice.isdigit() or not 1 <= int(choice) <= len(datasets):
        print("Annulé.")
        return 1
    ds = datasets[int(choice) - 1]

    suggested = default_repo_id(ds.name, org)
    repo_id = repo_id_from_answer(input_fn(f"Dépôt Hugging Face [{suggested}] (Entrée = proposé) : "), suggested)
    if input_fn(f"Envoyer '{ds.name}' vers {repo_id} (privé) ? (o/N) : ").strip().lower() != "o":
        print("Annulé.")
        return 1

    print("Envoi en cours (quelques minutes selon le réseau)...")
    hub.push(ds.root, repo_id)

    print("Vérification des fichiers en ligne...")
    missing, different = compare_upload(local_file_sizes(ds.root), hub.remote_sizes(repo_id))
    if missing or different:
        print(f"Envoi incomplet : {len(missing)} fichier(s) manquant(s), {len(different)} de taille différente.")
        for name in (missing + different)[:10]:
            print(f"  - {name}")
        print("La copie locale est conservée. Relancez l'envoi.")
        return 1
    print(f"Envoi vérifié : https://huggingface.co/datasets/{repo_id}")

    if input_fn("Mettre la copie locale à la corbeille pour libérer de la place ? (o/N) : ").strip().lower() == "o":
        hub.trash(ds.root)
        print(f"Copie locale ({ds.size_mb:.0f} Mo) mise à la corbeille. Videz la corbeille pour libérer l'espace.")
    return 0


class LeRobotHub:
    def push(self, root: Path, repo_id: str) -> None:
        from lerobot.datasets import LeRobotDataset

        LeRobotDataset(repo_id, root=root).push_to_hub(private=True, tags=["so101", "pick-and-place"])

    def remote_sizes(self, repo_id: str) -> dict[str, int]:
        from huggingface_hub import HfApi

        info = HfApi().dataset_info(repo_id, files_metadata=True)
        return {s.rfilename: s.size for s in info.siblings}

    def trash(self, path: Path) -> None:
        # Recycle Bin rather than a permanent delete, so a mistake stays recoverable.
        script = (
            "Add-Type -AssemblyName Microsoft.VisualBasic; "
            "[Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory("
            f"'{path}', 'OnlyErrorDialogs', 'SendToRecycleBin')"
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", script], check=True)
