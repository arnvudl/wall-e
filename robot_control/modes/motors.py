"""The `motors` mode: inspect the servo chain motor by motor, and (with
--setup) assign each motor's ID one at a time.

Interactive and talks to real motors — not exercised against real hardware
yet. The diagnosis logic itself lives in hardware/chain.py and is unit-tested.
"""

from __future__ import annotations

from robot_control.hardware.chain import diagnose_chain
from robot_control.hardware.session import build_arm, expected_motors, ping_all


def _open(bus) -> None:
    if not bus.is_connected:
        bus.connect(handshake=False)


def _close(bus) -> None:
    try:
        bus.port_handler.closePort()
    except Exception:
        pass


def scan_chain(bus) -> bool:
    """Ping every motor, print a per-motor table and advice. Returns True if the chain is OK."""
    _open(bus)
    diagnosis = diagnose_chain(expected_motors(bus), ping_all(bus))

    print(f"\n{'Moteur':<16}{'ID':<5}Statut")
    for status in diagnosis.statuses:
        if not status.found:
            label = "ABSENT (ne répond pas)"
        elif not status.model_ok:
            label = f"MODÈLE INATTENDU ({status.found_model})"
        else:
            label = "OK"
        print(f"{status.name:<16}{status.id:<5}{label}")

    print()
    for line in diagnosis.advice:
        print(line)
    return diagnosis.ok


def _setup_one(bus, name: str, position: str) -> bool:
    """Assign the target ID to one motor. Returns False if the operator gave up."""
    motor = bus.motors[name]
    while True:
        input(
            f"\n[{position}] Branchez UNIQUEMENT le moteur '{name}' (futur ID {motor.id}) sur la carte, "
            "débranchez tous les autres moteurs, puis appuyez sur Entrée..."
        )
        try:
            bus.setup_motor(name)
            model = bus.ping(motor.id)
            if model is not None:
                print(f"OK : le moteur '{name}' répond maintenant avec l'ID {motor.id}.")
                return True
            print(f"Le moteur '{name}' ne répond pas à l'ID {motor.id} après la configuration.")
        except (RuntimeError, ConnectionError) as error:
            first_line = str(error).strip().splitlines()[0] if str(error).strip() else type(error).__name__
            print(f"Échec : {first_line}")
            print("Vérifiez : alimentation branchée, câble bien enfoncé, et UN SEUL moteur branché sur la carte.")

        choice = input("[r] réessayer, [s] sauter ce moteur, [q] quitter ? ").strip().lower()
        if choice == "s":
            return True
        if choice == "q":
            return False


def run_motors(port: str, arm_id: str, leader: bool = False, setup: bool = False, only_motor: str | None = None) -> bool:
    arm = build_arm(port, arm_id, leader=leader)
    bus = arm.bus
    try:
        if setup:
            names = list(reversed(list(bus.motors)))
            if only_motor is not None:
                if only_motor not in bus.motors:
                    print(f"Moteur inconnu '{only_motor}'. Choix : {', '.join(bus.motors)}")
                    return False
                names = [only_motor]

            _open(bus)
            print("Configuration des IDs, un moteur à la fois (même ordre que lerobot-setup-motors).")
            for index, name in enumerate(names, start=1):
                if not _setup_one(bus, name, f"{index}/{len(names)}"):
                    print("Configuration interrompue.")
                    return False
            input("\nRebranchez TOUS les moteurs en chaîne, dans l'ordre, puis appuyez sur Entrée pour vérifier...")

        return scan_chain(bus)
    finally:
        _close(bus)
