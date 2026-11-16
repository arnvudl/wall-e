"""Write a copy of a LeRobot v3 dataset with episodes cut short, some left out, and optionally the target posture added
to the state ([q_t ; q*], 6 -> 10 values). The source folder is only read.

The videos are not rewritten: an episode only points at a span of a shared mp4 file, so cutting it is a matter of
moving the end of its span. They are hard-linked into the copy (no extra disk space, nothing is ever written to them).
The joint values, the episode table and the statistics are rewritten; per-episode statistics of the videos are kept.
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import numpy as np

from robot_control.target.plan import STATE_NAMES, TARGET_NAMES

STATE = "observation.state"
META_COLUMNS = {"index", "episode_index", "frame_index", "timestamp", "task_index"}


def _link_or_copy(source: str, destination: str) -> None:
    try:
        os.link(source, destination)
    except OSError:
        shutil.copy2(source, destination)


def write_edited_copy(source: Path, destination: Path, plans: dict[int, tuple[int, np.ndarray | None]],
                      add_target: bool) -> Path:
    """`plans`: kept episode -> (frames kept from its start, target posture or None). Episodes are renumbered 0..n-1
    in their original order."""
    import pandas as pd
    from lerobot.datasets.compute_stats import aggregate_stats, compute_episode_stats
    from lerobot.datasets.io_utils import write_stats

    source, destination = Path(source), Path(destination)
    if destination.exists():
        raise FileExistsError(f"{destination} existe déjà.")
    if add_target and any(target is None for _, target in plans.values()):
        raise ValueError("Une posture cible manque pour un épisode gardé.")
    shutil.copytree(source / "meta", destination / "meta")
    shutil.copytree(source / "data", destination / "data")
    if (source / "videos").is_dir():
        shutil.copytree(source / "videos", destination / "videos", copy_function=_link_or_copy)

    info = json.loads((destination / "meta" / "info.json").read_text(encoding="utf-8"))
    fps = float(info["fps"])
    kept = sorted(plans)
    renumber = {old: new for new, old in enumerate(kept)}

    # Joint values: cut, renumbered, state augmented, global index made contiguous again.
    episode_frames: dict[int, pd.DataFrame] = {}
    next_index = 0
    for path in sorted((destination / "data").glob("chunk-*/file-*.parquet")):
        frame = pd.read_parquet(path)
        keep = frame["episode_index"].map(lambda e: e in plans) & (
            frame["frame_index"] < frame["episode_index"].map(lambda e: plans.get(e, (0, None))[0]))
        frame = frame[keep].copy()
        if add_target:
            targets = frame["episode_index"].map(lambda e: plans[e][1])
            frame[STATE] = [np.concatenate([np.asarray(s, np.float32), np.asarray(t, np.float32)])
                            for s, t in zip(frame[STATE], targets)]
        frame["episode_index"] = frame["episode_index"].map(renumber)
        frame["index"] = np.arange(next_index, next_index + len(frame))
        next_index += len(frame)
        if frame.empty:              # a file of left-out episodes only (a later session): LeRobot cannot read it empty
            path.unlink()            # (a file of the copy, the recording keeps its own)
            continue
        frame.to_parquet(path, index=False)
        for episode, rows in frame.groupby("episode_index"):
            episode_frames[int(episode)] = rows

    if add_target:
        info["features"][STATE]["shape"] = [len(STATE_NAMES) + len(TARGET_NAMES)]
        info["features"][STATE]["names"] = [*STATE_NAMES, *TARGET_NAMES]
    numeric = {k: v for k, v in info["features"].items() if v["dtype"] not in ("image", "video", "string")}

    # Episode table: lengths, spans in the data and in the videos, per-episode statistics.
    all_stats, start = [], 0
    for path in sorted((destination / "meta" / "episodes").glob("chunk-*/file-*.parquet")):
        table = pd.read_parquet(path)
        table = table[table["episode_index"].isin(kept)].copy()
        if table.empty:
            path.unlink()
            continue
        table["episode_index"] = table["episode_index"].map(renumber)
        updates: dict[str, dict] = {}
        for row in table.index:
            episode = int(table.at[row, "episode_index"])
            rows = episode_frames[episode]
            length = len(rows)
            table.at[row, "length"] = length
            table.at[row, "dataset_from_index"] = start
            table.at[row, "dataset_to_index"] = start + length
            start += length
            for column in [c for c in table.columns if c.startswith("videos/") and c.endswith("/to_timestamp")]:
                begin = table.at[row, column.replace("/to_timestamp", "/from_timestamp")]
                table.at[row, column] = float(begin) + length / fps
            data = {k: (np.stack(rows[k].to_numpy()) if hasattr(rows[k].iloc[0], "__len__") else rows[k].to_numpy())
                    for k in numeric if k in rows.columns}
            stats = compute_episode_stats(data, {k: numeric[k] for k in data})
            all_stats.append(stats)
            for feature, values in stats.items():
                for name, value in values.items():
                    column = f"stats/{feature}/{name}"
                    if column in table.columns:
                        kind = np.int64 if name == "count" else np.float64   # one dtype per column, as LeRobot writes them
                        updates.setdefault(column, {})[row] = np.atleast_1d(np.asarray(value)).astype(kind)
        for column, values in updates.items():   # whole columns: pandas would spread an array over several cells
            table[column] = [values.get(row, table.at[row, column]) for row in table.index]
        table.to_parquet(path, index=False)

    info["total_episodes"] = len(kept)
    info["total_frames"] = int(start)
    info["splits"] = {"train": f"0:{len(kept)}"}
    (destination / "meta" / "info.json").write_text(json.dumps(info, indent=4), encoding="utf-8")

    stats_path = destination / "meta" / "stats.json"
    previous = json.loads(stats_path.read_text(encoding="utf-8")) if stats_path.is_file() else {}
    merged = aggregate_stats(all_stats)
    for key, value in previous.items():   # the videos' statistics are kept
        if key not in merged:
            merged[key] = {k: np.asarray(v) for k, v in value.items()}
    write_stats(merged, destination)
    return destination


def recycle_folder(path: Path) -> None:
    """Send a folder to the Windows Recycle Bin (recoverable), never a permanent delete."""
    import subprocess

    command = ("Add-Type -AssemblyName Microsoft.VisualBasic; [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory("
               f"'{Path(path)}', 'OnlyErrorDialogs', 'SendToRecycleBin')")
    subprocess.run(["powershell", "-NoProfile", "-Command", command], check=True)


def remove_episodes(root: Path, episodes: list[int], work: Path | None = None, recycle=recycle_folder) -> int:
    """Take failed episodes out of a recording: a copy without them is written and loaded back, then the recording goes
    to the Recycle Bin and the copy takes its name. The other episodes are renumbered. Returns how many are kept."""
    import pandas as pd
    from lerobot.datasets import LeRobotDataset

    root = Path(root)
    work = Path(work) if work else root.with_name(f"_new_{root.name}")
    table = pd.concat([pd.read_parquet(f) for f in sorted((root / "meta" / "episodes").glob("chunk-*/file-*.parquet"))])
    lengths = dict(zip(table["episode_index"].astype(int), table["length"].astype(int)))
    unknown = sorted(set(episodes) - set(lengths))
    if unknown:
        raise KeyError(f"Épisodes absents de {root.name} : {unknown}")
    plans = {e: (n, None) for e, n in lengths.items() if e not in set(episodes)}
    write_edited_copy(root, work, plans, add_target=False)
    check = LeRobotDataset(f"helmo-ia/{root.name}", root=work)
    if check.meta.total_episodes != len(plans) or check.num_frames != sum(n for n, _ in plans.values()):
        raise RuntimeError(f"La copie {work} ne correspond pas : l'enregistrement n'a pas été touché.")
    del check
    recycle(root)
    Path(work).rename(root)
    return len(plans)
