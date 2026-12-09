"""Constants of the automatic mode on the real cell: the v2 loop script, the default model, the fixed cells.

The runner and the camera source that lived here were never called by `so101`; the page drives `scripts/rollout_v2.py`.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
V2_SCRIPT = ROOT / "scripts" / "rollout_v2.py"
DEFAULT_MODEL = "Wall-E-Romo/smolvla_formes_v2_cible_reg_step2000"
from robot_control.auto.cells import CASES, SHAPE_CASES  # noqa: E402,F401  (kept here for the older imports)
