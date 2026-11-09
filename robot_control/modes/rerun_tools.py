"""`so101 rerun …`: look at the recordings and the model trials in the Rerun viewer (read-only on the recordings).

  episode : one episode in 3D in the calibrated cell, optionally next to the MuJoCo twin replaying its orders;
  qualite : checks all episodes, lists the ones to review, and serves them as a local Rerun catalog;
  ouvrir  : opens a Rerun file (a model trial kept by `so101 test-model`, by default the latest one).
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

from robot_control.rerun_view.episode import DATASETS_ROOT

CATALOG_PORT = 9876


def local_datasets(root: Path = DATASETS_ROOT, suffix: str = "_V2") -> list[str]:
    """The datasets of this campaign on this PC (their folder name without "so101_")."""
    if not Path(root).is_dir():
        return []
    return sorted(p.name.removeprefix("so101_") for p in Path(root).iterdir()
                  if p.is_dir() and p.name.startswith("so101_") and p.name.endswith(suffix) and (p / "meta" / "info.json").is_file())


def latest_file(folder: Path) -> Path | None:
    files = sorted(Path(folder).glob("*.rrd"), key=lambda p: p.stat().st_mtime) if Path(folder).is_dir() else []
    return files[-1] if files else None


def run_episode(dataset: str, episode: int, twin: bool = False, twin_pictures_every: int = 0, every: int = 1,
                open_viewer: bool = True) -> int:
    from robot_control.rerun_view.episode import dataset_root, read_episode
    from robot_control.rerun_view.recording import OUTPUT_DIR, recording_id, save_episode

    root = dataset_root(dataset)
    if not root.is_dir():
        print(f"Jeu de données introuvable : {root}")
        return 1
    try:
        data = read_episode(root, episode)
    except KeyError as error:
        print(error.args[0])
        return 1
    if twin:
        try:
            import mujoco  # noqa: F401
        except ImportError:
            print("Le jumeau a besoin de MuJoCo : pip install -e .[twin] (voir le CHANGELOG).")
            return 1
    path = OUTPUT_DIR / "episodes" / f"{recording_id(data.dataset, episode, 'jumeau' if twin else '')}.rrd"
    print(f"{data.dataset}, épisode {episode} : {len(data.timestamps)} images, « {data.task} »"
          + (" ; le jumeau rejoue les ordres (une minute environ)" if twin else ""))
    report = save_episode(data, path, every=every, twin=twin, twin_pictures_every=twin_pictures_every, spawn=open_viewer)
    print(f"Fichier : {path}")
    print("Problèmes : " + (", ".join(report["problemes"]) or "aucun"))
    if twin:
        print(f"Jumeau : {'pièce déposée' if report['jumeau_reussi'] else 'pièce PAS déposée'}, écart moyen au vrai bras "
              f"{report['jumeau_ecart_moyen_deg']}° (max {report['jumeau_ecart_max_deg']}°)")
    return 0


def run_quality(datasets: list[str] | None = None, pictures_every: int = 0, serve: bool = False,
                input_fn: Callable[[str], str] = input) -> int:
    from robot_control.rerun_view import catalog

    datasets = datasets or local_datasets()
    if not datasets:
        print(f"Aucun jeu de données _V2 dans {DATASETS_ROOT}.")
        return 1
    rows = []
    for dataset in datasets:
        rows += catalog.dataset_reports(dataset)
    print(catalog.format_report(rows))
    print(f"\nTableau complet : {catalog.write_report(rows)}")
    if not serve:
        return 0
    print("\nFichiers Rerun des épisodes (seuls les nouveaux sont refaits)...")
    for dataset in datasets:
        catalog.build_files(dataset, pictures_every=pictures_every)
    with catalog.start_server(datasets, port=CATALOG_PORT) as server:
        table = catalog.flagged_from_catalog(server, datasets)
        print(f"\nCatalogue Rerun : {len(table)} épisodes signalés (requête sur les propriétés des fichiers).")
        _open_viewer([f"rerun+http://127.0.0.1:{CATALOG_PORT}"])
        print("Dans le visionneur : chaque jeu est un tableau d'épisodes ; triez par « nb_problemes », "
              "double-cliquez un épisode pour l'ouvrir.")
        input_fn("Entrée = arrêter le catalogue : ")
    return 0


def run_open(path: str | None = None) -> int:
    from robot_control.modes.test_model import TRIALS_DIR

    target = Path(path) if path else latest_file(TRIALS_DIR)
    if target is None or not target.is_file():
        print(f"Aucun fichier Rerun{' : ' + path if path else ' dans ' + str(TRIALS_DIR)}.")
        return 1
    print(f"Ouverture : {target}")
    _open_viewer([str(target)])
    return 0


def _open_viewer(arguments: list[str]) -> None:
    import subprocess
    import sys

    viewer = Path(sys.executable).parent / ("rerun.exe" if sys.platform == "win32" else "rerun")
    subprocess.Popen([str(viewer) if viewer.exists() else "rerun", *arguments])
