"""Remembers which camera index is which view (globale, gauche, droite)."""

from __future__ import annotations

import json
from pathlib import Path


def load_cameras(path: Path) -> dict[str, int]:
    if not path.exists():
        return {}
    return {name: int(index) for name, index in json.loads(path.read_text(encoding="utf-8")).items()}


def save_cameras(path: Path, cameras: dict[str, int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cameras, indent=2), encoding="utf-8")
