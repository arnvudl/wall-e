"""The v2 recording plan: which datasets to record, how many episodes each, and how far we are.

Counts come from the local datasets (`<home>/helmo-ia/so101_<name>/meta/info.json`), so the menu shows
the real progress on this PC. The instruction of each dataset is derived from its name
(`prepare.suggest_instruction`), exactly as for any other recording.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from robot_control.modes.record import DATASET_ORG


@dataclass(frozen=True)
class PlanStep:
    name: str
    label: str
    target: int


_SHAPES = [("HEX", "Hexagone"), ("STAR", "Étoile"), ("TRIANGLE", "Triangle"), ("CERCLE", "Cercle")]

PLAN_V2 = (
    [PlanStep(f"{key}_V2", f"{label}, pièce seule", 60) for key, label in _SHAPES]
    + [PlanStep("POUBELLE_V2", "Toute pièce non conforme, vers la poubelle", 40)]
    # Only the stacked case is recorded: pieces side by side are pasted into the recorded pictures afterwards.
    + [PlanStep(f"MULTI_{key}_V2", f"{label} SUR une autre pièce", 5) for key, label in _SHAPES]
)


def plan_total(plan: list[PlanStep] = PLAN_V2) -> int:
    return sum(step.target for step in plan)


def count_episodes(name: str, home: Path) -> int:
    info = Path(home) / DATASET_ORG / f"so101_{name}" / "meta" / "info.json"
    if not info.exists():
        return 0
    return int(json.loads(info.read_text(encoding="utf-8")).get("total_episodes", 0))


def format_plan(counts: dict[str, int], plan: list[PlanStep] = PLAN_V2) -> str:
    lines = []
    for index, step in enumerate(plan, start=1):
        done = counts.get(step.name, 0)
        mark = "ok" if done >= step.target else "  "
        lines.append(f"  {index:>2}. {step.label:<48} {step.name:<20} {done:>3}/{step.target:<3} {mark}")
    recorded = sum(min(counts.get(step.name, 0), step.target) for step in plan)
    lines.append(f"  Total : {recorded}/{plan_total(plan)} épisodes")
    return "\n".join(lines)
