"""Remembers which USB hardware id (stable across reboots and COM-letter
reshuffles) belongs to which arm id, so `--port` doesn't need to be looked
up by hand every session."""

from __future__ import annotations

import json
from pathlib import Path

from robot_control.hardware.port_finder import PortInfo, list_ports


def load_known_ports(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    return json.loads(path.read_text())


def save_known_port(path: Path, id: str, hwid: str) -> None:
    known = load_known_ports(path)
    known[id] = hwid
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(known, indent=2))


def _without_usb_socket(hwid: str) -> str:
    """Drop the LOCATION=... part: it changes with the USB socket used, while
    VID:PID + SER identify the adapter itself."""
    return " ".join(part for part in hwid.split() if not part.startswith("LOCATION="))


def resolve_port(hwid: str, available_ports: list[PortInfo]) -> str | None:
    wanted = _without_usb_socket(hwid)
    for port in available_ports:
        if _without_usb_socket(port.hwid) == wanted:
            return port.device
    return None


def resolve_port_for_id(path: Path, id: str) -> str | None:
    """Look up `id`'s remembered hwid and find which port it's on right now
    (queries currently connected devices — not covered by unit tests, unlike
    `resolve_port` above)."""
    hwid = load_known_ports(path).get(id)
    if hwid is None:
        return None
    return resolve_port(hwid, list_ports())
