"""Interactive menu: `so101` with no arguments. Every entry runs the same
subcommand you could type by hand (shown before it runs), so the menu is only
a friendlier front door — see docs/roadmap-entrainement.md for the whole workflow.

The entries follow the order of a working session: prepare the PC (first time
only), check the motors, put the cameras back in place, then use the arm, the
data and the models.
"""

from __future__ import annotations

from typing import Callable

DEFAULT_FOLLOWER_ID = "mon_bras_follower"
DEFAULT_LEADER_ID = "mon_bras_leader"
DEFAULT_DATASET = "formes"

HELP_TEXT = """
=== Aide ===
Tapez le numéro d'une entrée puis Entrée. 'q' ou Entrée vide = retour / quitter.

PRÉPARER (dans cet ordre en début de session)
1 Installer ce PC     Une seule fois par PC : calibrations des bras (celles du dépôt, ne pas
                      recalibrer), ports des bras, caméras reconnues automatiquement.
2 Test moteurs        Les 6 moteurs répondent ? Puis le garde-fou (petit mouvement de chaque
                      articulation), exigé avant tout mouvement du bras, valable 30 min.
3 Caméras             Reconnaître quelle caméra est quelle vue, puis RECALER : les contours de la
                      scène d'enregistrement s'affichent sur l'image, on bouge la caméra jusqu'à « ok ».
UTILISER
4 Téléopération       Vous bougez le leader, le follower copie.
5 Enregistrer         Démonstrations (pick and place) : 1 = un épisode, 2 = stopper, 3 = quitter.
                      Une forme par jeu de données ; la consigne est demandée au début.
6 Tester un modèle    Le modèle pilote le bras seul ; vous notez chaque essai (réussi / raté), ou
                      vous corrigez au leader (DAgger). Taux de réussite avec intervalle de confiance.
DONNÉES ET MODÈLES
7 Données et entraînement   Relire un épisode, préparer les données (fusion des formes, consignes,
                      jeu de test), envoyer sur Hugging Face, générer les commandes d'entraînement.
8 Vision              Photos des pièces (conformes / non conformes) et annotation, pour YOLO.
9 Avancé              Ports, IDs des moteurs, calibration, configuration manuelle, mise à jour.

Les bras s'appellent mon_bras_follower / mon_bras_leader sur tous les PC.
Ne déplacez plus les caméras entre les enregistrements et les tests d'un modèle.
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


def _pick(input_fn, run_command, title: str, entries: list[tuple[str, list[str]]]) -> None:
    choice = _ask(input_fn, title, [label for label, _ in entries])
    if choice.isdigit() and 1 <= int(choice) <= len(entries):
        _run(run_command, entries[int(choice) - 1][1])


def _motors_menu(input_fn, run_command) -> None:
    _pick(input_fn, run_command, "Test moteurs", [
        ("Chaîne des moteurs du follower (les 6 répondent ?)", ["motors", "--id", DEFAULT_FOLLOWER_ID]),
        ("Chaîne des moteurs du leader", ["motors", "--id", DEFAULT_LEADER_ID, "--leader"]),
        ("Garde-fou du follower (petit mouvement de chaque articulation)", ["check", "--id", DEFAULT_FOLLOWER_ID]),
    ])


def _cameras_menu(input_fn, run_command) -> None:
    choice = _ask(input_fn, "Caméras", [
        "Reconnaître les caméras automatiquement (quelle caméra = quelle vue)",
        "Recaler les caméras sur la référence (en direct)",
        "Voir les 3 caméras en direct",
        "Remplacer les références par la 1re image d'un enregistrement",
        "Remplacer les références par les caméras actuelles (cellule refaite)",
    ])
    if choice == "1":
        _run(run_command, ["cameras", "--auto"])
    elif choice == "2":
        _run(run_command, ["cameras", "--align"])
    elif choice == "3":
        _run(run_command, ["photo"])
    elif choice == "4":
        name = input_fn("Nom de l'enregistrement (ex. TRIANGLE_1) : ").strip()
        if name:
            _run(run_command, ["cameras", "--references-from", name])
    elif choice == "5":
        _run(run_command, ["cameras", "--capture-references"])


def _rec_questions(input_fn, run_command) -> None:
    from robot_control.modes.prepare import suggest_instruction
    from robot_control.modes.rec import clean_dataset_name

    print("\nEnregistrement : 1 = enregistrer un épisode, 2 = stopper (pendant l'épisode), 3 = quitter.")
    print("Une forme par jeu de données (ex. CERCLE_1). Même nom = on continue à la suite.")
    typed = input_fn(f"Nom du jeu de données [{DEFAULT_DATASET}] : ").strip()
    name = clean_dataset_name(typed) or DEFAULT_DATASET
    if typed and name != typed:
        print(f"Nom utilisé : {name}")
    suggestion = suggest_instruction(name)
    task = input_fn(f"Consigne (en anglais) [{suggestion}] : ").strip() or suggestion
    show = input_fn("Afficher les caméras en direct dans Rerun ? Plus lourd pour le PC (o/N) : ").strip().lower() == "o"
    argv = ["rec", "--follower-id", DEFAULT_FOLLOWER_ID, "--leader-id", DEFAULT_LEADER_ID, "--name", name, "--task", task]
    if not show:
        argv.append("--no-display")
    _run(run_command, argv)


def _data_menu(input_fn, run_command) -> None:
    choice = _ask(input_fn, "Données et entraînement", [
        "Relire un enregistrement",
        "Préparer les données pour l'entraînement (fusion, consignes, jeu de test)",
        "Envoyer un jeu de données sur Hugging Face",
        "Commandes d'entraînement (Runpod ou serveur de l'école)",
    ])
    if choice == "1":
        name = input_fn("Nom du jeu de données : ").strip()
        episode = input_fn("Numéro d'épisode [0] : ").strip() or "0"
        if name:
            _run(run_command, ["visualize", "--name", name, "--episode", episode])
    elif choice == "2":
        _run(run_command, ["prepare"])
    elif choice == "3":
        _run(run_command, ["push"])
    elif choice == "4":
        _run(run_command, ["train-commands"])


def _model_menu(input_fn, run_command) -> None:
    _pick(input_fn, run_command, "Tester un modèle", [
        ("Essais sur le bras (notés réussi / raté) ou correction au leader",
         ["test-model", "--follower-id", DEFAULT_FOLLOWER_ID, "--leader-id", DEFAULT_LEADER_ID]),
        ("Bilan des essais (taux de réussite et intervalle de confiance)", ["results"]),
    ])


def _vision_menu(input_fn, run_command) -> None:
    _pick(input_fn, run_command, "Vision (YOLO)", [
        ("Photos de pièces conformes", ["photo", "--state", "bon"]),
        ("Photos de pièces NON conformes (couleur, déformation)", ["photo", "--state", "defaut_couleur"]),
        ("Annoter les photos de scène (rectangles)", ["annotate"]),
    ])


def _advanced_menu(input_fn, run_command) -> None:
    _pick(input_fn, run_command, "Avancé", [
        ("Détecter et mémoriser les ports (débrancher un bras à la fois)",
         ["ports", "--follower-id", DEFAULT_FOLLOWER_ID, "--leader-id", DEFAULT_LEADER_ID]),
        ("Configurer les IDs des moteurs du follower", ["motors", "--id", DEFAULT_FOLLOWER_ID, "--setup"]),
        ("Configurer les IDs des moteurs du leader", ["motors", "--id", DEFAULT_LEADER_ID, "--leader", "--setup"]),
        ("Calibrer le follower (⚠ invalide les modèles entraînés)", ["calibrate", "--id", DEFAULT_FOLLOWER_ID]),
        ("Calibrer le leader", ["calibrate", "--id", DEFAULT_LEADER_ID, "--leader"]),
        ("Réinstaller les calibrations du dépôt", ["calibrations", "--force"]),
        ("Configurer les caméras à la main (index ↔ vue)", ["cameras", "--setup"]),
        ("Mettre à jour le programme (git pull)", ["update"]),
    ])


def run_menu(input_fn: Callable[[str], str] = input, run_command: Callable[[list[str]], int] | None = None) -> None:
    if run_command is None:
        from robot_control.cli import main

        run_command = main

    while True:
        print(
            "\n===== SO-101 =====\n"
            " PRÉPARER\n"
            "  1. Installer ce PC (première fois)\n"
            "  2. Test moteurs\n"
            "  3. Caméras (reconnaître, recaler)\n"
            " UTILISER\n"
            "  4. Téléopération\n"
            "  5. Enregistrer des démonstrations\n"
            "  6. Tester un modèle\n"
            " DONNÉES ET MODÈLES\n"
            "  7. Données et entraînement\n"
            "  8. Vision : photos et annotation\n"
            "  9. Avancé\n"
            "  h. Aide   q. Quitter"
        )
        choice = input_fn("> ").strip().lower()
        if choice in ("q", ""):
            return
        if choice == "h":
            print(HELP_TEXT)
        elif choice == "1":
            _run(run_command, ["install"])
        elif choice == "2":
            _motors_menu(input_fn, run_command)
        elif choice == "3":
            _cameras_menu(input_fn, run_command)
        elif choice == "4":
            _run(run_command, ["manual", "--follower-id", DEFAULT_FOLLOWER_ID, "--leader-id", DEFAULT_LEADER_ID])
        elif choice == "5":
            _rec_questions(input_fn, run_command)
        elif choice == "6":
            _model_menu(input_fn, run_command)
        elif choice == "7":
            _data_menu(input_fn, run_command)
        elif choice == "8":
            _vision_menu(input_fn, run_command)
        elif choice == "9":
            _advanced_menu(input_fn, run_command)
        else:
            print("Choix inconnu. Tapez 'h' pour l'aide.")
