"""The fingers fitted on the gripper: what the "piece held" rule must expect, per pair of fingers and per shape.

`robot_control_data/link/fingers.json` belongs to one PC (never in Git):

    {"active": "plats-L", "pairs": {"plats-L": {"closed_reading": 1.0, "held": {"ROND": [7, 11], "HEXAGONE": [9, 13]}}}}

`closed_reading`: what the closed gripper reads with nothing in it; `held`: the opening range (percent) read with the piece
between the jaws, by shape (the names Romo uses). A missing or invalid file is refused, and the rule of before applies:
a value is never invented.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from robot_control.link.protocol import SHAPES

PROJECT = Path(__file__).resolve().parents[2]
FINGERS_FILE = PROJECT / "robot_control_data" / "link" / "fingers.json"
MIN_ABOVE_EMPTY = 3.0          # a held range must start this far above the empty closed reading
MAX_PC_GAP = 3.0               # a file whose empty reading differs this much from now is another PC's (or another gripper's)
MARGIN = 1.5                   # proposed range = observed range widened by this much
SHAPE_NAME = {internal: romo for romo, internal in SHAPES.items()}


class FingersRefused(Exception):
    pass


@dataclass(frozen=True)
class Fingers:
    closed_reading: float
    held: dict[str, tuple[float, float]]
    name: str

    @classmethod
    def default(cls) -> Fingers:
        return cls(0.5, {}, "aucune plage mesurée")


def _number(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise FingersRefused(f"nombre attendu, reçu {value!r}")
    return float(value)


def load_fingers(path: Path = FINGERS_FILE, closed_reading_now: float | None = None) -> Fingers:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        pair = data["pairs"][data["active"]]
        closed = _number(pair["closed_reading"])
        held: dict[str, tuple[float, float]] = {}
        for shape, bounds in pair["held"].items():
            low, high = _number(bounds[0]), _number(bounds[1])
            if shape not in SHAPES or len(bounds) != 2 or not 0 <= low < high <= 100:
                raise FingersRefused(f"plage invalide pour {shape}")
            if low < closed + MIN_ABOVE_EMPTY:
                raise FingersRefused(f"{shape} : le minimum {low:g} est trop près de la pince fermée à vide ({closed:g})")
            held[shape] = (low, high)
        if not held:
            raise FingersRefused("aucune plage")
        name = str(data["active"])
    except FingersRefused:
        raise
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError) as error:
        raise FingersRefused(f"fichier des doigts absent ou illisible ({error})") from error
    if closed_reading_now is not None and abs(closed_reading_now - closed) > MAX_PC_GAP:
        raise FingersRefused(f"pince fermée à vide lue {closed_reading_now:.1f} % ici, {closed:g} % dans le fichier : "
                             "fichier d'un autre PC ou d'une autre pince")
    return Fingers(closed, held, name)


def suggest(events: list[dict[str, Any]], closed_reading: float) -> dict[tuple[str, str], dict[str, Any]]:
    """From the try journal: per (fingers, shape), the openings read at "held" in confirmed grasps, and a proposed range.
    A grasp the camera showed to be false (piece still there) or a miss is left out. Nothing is written."""
    seen: dict[tuple[str, str], list[float]] = {}
    for event in events:
        shape = SHAPE_NAME.get(str(event.get("shape")))
        opening, fingers = event.get("held_opening"), event.get("fingers")
        if (shape is None or not fingers or event.get("outcome") != "prise" or isinstance(opening, bool)
                or not isinstance(opening, (int, float)) or not math.isfinite(opening)
                or "restée" in str(event.get("camera") or "")):
            continue
        seen.setdefault((str(fingers), shape), []).append(float(opening))
    result = {}
    for key, values in seen.items():
        proposal = (min(values) - MARGIN, max(values) + MARGIN)
        result[key] = {"n": len(values), "min": min(values), "max": max(values), "proposal": proposal,
                       "refused": proposal[0] < closed_reading + MIN_ABOVE_EMPTY}
    return result
