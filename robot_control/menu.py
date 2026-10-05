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
3 Configuration     Ports, IDs des moteurs, calibration, caméras. Une seule fois
                    (ou après un changement de moteur / de caméra).
4 Mode Photo        Les caméras en direct côte à côte ; ESPACE = une photo par caméra,
                    rangée par forme et état. Sert à entraîner la vision (sans bras).
5 Annoter           Trace un rectangle autour de chaque pièce des photos de scène et choisit sa forme.
6 Enregistrer       Pick and place : 1 = enregistrer un épisode, 2 = stopper (pendant
                    l'épisode), 3 = quitter. Bras + caméras. Sert à entraîner le bras.
7 Relire            Rejoue un épisode enregistré (vidéos des caméras + positions des moteurs).
8 Hugging Face      Envoie un enregistrement en ligne (privé), vérifie chaque fichier,
                    puis propose de mettre la copie locale à la corbeille.

Les caméras ne servent qu'à un mode à la fois : Photo OU Pick and Place, jamais les deux ensemble.
Ne bougez plus les caméras entre les photos et les enregistrements.
Ordre conseillé la première fois : 3 (ports, IDs, calibration, caméras) -> 1 -> 6 -> 7 -> 8.
Les bras sont supposés s'appeler mon_bras_follower / mon_bras_leader.
Un garde-fou réussi (Test moteurs, entrée 3) est exigé avant tout mouvement du bras (valide 30 min).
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
    ])
    argv = {
        "1": ["motors", "--id", DEFAULT_FOLLOWER_ID],
        "2": ["motors", "--id", DEFAULT_LEADER_ID, "--leader"],
        "3": ["check", "--id", DEFAULT_FOLLOWER_ID],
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
        "Configurer les caméras (quel index = quelle vue)",
        "Installer les calibrations du dépôt (nouveau PC, sans recalibrer)",
    ])
    argv = {
        "1": ["ports", "--follower-id", DEFAULT_FOLLOWER_ID, "--leader-id", DEFAULT_LEADER_ID],
        "2": ["motors", "--id", DEFAULT_FOLLOWER_ID, "--setup"],
        "3": ["motors", "--id", DEFAULT_LEADER_ID, "--leader", "--setup"],
        "4": ["calibrate", "--id", DEFAULT_FOLLOWER_ID],
        "5": ["calibrate", "--id", DEFAULT_LEADER_ID, "--leader"],
        "6": ["cameras", "--setup"],
        "7": ["calibrations"],
    }.get(choice)
    if argv:
        _run(run_command, argv)


def _replay_questions(input_fn, run_command) -> None:
    name = input_fn(f"Nom du jeu de données [{DEFAULT_DATASET}] : ").strip() or DEFAULT_DATASET
    episode = input_fn("Numéro d'épisode [0] : ").strip() or "0"
    _run(run_command, ["visualize", "--name", name, "--episode", episode])


def _rec_questions(input_fn, run_command) -> None:
    print("\nEnregistrement simple : 1 = enregistrer un épisode, 2 = stopper (pendant l'épisode), 3 = quitter.")
    from robot_control.modes.rec import clean_dataset_name

    typed = input_fn(f"Nom du jeu de données (lettres, chiffres, _ et -) [{DEFAULT_DATASET}] : ").strip()
    name = clean_dataset_name(typed) or DEFAULT_DATASET
    if typed and name != typed:
        print(f"Nom utilisé : {name}")
    show = input_fn("Afficher les caméras en direct dans Rerun ? Plus lourd pour le PC (o/N) : ").strip().lower() == "o"
    argv = ["rec", "--follower-id", DEFAULT_FOLLOWER_ID, "--leader-id", DEFAULT_LEADER_ID, "--name", name]
    if not show:
        argv.append("--no-display")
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
            "  4. Mode Photo\n"
            "  5. Annoter les photos de scène\n"
            "  6. Enregistrer (pick and place)\n"
            "  7. Relire un enregistrement\n"
            "  8. Envoyer sur Hugging Face\n"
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
            _run(run_command, ["photo"])
        elif choice == "5":
            _run(run_command, ["annotate"])
        elif choice == "6":
            _rec_questions(input_fn, run_command)
        elif choice == "7":
            _replay_questions(input_fn, run_command)
        elif choice == "8":
            _run(run_command, ["push"])
        else:
            print("Choix inconnu. Tapez 'h' pour l'aide.")
