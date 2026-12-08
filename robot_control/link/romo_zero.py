"""Measured pose (our frame) -> pose in Pierre's zero, just before FORME_PRESENTE (ADR-005, points 1, 2 and 5).

Our angle θ is the direction centre -> tip on the mat, 0° = +X, counter-clockwise seen from above. Pierre's zero puts
the triangle's tip toward +Y (our 90°), so the triangle is sent at θ - 90°. His centre is the middle of the triangle's
box (tip / middle of the base), 4.6 mm from our centroid toward the tip. Star, hexagon and circle: unchanged by
default (offsets in calibration/link/romo_frame.json, key "pierre", editable on the page's Romo tab). Pure arithmetic: a few microseconds per send.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

from robot_control.link.protocol import valid_pose

FRAME_FILE = Path(__file__).resolve().parents[2] / "calibration" / "link" / "romo_frame.json"
DEFAULTS = {
    "angle_offset_deg": {"TRIANGLE": -90, "ETOILE": 0, "HEXAGONE": 0, "ROND": 0},
    "triangle_centre_shift_mm": 4.6,     # h/6 for the 31/31/28 mm triangle (h = 27.66 mm)
    "angle_mode": "pose",                # "pose": pose of the piece ; "pince": rotation of the gripper (sign reversed)
}
MODES = ("pose", "pince")


def settings(path: Path = FRAME_FILE) -> tuple[dict, str | None]:
    """(settings, problem). A missing or broken file gives the ADR defaults and says why, never an exception."""
    try:
        stored = json.loads(Path(path).read_text(encoding="utf-8")).get("pierre", {})
        merged = {**DEFAULTS, **stored,
                  "angle_offset_deg": {**DEFAULTS["angle_offset_deg"], **stored.get("angle_offset_deg", {})}}
        if merged["angle_mode"] not in MODES:
            return dict(DEFAULTS), f"angle_mode inconnu ({merged['angle_mode']!r}) : valeurs ADR-005 utilisées"
        float(merged["triangle_centre_shift_mm"])
        for value in merged["angle_offset_deg"].values():
            int(value)
        return merged, None
    except Exception as error:  # noqa: BLE001 - a bad file must not block a send on exam day
        return dict(DEFAULTS), f"réglages du repère de Pierre illisibles ({error}) : valeurs ADR-005 utilisées"


def save(offsets: object, mode: object, path: Path = FRAME_FILE) -> str | None:
    """Store the page's offsets (whole degrees, -360..360, any sign) and mode. None when saved, else why not."""
    if not isinstance(offsets, dict) or set(offsets) != set(DEFAULTS["angle_offset_deg"]):
        return "Donnez un décalage pour chaque forme (TRIANGLE, ETOILE, HEXAGONE, ROND)."
    clean = {}
    for shape, value in offsets.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value != int(value) or not -360 <= value <= 360:
            return f"Décalage {shape} : un nombre entier de degrés entre -360 et 360."
        clean[shape] = int(value)
    if mode not in MODES:
        return "Angle envoyé : « pose » (pièce) ou « pince » (signe inversé)."
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        data.setdefault("pierre", {})
        data["pierre"]["angle_offset_deg"] = clean
        data["pierre"]["angle_mode"] = mode
        text = json.dumps(data, ensure_ascii=False, indent=2)
        if isinstance(data.get("origin_mat_mm"), list):          # keep the origin on one line, as written by hand
            text = re.sub(r'"origin_mat_mm": \[\s*([^\]]*?)\s*\]',
                          lambda m: '"origin_mat_mm": [' + re.sub(r",\s*", ", ", m.group(1)) + "]", text)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(text + "\n", encoding="utf-8")
        temporary.replace(path)
    except (OSError, ValueError) as error:
        return f"Réglages du repère de Pierre non enregistrés : {error}"
    return None


def wrap(angle: float) -> int:
    """Integer degrees in -180..179, as the protocol requires."""
    return (int(round(angle)) + 180) % 360 - 180


def to_pierre(shape: str, pose: tuple[int, int, int], config: dict | None = None) -> tuple[int, int, int]:
    """The pose Pierre must receive for a pose measured in our frame. Always a valid protocol pose."""
    config = DEFAULTS if config is None else config
    x, y, theta = pose
    if shape == "TRIANGLE":
        shift = float(config["triangle_centre_shift_mm"])
        x = min(100, max(0, round(x + shift * math.cos(math.radians(theta)))))
        y = min(100, max(0, round(y + shift * math.sin(math.radians(theta)))))
    angle = wrap(theta + int(config["angle_offset_deg"].get(shape, 0)))
    if config["angle_mode"] == "pince":
        angle = wrap(-angle)
    converted = (int(x), int(y), angle)
    assert valid_pose(converted), converted
    return converted
