"""What the loading screen shows: which start-up steps are done. Pure, read-only, from the state the arm process writes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping


@dataclass(frozen=True)
class StepStatus:
    key: str
    label: str
    done: bool


@dataclass(frozen=True)
class StatusSnapshot:
    phase: str                      # 'loading' until every step is done, then 'ready'
    steps: tuple[StepStatus, ...]
    ready: bool

    def as_json(self) -> dict[str, Any]:
        return {'phase': self.phase, 'ready': self.ready, 'steps': [{'key': s.key, 'label': s.label, 'done': s.done} for s in self.steps]}


def snapshot(state: Mapping[str, Any] | None) -> StatusSnapshot:
    """`state` is the content of state.json (or None when the arm process has not written it yet)."""
    state = state or {}
    steps = (
        StepStatus('server', 'Serveur', True),
        StepStatus('cell', 'Cellule', bool(state) and 'status' in state),
        StepStatus('cameras', 'Caméras', bool(state.get('updated'))),    # 0.0 until the arm process has published something
        StepStatus('model', 'Modèle', bool(state.get('live_controls') and state.get('runtime'))),
    )
    ready = all(step.done for step in steps)
    return StatusSnapshot('ready' if ready else 'loading', steps, ready)
