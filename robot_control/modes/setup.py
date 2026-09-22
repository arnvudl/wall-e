"""The `setup` mode: one guided flow — detect ports, calibrate both arms,
then you're ready for `manual`. Ties together `ports` + `calibrate` so a
fresh machine doesn't need several separate manual steps.

Interactive — not exercised against real hardware yet.
"""

from __future__ import annotations

from robot_control import config
from robot_control.hardware.port_registry import resolve_port_for_id
from robot_control.modes.calibrate import run_calibrate, run_calibrate_leader
from robot_control.modes.ports import run_ports
from robot_control.safety.confirm import confirm_workspace_clear


def run_setup(follower_id: str, leader_id: str) -> None:
    print("=== Configuration guidée : ports puis calibration des deux bras ===\n")
    run_ports(follower_id=follower_id, leader_id=leader_id)

    follower_port = resolve_port_for_id(config.PORT_REGISTRY_PATH, follower_id)
    leader_port = resolve_port_for_id(config.PORT_REGISTRY_PATH, leader_id)
    if not follower_port or not leader_port:
        print("Échec : port introuvable pour au moins un des deux bras. Relancez 'so101 ports'.")
        return

    if not confirm_workspace_clear():
        print("Configuration annulée.")
        return

    print("\n--- Calibration du follower ---")
    run_calibrate(follower_port, follower_id)

    print("\n--- Calibration du leader ---")
    run_calibrate_leader(leader_port, leader_id)

    print(
        "\nConfiguration terminée. Lancez maintenant :\n"
        f"  so101 check --id {follower_id}\n"
        f"  so101 manual --follower-id {follower_id} --leader-id {leader_id}"
    )
