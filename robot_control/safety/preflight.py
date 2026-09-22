"""Tracks whether `check` has passed recently enough to allow other modes to run."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path


def record_check_passed(state_path: Path, now: datetime) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps({"passed_at": now.isoformat()}))


def is_check_still_valid(state_path: Path, now: datetime, max_age: timedelta) -> bool:
    if not state_path.exists():
        return False
    passed_at = datetime.fromisoformat(json.loads(state_path.read_text())["passed_at"])
    return now - passed_at <= max_age
