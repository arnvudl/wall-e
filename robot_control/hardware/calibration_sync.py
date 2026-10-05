"""Copies the arms' calibration files shipped in the repo (calibration/) into
LeRobot's calibration folder on this PC.

The recorded datasets store joint angles computed with these exact files: an
arm recalibrated on another PC maps the same physical pose to slightly
different angles, and a trained model would then aim off. So a new PC reuses
the files instead of recalibrating.
"""

from __future__ import annotations

import shutil
from pathlib import Path


def install_calibrations(repo_dir: Path, cache_dir: Path, force: bool = False) -> list[tuple[str, str]]:
    results = []
    for source in sorted(Path(repo_dir).rglob("*.json")):
        rel = source.relative_to(repo_dir)
        target = Path(cache_dir) / rel
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            status = "installé"
        elif target.read_bytes() == source.read_bytes():
            status = "identique"
        elif force:
            shutil.copyfile(target, target.with_suffix(".json.bak"))
            shutil.copyfile(source, target)
            status = "remplacé"
        else:
            status = "différent, conservé"
        results.append((rel.as_posix(), status))
    return results
