"""The `debug` / `keyboard` mode: jog one joint at a time from the keyboard,
with a live table of every joint's position, and no leader arm required.

Commands (typed + Enter, to stay portable across terminals — see the note
in docs/archive/v1.md about single-keypress capture):
  <motor_number> +   move that joint forward by one step
  <motor_number> -   move that joint backward by one step
  list               reprint the joint table
  help               reprint the usage banner with worked examples
  quit               disconnect and exit

Not exercised against real hardware yet — see docs/archive/v1.md.
"""

from __future__ import annotations

from robot_control.config import SO101_MOTOR_NAMES
from robot_control.hardware.session import connect_follower, safe_disconnect

DEFAULT_STEP = 20


def _print_positions(positions: dict[str, int]) -> None:
    for index, motor in enumerate(SO101_MOTOR_NAMES, start=1):
        print(f"  {index}. {motor:<15} {positions.get(motor, '?')}")


def _print_help(step: int) -> None:
    print(
        "\n=== Mode debug clavier ===\n"
        "Chaque articulation est numérotée 1 à 6 (liste ci-dessous). Pour la bouger,\n"
        "tapez son numéro, un espace, puis '+' ou '-', et appuyez sur Entrée.\n\n"
        "Exemples concrets :\n"
        f"  1 +      -> avance l'articulation 1 (shoulder_pan) de {step} ticks\n"
        f"  1 +      -> retapez la même commande pour continuer dans le même sens\n"
        f"  3 -      -> recule l'articulation 3 (elbow_flex) de {step} ticks\n"
        "  list     -> réaffiche le tableau des positions actuelles\n"
        "  help     -> réaffiche ce message\n"
        "  quit     -> déconnecte et quitte\n\n"
        "ATTENTION : les articulations sont couplées. Pour descendre le bras (shoulder_lift), dépliez\n"
        "d'abord le coude (elbow_flex) : sinon le bras se bloque sur lui-même ou sur la table.\n\n"
        "Les commandes s'entrent au clavier suivies d'Entrée (pas de frappe immédiate),\n"
        "pour rester fiable quel que soit le terminal utilisé.\n"
    )


def run_debug_keyboard(port: str, robot_id: str, step: int = DEFAULT_STEP) -> None:
    robot = connect_follower(port, robot_id, calibrate=False)
    try:
        _print_help(step)
        positions = robot.bus.sync_read("Present_Position", normalize=False)
        _print_positions(positions)

        while True:
            command = input("> ").strip().lower()
            if command == "quit":
                break
            if command == "help":
                _print_help(step)
                continue
            if command == "list":
                positions = robot.bus.sync_read("Present_Position", normalize=False)
                _print_positions(positions)
                continue

            parts = command.split()
            if len(parts) != 2 or parts[1] not in ("+", "-") or not parts[0].isdigit():
                print("Commande inconnue. Exemples : '1 +', '3 -', 'list', 'help', 'quit'.")
                continue

            index = int(parts[0])
            if not (1 <= index <= len(SO101_MOTOR_NAMES)):
                print(f"Numéro invalide (1-{len(SO101_MOTOR_NAMES)}).")
                continue

            motor = SO101_MOTOR_NAMES[index - 1]
            delta = step if parts[1] == "+" else -step
            target = positions.get(motor, 0) + delta
            robot.bus.write("Goal_Position", motor, target, normalize=False)
            positions = robot.bus.sync_read("Present_Position", normalize=False)
            _print_positions(positions)
    finally:
        safe_disconnect(robot)
