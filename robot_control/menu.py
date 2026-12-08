"""Interactive menu: `so101` with no arguments. Four entries follow a lab session: launch the cell, calibrate the cameras,
annotate the green star, more. Recording, training and data tools are not in the menu (they still exist as `so101 …`
subcommands; see docs/guides/outils.md). The menu prints no command line: it only starts the right steps.
"""

from __future__ import annotations

import os
import sys
from typing import Callable

DEFAULT_FOLLOWER_ID = "mon_bras_follower"
DEFAULT_LEADER_ID = "mon_bras_leader"
ARMS = ["--follower-id", DEFAULT_FOLLOWER_ID, "--leader-id", DEFAULT_LEADER_ID]

# Colours only on a real terminal (and not when NO_COLOR is set): tests and pipes see plain text.
_COLOUR = sys.stdout.isatty() and "NO_COLOR" not in os.environ
if _COLOUR and os.name == "nt":
    os.system("")                                       # turns on ANSI colours in the Windows console
CODES = {"title": "1;33", "number": "1;33", "dim": "90", "ok": "32", "bad": "1;31", "step": "36"}


def paint(kind: str, text: str) -> str:
    return f"\033[{CODES[kind]}m{text}\033[0m" if _COLOUR else text


HELP_TEXT = """
Tapez le numéro puis Entrée. Entrée vide ou q : retour.

1 Lancer la cellule     Teste le bras (moteurs, puis petit mouvement seul), recale les caméras, photo de la cellule vide,
                        puis démarre le mode automatique et sa page.
2 Calibrer les caméras  Vérifier les 3 vues du modèle et la DJI de mesure activée, puis photographier la cellule vide.
3 Annoter               Photos guidées de l'étoile verte, scènes à plusieurs pièces, annotation.
4 Plus                  Téléopération, installer ce PC, réglages avancés, tester le bras (moteurs et pince).

Enregistrer, entraîner et envoyer des données se font par les commandes `so101 rec`, `so101 push`… (docs/guides/outils.md).
"""


def _ask(input_fn: Callable[[str], str], title: str, options: list[str]) -> str:
    print(f"\n{paint('title', title)}")
    for index, label in enumerate(options, start=1):
        print(f"  {paint('number', f'{index}.')} {label}")
    print(f"  {paint('dim', 'q. Retour')}")
    return input_fn("> ").strip().lower()


def _run(run_command: Callable[[list[str]], int], argv: list[str]) -> int:
    print()
    try:
        code = run_command(argv)
    except SystemExit as error:
        code = error.code
    except KeyboardInterrupt:
        print(paint("bad", "\nInterrompu."))
        return 1
    if code:
        print(paint("bad", f"\nErreur (code {code})."))
    return code or 0


def _pick(input_fn, run_command, title: str, entries: list[tuple[str, list[str]]]) -> None:
    choice = _ask(input_fn, title, [label for label, _ in entries])
    if choice.isdigit() and 1 <= int(choice) <= len(entries):
        _run(run_command, entries[int(choice) - 1][1])


PREPARE_STEPS = [
    ("Caméras : 3 vues du modèle + DJI de mesure si activée", ["cameras", "--align"]),
]
# Motor and gripper tests: menu Plus → 4 (asks before moving), and again at every start (Arnaud, 08/12) without a question.
ARM_TEST_STEPS = [
    ("Moteurs du bras", ["motors", "--id", DEFAULT_FOLLOWER_ID]),
    ("Garde-fou du bras (petit mouvement de chaque articulation et de la pince)", ["check", "--id", DEFAULT_FOLLOWER_ID]),
]
LAUNCH_ARM_STEPS = [
    ("Moteurs du bras", ["motors", "--id", DEFAULT_FOLLOWER_ID]),
    ("Garde-fou du bras : il bouge seul (petit mouvement de chaque articulation et de la pince), gardez la zone libre",
     ["check", "--id", DEFAULT_FOLLOWER_ID, "--yes"]),
]


def _steps(run_command, steps, again: str) -> bool:
    for label, argv in steps:
        print(paint("step", f"\n{label}…"))
        if _run(run_command, argv):
            print(paint("bad", f"\nArrêté : corrigez ce point puis relancez {again}."))
            return False
    return True


def _launch(input_fn, run_command) -> None:
    """Test the arm (motors, then a small movement on its own), align the cameras, photograph the empty cell, then start
    the automatic mode. The leader arm is never needed here.
    The empty-cell photo is the background of the detection and of the lighting correction: a fresh one at every start keeps both right."""
    if not _steps(run_command, LAUNCH_ARM_STEPS + PREPARE_STEPS, "1"):
        return
    print(paint("step", "\nPhoto de la cellule vide…"))
    answer = input_fn("Photo de la cellule vide au démarrage : Entrée = oui, s = garder l'ancienne : ").strip().lower()
    if answer != "s":
        if _run(run_command, ["vide"]):
            print(paint("bad", "\nArrêté : la photo de la cellule vide a échoué. Corrigez ce point puis relancez 1."))
            return
    print(paint("ok", "\nPrêt. Démarrage de la cellule. Posez les pièces quand la page est ouverte."))
    _run(run_command, ["auto", *ARMS])             # stars are handled like the other pieces


