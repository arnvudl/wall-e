"""Interactive menu: `so101` with no arguments. Every entry runs the same
subcommand you could type by hand (shown before it runs), so the menu is only
a friendlier front door — see docs/quickstart.md for the underlying commands.
"""

from __future__ import annotations

from typing import Callable

DEFAULT_FOLLOWER_ID = "mon_bras_follower"
DEFAULT_LEADER_ID = "mon_bras_leader"
DEFAULT_DATASET = "triangle_good"

HELP_TEXT = """
=== Aide ===
Tapez le numéro d'une entrée puis Entrée. 'q' ou Entrée vide = retour / quitter.

1 Test moteurs      Vérifie que les 6 moteurs répondent (chaîne), puis le garde-fou
                    (petit mouvement de chaque articulation). À faire en début de session.
2 Téléopération     Vous bougez le bras leader, le follower le copie.
3 Configuration     Détection des ports, IDs des moteurs, calibration. Une seule fois
                    (ou après un changement de moteur / recalibration).
4 Record vidéo      Trouver les caméras, enregistrer des démonstrations (vues + positions),
                    relire un épisode. Détails : docs/etape-1-enregistrement.md
5 Contrôle clavier  Un moteur à la fois, sans leader (debug).

Ordre conseillé la première fois : 3 (ports, IDs, calibration) -> 1 -> 2 -> 4.
Les bras sont supposés s'appeler mon_bras_follower / mon_bras_leader.
Un garde-fou réussi (Test moteurs, entrée 3) est exigé avant tout mouvement (valide 30 min).
"""


def _ask(input_fn: Callable[[str], str], title: str, options: list[str]) -> str:
    print(f"\n--- {title} ---")
    for index, label in enumerate(options, start=1):
        print(f"  {index}. {label}")
    print("  q. Retour")
    return input_fn("> ").strip().lower()


def _run(run_command: Callable[[list[str]], int], argv: list[str]) -> None:
    print(f"\n$ so101 {' '.join(argv)}\n")
    try:
        code = run_command(argv)
    except SystemExit as error:
        code = error.code
    except KeyboardInterrupt:
        print("\nInterrompu.")
        return
    if code:
        print(f"\n(terminé avec une erreur, code {code})")


def _test_menu(input_fn, run_command) -> None:
    choice = _ask(input_fn, "Test moteurs", [
        "Chaîne des moteurs du follower (les 6 répondent ?)",
        "Chaîne des moteurs du leader",
        "Garde-fou du follower (petit mouvement de chaque articulation)",
        "Garde-fou complet (balayage sur toute la plage, bras déplié)",
    ])
    argv = {
        "1": ["motors", "--id", DEFAULT_FOLLOWER_ID],
        "2": ["motors", "--id", DEFAULT_LEADER_ID, "--leader"],
        "3": ["check", "--id", DEFAULT_FOLLOWER_ID],
        "4": ["check", "--id", DEFAULT_FOLLOWER_ID, "--full"],
    }.get(choice)
    if argv:
        _run(run_command, argv)


def _config_menu(input_fn, run_command) -> None:
    choice = _ask(input_fn, "Configuration", [
        "Détecter et mémoriser les ports (follower + leader)",
        "Configurer les IDs des moteurs du follower",
        "Configurer les IDs des moteurs du leader",
        "Calibrer le follower",
        "Calibrer le leader",
        "Tout enchaîner (ports + calibration des deux bras)",
    ])
    argv = {
        "1": ["ports", "--follower-id", DEFAULT_FOLLOWER_ID, "--leader-id", DEFAULT_LEADER_ID],
        "2": ["motors", "--id", DEFAULT_FOLLOWER_ID, "--setup"],
        "3": ["motors", "--id", DEFAULT_LEADER_ID, "--leader", "--setup"],
        "4": ["calibrate", "--id", DEFAULT_FOLLOWER_ID],
        "5": ["calibrate", "--id", DEFAULT_LEADER_ID, "--leader"],
        "6": ["setup", "--follower-id", DEFAULT_FOLLOWER_ID, "--leader-id", DEFAULT_LEADER_ID],
    }.get(choice)
    if argv:
        _run(run_command, argv)


def _record_menu(input_fn, run_command) -> None:
    choice = _ask(input_fn, "Record vidéo", [
        "Détecter les caméras (index + image de contrôle)",
        "Enregistrer des démonstrations",
        "Relire un enregistrement",
    ])
    if choice == "1":
        _run(run_command, ["cameras"])
    elif choice == "2":
        _record_questions(input_fn, run_command)
    elif choice == "3":
        name = input_fn(f"Nom du jeu de données [{DEFAULT_DATASET}] : ").strip() or DEFAULT_DATASET
        episode = input_fn("Numéro d'épisode [0] : ").strip() or "0"
        _run(run_command, ["visualize", "--name", name, "--episode", episode])


def _record_questions(input_fn, run_command) -> None:
    print("\nDonnez l'index de chaque caméra (voir 'Détecter les caméras'). Vide = pas de caméra.")
    argv = ["record", "--follower-id", DEFAULT_FOLLOWER_ID, "--leader-id", DEFAULT_LEADER_ID]
    for view in ("trepied", "statif", "boite"):
        index = input_fn(f"Index de la caméra '{view}' : ").strip()
        if index.isdigit():
            argv += ["--camera", f"{view}={index}"]
    if "--camera" not in argv:
        print("Il faut au moins une caméra.")
        return
    name = input_fn(f"Nom du jeu de données [{DEFAULT_DATASET}] : ").strip() or DEFAULT_DATASET
    task = input_fn("Description de la tâche [Prendre le triangle et le poser dans la zone d'échange] : ").strip()
    episodes = input_fn("Nombre d'épisodes [10] : ").strip() or "10"
    resume = input_fn("Ajouter à un jeu de données existant ? (o/N) : ").strip().lower() == "o"
    argv += ["--name", name, "--episodes", episodes]
    if task:
        argv += ["--task", task]
    if resume:
        argv.append("--resume")
    _run(run_command, argv)


def run_menu(input_fn: Callable[[str], str] = input, run_command: Callable[[list[str]], int] | None = None) -> None:
    if run_command is None:
        from robot_control.cli import main

        run_command = main

    while True:
        print(
            "\n===== SO-101 =====\n"
            "  1. Test moteurs\n"
            "  2. Téléopération\n"
            "  3. Configuration\n"
            "  4. Record vidéo\n"
            "  5. Contrôle clavier (debug)\n"
            "  h. Aide\n"
            "  q. Quitter"
        )
        choice = input_fn("> ").strip().lower()
        if choice in ("q", ""):
            return
        if choice == "h":
            print(HELP_TEXT)
        elif choice == "1":
            _test_menu(input_fn, run_command)
        elif choice == "2":
            _run(run_command, ["manual", "--follower-id", DEFAULT_FOLLOWER_ID, "--leader-id", DEFAULT_LEADER_ID])
        elif choice == "3":
            _config_menu(input_fn, run_command)
        elif choice == "4":
            _record_menu(input_fn, run_command)
        elif choice == "5":
            _run(run_command, ["debug", "--id", DEFAULT_FOLLOWER_ID])
        else:
            print("Choix inconnu. Tapez 'h' pour l'aide.")
