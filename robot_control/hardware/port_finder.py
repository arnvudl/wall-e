"""Built-in replacement for `lerobot-find-port`: identify which serial port
belongs to which arm by noticing which one disappears when it's unplugged.

`serial.tools.list_ports` is imported lazily so importing this module (and
running the pure `find_disconnected_port` logic) never requires pyserial.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PortInfo:
    device: str
    hwid: str
    description: str


def list_ports() -> list[PortInfo]:
    import serial.tools.list_ports

    return [
        PortInfo(device=port.device, hwid=port.hwid, description=port.description)
        for port in serial.tools.list_ports.comports()
    ]


def find_disconnected_port(before: list[str], after: list[str]) -> str | None:
    """Return the single device present in `before` but not `after`, or None
    if zero or more than one device disappeared (ambiguous — ask the
    operator to retry with only one cable moved at a time)."""
    missing = set(before) - set(after)
    if len(missing) != 1:
        return None
    return next(iter(missing))
