"""One episode of a LeRobot v3 dataset folder, read-only: joint values, orders, time stamps, task, and where its frames
are in the camera videos (several episodes share one mp4 file; each has its own time span in it)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from robot_control.modes.prepare import needs_camera_swap

DATASETS_ROOT = Path.home() / ".cache" / "huggingface" / "lerobot" / "helmo-ia"
IMAGE_PREFIX = "observation.images."


@dataclass(frozen=True)
class VideoSpan:
    path: Path
    start: float  # seconds into the file
    end: float


@dataclass
class EpisodeData:
    dataset: str
    episode: int
    fps: float
    task: str
    states: np.ndarray
    actions: np.ndarray
    timestamps: np.ndarray
    videos: dict[str, VideoSpan]


def dataset_root(name: str) -> Path:
    return DATASETS_ROOT / f"so101_{name.removeprefix('so101_')}"


def camera_name(name: str, swapped: bool) -> str:
    """Final name of a camera: the 19 October recordings carry "pc" and "paysage" the wrong way round."""
    if swapped and name in ("pc", "paysage"):
        return "paysage" if name == "pc" else "pc"
    return name


def _episodes_table(root: Path):
    import pandas as pd

    files = sorted((Path(root) / "meta" / "episodes").glob("chunk-*/file-*.parquet"))
    return pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)


def list_episodes(root: Path) -> list[int]:
    return sorted(int(e) for e in _episodes_table(root)["episode_index"])


def read_episode(root: Path, episode: int) -> EpisodeData:
    import pandas as pd

    root = Path(root)
    info = json.loads((root / "meta" / "info.json").read_text(encoding="utf-8"))
    table = _episodes_table(root)
    rows = table[table["episode_index"] == episode]
    if rows.empty:
        raise KeyError(f"Épisode {episode} absent de {root.name}.")
    entry = rows.iloc[0]
    data_file = root / info["data_path"].format(chunk_index=int(entry["data/chunk_index"]), file_index=int(entry["data/file_index"]))
    frames = pd.read_parquet(data_file, columns=["action", "observation.state", "timestamp", "episode_index"])
    frames = frames[frames["episode_index"] == episode]
    dataset = root.name.removeprefix("so101_")
    swapped = needs_camera_swap(dataset)
    videos = {}
    for key, feature in info["features"].items():
        if not key.startswith(IMAGE_PREFIX) or feature.get("dtype") != "video":
            continue
        column = f"videos/{key}"
        path = root / info["video_path"].format(video_key=key, chunk_index=int(entry[f"{column}/chunk_index"]),
                                                 file_index=int(entry[f"{column}/file_index"]))
        videos[camera_name(key.removeprefix(IMAGE_PREFIX), swapped)] = VideoSpan(
            path, float(entry[f"{column}/from_timestamp"]), float(entry[f"{column}/to_timestamp"]))
    tasks = list(entry["tasks"]) if "tasks" in entry and entry["tasks"] is not None else []
    return EpisodeData(
        dataset=dataset,
        episode=int(episode),
        fps=float(info["fps"]),
        task=str(tasks[0]) if tasks else "",
        states=np.stack([np.asarray(v, float) for v in frames["observation.state"]]),
        actions=np.stack([np.asarray(v, float) for v in frames["action"]]),
        timestamps=frames["timestamp"].to_numpy(float),
        videos=videos,
    )


def decode_frames(span: VideoSpan, every: int = 1):
    """(frame number in the episode, RGB image) for one frame out of `every`, read straight from the mp4 with PyAV."""
    import av

    with av.open(str(span.path)) as container:
        stream = container.streams.video[0]
        rate = float(stream.average_rate or stream.guessed_rate or 30)
        container.seek(max(0, int((span.start - 1.0) / stream.time_base)), stream=stream, backward=True)
        first, last = round(span.start * rate), round(span.end * rate)   # [first, last) in the whole file
        for frame in container.decode(stream):
            number = round(float(frame.pts * stream.time_base) * rate)
            if number < first:
                continue
            if number >= last:
                break
            local = number - first
            if local % every == 0:
                yield local, frame.to_ndarray(format="rgb24")