def _cameras_menu(input_fn, run_command) -> None:
    _pick(input_fn, run_command, "Calibrer les caméras", [
        ("Recaler sur la référence (en direct)", ["cameras", "--align"]),
        ("Photo de la cellule vide (tapis sans pièce, bras au repos)", ["vide"]),
        ("Voir les 3 caméras en direct", ["photo"]),
        ("Reconnaître quelle caméra est quelle vue", ["cameras", "--auto"]),
    ])


def _annotate_menu(input_fn, run_command) -> None:
    _pick(input_fn, run_command, "Annoter (ESPACE = photo, n = passer la case, s = passer la série)", [
        ("Étoile verte : 9 cases", ["photo", "--guide", "etoile"]),
        ("Plusieurs pièces en même temps", ["photo", "--scene"]),
        ("Annoter les scènes (rectangles)", ["annotate"]),
    ])


def _advanced_menu(input_fn, run_command) -> None:
    _pick(input_fn, run_command, "Réglages avancés", [
        ("Détecter et mémoriser les ports (débrancher un bras à la fois)", ["ports", *ARMS]),
        ("Moteurs du bras : les 6 répondent ?", ["motors", "--id", DEFAULT_FOLLOWER_ID]),
        ("Moteurs du leader", ["motors", "--id", DEFAULT_LEADER_ID, "--leader"]),
        ("Garde-fou du bras (petit mouvement de chaque articulation)", ["check", "--id", DEFAULT_FOLLOWER_ID]),
        ("Configurer les IDs des moteurs du bras", ["motors", "--id", DEFAULT_FOLLOWER_ID, "--setup"]),
        ("Configurer les IDs des moteurs du leader", ["motors", "--id", DEFAULT_LEADER_ID, "--leader", "--setup"]),
        ("Calibrer le bras (invalide les modèles entraînés)", ["calibrate", "--id", DEFAULT_FOLLOWER_ID]),
        ("Calibrer le leader", ["calibrate", "--id", DEFAULT_LEADER_ID, "--leader"]),
        ("Réinstaller les calibrations du dépôt", ["calibrations", "--force"]),
        ("Configurer les caméras à la main (index ↔ vue)", ["cameras", "--setup"]),
        ("Remplacer les références des caméras par les caméras actuelles", ["cameras", "--capture-references"]),
        ("Mettre à jour le programme", ["update"]),
    ])


def _more_menu(input_fn, run_command) -> None:
    choice = _ask(input_fn, "Plus", [
        "Téléopération (le bras copie le leader)",
        "Installer ce PC (première fois)",
        "Réglages avancés",
        "Tester le bras (moteurs, puis garde-fou : chaque articulation et la pince bougent un peu)",
    ])
    if choice == "1":
        _run(run_command, ["manual", *ARMS])
    elif choice == "2":
        _run(run_command, ["install"])
    elif choice == "3":
        _advanced_menu(input_fn, run_command)
    elif choice == "4":
        if _steps(run_command, ARM_TEST_STEPS, "Plus → 4"):
            print(paint("ok", "\nBras testé : moteurs et pince répondent."))


def run_in_subprocess(argv: list[str], call: Callable[[list[str]], int] | None = None) -> int:
    """Run one `so101` subcommand in a fresh Python process. A command that stops on an error inside
    the menu's own process can leave the arm's serial port open (seen at the lab on 19 Oct: COM7 stayed
    busy until the menu was closed); a separate process always releases it when it ends."""
    import subprocess

    return (call or subprocess.call)([sys.executable, "-m", "robot_control.cli", *argv])


def run_menu(
    input_fn: Callable[[str], str] = input,
    run_command: Callable[[list[str]], int] | None = None,
    count=None,
) -> None:
    if run_command is None:
        run_command = run_in_subprocess

    while True:
        print(
            f"\n{paint('title', '===== SO-101 · WALL-E =====')}\n"
            f"  {paint('number', '1.')} Lancer la cellule\n"
            f"  {paint('number', '2.')} Calibrer les caméras\n"
            f"  {paint('number', '3.')} Annoter\n"
            f"  {paint('number', '4.')} Plus\n"
            f"  {paint('dim', 'h. Aide   q. Quitter')}"
        )
        choice = input_fn("> ").strip().lower()
        if choice in ("q", ""):
            return
        if choice == "h":
            print(HELP_TEXT)
        elif choice == "1":
            _launch(input_fn, run_command)
        elif choice == "2":
            _cameras_menu(input_fn, run_command)
        elif choice == "3":
            _annotate_menu(input_fn, run_command)
        elif choice == "4":
            _more_menu(input_fn, run_command)
        else:
            print(paint("bad", "Choix inconnu.") + " Tapez h pour l'aide.")
