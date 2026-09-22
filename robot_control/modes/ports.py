"""The `ports` mode: built-in replacement for `lerobot-find-port`.

Guides the operator through unplugging each arm in turn to identify its
port, then remembers it (by USB hardware id) for future runs. Interactive —
not exercised against real hardware yet.
"""

from __future__ import annotations

from robot_control import config
from robot_control.hardware.port_finder import find_disconnected_port, list_ports
from robot_control.hardware.port_registry import save_known_port


def _detect_one(label: str) -> tuple[str, str] | None:
    before = list_ports()
    input(f"Débranchez le câble USB du bras {label}, puis appuyez sur Entrée...")
    after = list_ports()

    disconnected = find_disconnected_port([p.device for p in before], [p.device for p in after])
    if disconnected is None:
        print(
            "Impossible d'identifier un port unique qui a disparu. "
            "Réessayez en débranchant un seul câble à la fois."
        )
        return None

    hwid = next(p.hwid for p in before if p.device == disconnected)
    print(f"Port du bras {label} : {disconnected}")
    input("Rebranchez-le, puis appuyez sur Entrée pour continuer...")
    return disconnected, hwid


def run_ports(follower_id: str, leader_id: str | None = None) -> None:
    print("Détection des ports (remplace lerobot-find-port).\n")

    follower = _detect_one("FOLLOWER")
    if follower is not None:
        _, hwid = follower
        save_known_port(config.PORT_REGISTRY_PATH, id=follower_id, hwid=hwid)
        print(f"Port du follower ('{follower_id}') mémorisé.\n")

    if leader_id:
        leader = _detect_one("LEADER")
        if leader is not None:
            _, hwid = leader
            save_known_port(config.PORT_REGISTRY_PATH, id=leader_id, hwid=hwid)
            print(f"Port du leader ('{leader_id}') mémorisé.\n")
