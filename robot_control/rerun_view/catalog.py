"""All the episodes of all the datasets in one Rerun catalog, to find the bad ones before training.

Each episode gets a light Rerun file (gripper tip paths, curves, events; no arm meshes; pictures only if asked) carrying its quality report
as properties (quality.py). A local catalog server (`rerun.server.Server`, on this PC only, nothing is sent anywhere)
registers them; its table of episodes is then queried like a database, and the Rerun viewer connected to it lists all
episodes and opens any of them.

The files are rebuilt only when the dataset changed since (recording in progress).
"""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

from robot_control.rerun_view.episode import dataset_root, list_episodes, read_episode
from robot_control.rerun_view.quality import episode_report, flags
from robot_control.rerun_view.recording import OUTPUT_DIR, recording_id, save_episode

CATALOG_DIR = OUTPUT_DIR / "catalogue"
REPORT_FILE = OUTPUT_DIR / "qualite.csv"
COLUMNS = ["jeu", "episode", "duree_s", "images_perdues", "saut_max_deg", "attente_debut_s", "prise", "prise_s", "depot_s", "problemes"]


def episode_file(dataset: str, episode: int, folder: Path = CATALOG_DIR) -> Path:
    return Path(folder) / dataset / f"{recording_id(dataset, episode)}.rrd"


def is_up_to_date(path: Path, dataset_folder: Path) -> bool:
    """The file exists and is newer than the dataset's last write (its metadata changes with every saved episode)."""
    info = Path(dataset_folder) / "meta" / "info.json"
    return Path(path).is_file() and info.is_file() and Path(path).stat().st_mtime > info.stat().st_mtime


def dataset_reports(dataset: str) -> list[dict]:
    """Quality of every episode of a dataset, from the joint values only (a few seconds for 60 episodes)."""
    root = dataset_root(dataset)
    episodes = [read_episode(root, e) for e in list_episodes(root)]
    reports = [episode_report(e.states, e.actions, e.timestamps, e.fps) for e in episodes]
    typical = float(np.median([r["duree_s"] for r in reports])) if reports else 0.0
    rows = []
    for episode, report in zip(episodes, reports):
        rows.append({"jeu": dataset, "episode": episode.episode, **report, "problemes": flags(report, typical), "_typical": typical})
    return rows


def build_files(dataset: str, pictures_every: int = 0, folder: Path = CATALOG_DIR, force: bool = False,
                progress=print) -> list[Path]:
    """One Rerun file per episode of the dataset (missing or outdated ones only)."""
    root = dataset_root(dataset)
    paths = []
    episodes = list_episodes(root)
    typical = None
    for number, episode in enumerate(episodes, start=1):
        path = episode_file(dataset, episode, folder)
        paths.append(path)
        if not force and is_up_to_date(path, root):
            continue
        data = read_episode(root, episode)
        if typical is None:
            typical = float(np.median([r["duree_s"] for r in dataset_reports(dataset)]))
        save_episode(data, path, every=max(1, pictures_every), pictures=pictures_every > 0, typical_duration=typical,
                     light=pictures_every == 0)
        progress(f"  {dataset} : épisode {episode} ({number}/{len(episodes)})")
    return paths


def write_report(rows: list[dict], path: Path = REPORT_FILE) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as handle:  # BOM: Excel opens the accents right
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, delimiter=";", extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({**row, "problemes": ", ".join(row["problemes"])})
    return path


def format_report(rows: list[dict]) -> str:
    """The table printed after the check: per dataset a count, then the episodes that look wrong."""
    lines = []
    for dataset in dict.fromkeys(r["jeu"] for r in rows):
        mine = [r for r in rows if r["jeu"] == dataset]
        bad = [r for r in mine if r["problemes"]]
        lines.append(f"{dataset} : {len(mine)} épisodes, durée médiane {mine[0]['_typical']:.1f} s, {len(bad)} à revoir")
        for row in bad:
            lines.append(f"    épisode {row['episode']:3d} ({row['duree_s']:.1f} s) : {', '.join(row['problemes'])}")
    return "\n".join(lines)


def start_server(datasets: list[str], folder: Path = CATALOG_DIR, port: int = 9876):
    """The local catalog server over the episode files of these datasets (one Rerun dataset per LeRobot dataset)."""
    import rerun as rr

    entries = {name: Path(folder) / name for name in datasets if (Path(folder) / name).is_dir()}
    return rr.server.Server(host="127.0.0.1", port=port, datasets=entries)


def flagged_from_catalog(server, datasets: list[str]):
    """Ask the catalog (not our own numbers): the episodes whose recorded properties show a problem, as a table."""
    import pandas as pd

    client = server.client()
    tables = []
    for name in datasets:
        if name not in client.dataset_names():
            continue
        table = client.get_dataset(name).segment_table().to_pandas()
        table.insert(0, "jeu", name)
        tables.append(table)
    if not tables:
        return pd.DataFrame()
    table = pd.concat(tables, ignore_index=True)
    columns = {"jeu": "jeu", "property:episode:episode": "episode", "property:qualite:duree_s": "duree_s",
               "property:qualite:problemes": "problemes", "property:qualite:nb_problemes": "nb"}
    table = table[[c for c in columns if c in table.columns]].rename(columns=columns)
    for column in table.columns:   # a property holds a list of values; ours hold one each
        table[column] = table[column].map(lambda v: v[0] if hasattr(v, "__len__") and not isinstance(v, str) and len(v) == 1 else v)
    return table[table["nb"] > 0].sort_values(["jeu", "episode"]) if "nb" in table.columns else table
