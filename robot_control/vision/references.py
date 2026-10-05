"""Reference images of each camera view, versioned in the repo (calibration/cameras/)
so that every PC compares its cameras with the same pictures.

They come from the first frame of a recorded episode (the scene the model was
trained on), or from the live cameras when the cell is rebuilt on purpose.
"""

from __future__ import annotations

import glob
import json
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

INFO_FILE = "references.json"


def save_references(folder: Path, images: dict[str, np.ndarray], source: str) -> None:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for view, image in images.items():
        cv2.imwrite(str(folder / f"{view}.jpg"), image, [cv2.IMWRITE_JPEG_QUALITY, 95])
    info = {"source": source, "date": datetime.now().strftime("%Y-%m-%d %H:%M"), "views": sorted(images)}
    (folder / INFO_FILE).write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")


def load_references(folder: Path) -> dict[str, np.ndarray]:
    folder = Path(folder)
    images = {}
    for path in sorted(folder.glob("*.jpg")):
        image = cv2.imread(str(path))
        if image is not None:
            images[path.stem] = image
    return images


def references_source(folder: Path) -> str:
    path = Path(folder) / INFO_FILE
    if not path.exists():
        return "inconnue"
    info = json.loads(path.read_text(encoding="utf-8"))
    return f"{info.get('source', 'inconnue')} ({info.get('date', '?')})"


def _frame_at(video_path: Path, timestamp: float) -> np.ndarray:
    import av

    with av.open(str(video_path)) as container:
        stream = container.streams.video[0]
        container.seek(int(max(0.0, timestamp - 0.5) / stream.time_base), stream=stream, backward=True)
        chosen = None
        for frame in container.decode(stream):
            chosen = frame
            if float(frame.pts * stream.time_base) >= timestamp - 1e-3:
                break
    if chosen is None:
        raise ValueError(f"Aucune image lisible dans {video_path}")
    return chosen.to_ndarray(format="bgr24")


def extract_dataset_references(dataset_root: Path, episode: int = 0) -> dict[str, np.ndarray]:
    """First frame of `episode` for every camera of a local LeRobot dataset."""
    import pandas as pd

    root = Path(dataset_root)
    info = json.loads((root / "meta" / "info.json").read_text(encoding="utf-8"))
    episodes = pd.concat(pd.read_parquet(f) for f in glob.glob(str(root / "meta" / "episodes" / "*" / "*.parquet")))
    row = episodes[episodes["episode_index"] == episode].iloc[0]

    images = {}
    for key, feature in info["features"].items():
        if feature.get("dtype") != "video":
            continue
        chunk = int(row[f"videos/{key}/chunk_index"])
        file = int(row[f"videos/{key}/file_index"])
        start = float(row[f"videos/{key}/from_timestamp"])
        video = root / "videos" / key / f"chunk-{chunk:03d}" / f"file-{file:03d}.mp4"
        images[key.removeprefix("observation.images.")] = _frame_at(video, start)
    return images
