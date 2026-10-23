"""Read and write the calibrated cameras of the twin (calibration/twin/cameras.json, small, versioned)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from robot_control.twin.camera import Camera


@dataclass
class TwinCameras:
    cameras: dict[str, Camera]
    layout: dict[int, tuple[float, float, float]]
    moved_poses: list[dict] = field(default_factory=list)
    extra: dict = field(default_factory=dict)

    def moved_camera(self, dataset: str, episode: int) -> Camera:
        """The PC camera is moved on purpose every few episodes: take the pose measured at the nearest sampled
        episode of the same dataset that is not after `episode` (the first one if there is none before)."""
        samples = sorted((p for p in self.moved_poses if p["dataset"] == dataset), key=lambda p: p["episode"])
        if not samples:
            raise KeyError(f"Aucune pose de la caméra du PC pour {dataset}.")
        chosen = samples[0]
        for sample in samples:
            if sample["episode"] <= episode:
                chosen = sample
        return Camera.from_dict(chosen["camera"])


def save_twin_cameras(path: Path, cameras: dict[str, Camera], layout: dict, moved_poses: list[dict] | None = None,
                      extra: dict | None = None) -> None:
    data = {
        **(extra or {}),
        "layout": {str(marker): list(values) for marker, values in layout.items()},
        "cameras": {name: camera.to_dict() for name, camera in cameras.items()},
        "moved_poses": moved_poses or [],
    }
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def load_twin_cameras(path: Path) -> TwinCameras:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return TwinCameras(
        cameras={name: Camera.from_dict(values) for name, values in data["cameras"].items()},
        layout={int(marker): tuple(values) for marker, values in data["layout"].items()},
        moved_poses=data.get("moved_poses", []),
        extra={k: v for k, v in data.items() if k not in ("layout", "cameras", "moved_poses")},
    )
