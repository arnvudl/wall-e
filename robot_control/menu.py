"""Interactive menu: `so101` with no arguments. Every entry runs the same
subcommand you could type by hand (shown before it runs), so the menu is only
a friendlier front door — see docs/strategie.md for the whole workflow.

Four entries follow a working session: prepare (motors, guard, cameras in one
go), record the v2 plan, test a model, handle the data. Everything else is
under "Plus".
"""

from __future__ import annotations

from typing import Callable

DEFAULT_FOLLOWER_ID = "mon_bras_follower"
DEFAULT_LEADER_ID = "mon_bras_leader"
ARMS = ["--follower-id", DEFAULT_FOLLOWER_ID, "--leader-id", DEFAULT_LEADER_ID]

HELP_TEXT = """
=== Aide ===
Tapez le numéro d'une entrée puis Entrée. 'q' ou Entrée vide = retour / quitter.

1 Préparer la séance   Enchaîne : les 6 moteurs de chaque bras répondent, garde-fou du follower (petit
                       mouvement de chaque articulation, valable 30 min), recalage des caméras sur la
                       référence (Entrée = valider la vue). S'arrête à la première erreur.
2 Enregistrer          Le plan v2 avec le nombre d'épisodes déjà enregistrés sur ce PC. Choisir une
                       ligne lance l'enregistrement : 1 = un épisode, 2 = stopper, 3 = quitter.
3 Tester un modèle     Le modèle pilote le bras seul ; vous notez chaque essai, ou vous corrigez au
                       leader (DAgger). Bilan : taux de réussite avec intervalle de confiance.
4 Données              Relire un épisode, préparer les données (fusion, consignes, jeu de test),
                       envoyer sur Hugging Face, commandes d'entraînement.
5 Plus                 Téléopération, caméras, photos YOLO, installer ce PC, tests moteurs un par un,
                       réglages avancés (ports, IDs, calibration, mise à jour).

Les bras s'appellent mon_bras_follower / mon_bras_leader sur tous les PC.
"""


def _ask(input_fn: Callable[[str], str], title: str, options: list[str]) -> str:
    print(f"\n--- {title} ---")
    for index, label in enumerate(options, start=1):
        print(f"  {index}. {label}")
    print("  q. Retour")
    return input_fn("> ").strip().lower()


def _run(run_command: Callable[[list[str]], int], argv: list[str]) -> int:
    print(f"\n$ so101 {' '.join(argv)}\n")
    try:
        code = run_command(argv)
    except SystemExit as error:
        code = error.code
    except KeyboardInterrupt:
        print("\nInterrompu.")
        return 1
    if code:
        print(f"\n(terminé avec une erreur, code {code})")
    return code or 0


def _pick(input_fn, run_command, title: str, entries: list[tuple[str, list[str]]]) -> None:
    choice = _ask(input_fn, title, [label for label, _ in entries])
    if choice.isdigit() and 1 <= int(choice) <= len(entries):
        _run(run_command, entries[int(choice) - 1][1])


PREPARE_STEPS = [
    ["motors", "--id", DEFAULT_FOLLOWER_ID],
    ["motors", "--id", DEFAULT_LEADER_ID, "--leader"],
    ["check", "--id", DEFAULT_FOLLOWER_ID],
    ["cameras", "--align"],
]


def _prepare_session(run_command) -> None:
    print("\nPréparation : moteurs du follower, moteurs du leader, garde-fou, recalage des caméras.")
    for argv in PREPARE_STEPS:
        if _run(run_command, argv):
            print("Préparation arrêtée : corrigez ce problème puis relancez 1.")
            return
    print("\nSéance prête.")


def _rec(input_fn, run_command, name: str, task: str) -> None:
    show = input_fn("Afficher les caméras en direct dans Rerun ? Plus lourd pour le PC (o/N) : ").strip().lower() == "o"
    argv = ["rec", *ARMS, "--name", name, "--task", task]
    if not show:
        argv.append("--no-display")
    _run(run_command, argv)


def _record_menu(input_fn, run_command, count: Callable[[str], int]) -> None:
    from robot_control.modes.plan import PLAN_V2, format_plan
    from robot_control.modes.prepare import suggest_instruction
    from robot_control.modes.rec import clean_dataset_name

    print("\n--- Enregistrer : plan v2 ---")
    print(format_plan({step.name: count(step.name) for step in PLAN_V2}))
    print("  Mélangez les formes ; tous les 10 épisodes, bougez un peu une caméra (et notez-le).")
    print("  a. Autre nom de jeu de données   x. Retirer des épisodes ratés   q. Retour")
    choice = input_fn("> ").strip().lower()
    if choice.isdigit() and 1 <= int(choice) <= len(PLAN_V2):
        step = PLAN_V2[int(choice) - 1]
        print(f"\n{step.label} : consigne « {suggest_instruction(step.name)} »")
        print("Enregistrement : 1 = enregistrer un épisode, 2 = stopper (pendant l'épisode), 3 = quitter.")
        _rec(input_fn, run_command, step.name, suggest_instruction(step.name))
    elif choice == "x":
        name = input_fn("Jeu de données (ex. POUBELLE_V2) : ").strip()
        episodes = input_fn("Numéros des épisodes à retirer (séparés par des espaces) : ").split()
        if name and episodes and all(e.isdigit() for e in episodes):
            _run(run_command, ["retirer", name, *episodes])
    elif choice == "a":
        typed = input_fn("Nom du jeu de données : ").strip()
        name = clean_dataset_name(typed)
        if not name:
            return
        if name != typed:
            print(f"Nom utilisé : {name}")
        suggestion = suggest_instruction(name)
        task = input_fn(f"Consigne (en anglais) [{suggestion}] : ").strip() or suggestion
        _rec(input_fn, run_command, name, task)


def _model_menu(input_fn, run_command) -> None:
    choice = _ask(input_fn, "Tester un modèle", [
        "Essais sur le bras (notés réussi / raté) ou correction au leader",
        "Bilan des essais (taux de réussite et intervalle de confiance)",
        "Revoir un essai gardé dans Rerun (ce que le modèle a prévu, bloc par bloc)",
        "v2 : photo de la cellule vide (avant les essais v2, sans pièce sur le tapis)",
    ])
    if choice == "1":
        _run(run_command, ["test-model", *ARMS])
    elif choice == "2":
        _run(run_command, ["results"])
    elif choice == "3":
        path = input_fn("Fichier .rrd (vide = le dernier essai) : ").strip().strip('"')
        _run(run_command, ["rerun", "ouvrir", *([path] if path else [])])
    elif choice == "4":
        _run(run_command, ["vide"])


def _ask_episode(input_fn) -> tuple[str, str]:
    name = input_fn("Nom du jeu de données (ex. STAR_V2) : ").strip()
    episode = input_fn("Numéro d'épisode [0] : ").strip() or "0"
    return name, episode


def _data_menu(input_fn, run_command) -> None:
    choice = _ask(input_fn, "Données et entraînement", [
        "Revoir un épisode dans Rerun (bras en 3D, caméras en place, ordres et mesures)",
        "Revoir un épisode à côté du jumeau (MuJoCo rejoue les mêmes ordres)",
        "Contrôle qualité de tous les épisodes (et catalogue Rerun)",
        "Préparer les données pour l'entraînement (fusion, consignes, jeu de test)",
        "v2 : posture cible et coupe après la prise (jeux « cible » et « coupe », après le 4)",
        "v2 : trajets de dépose par case, tirés des démonstrations",
        "Envoyer un jeu de données sur Hugging Face",
        "Commandes d'entraînement (Runpod ou serveur de l'école)",
        "Diagnostiquer un entraînement (journal : meilleure étape, sur-apprentissage, plateau)",
    ])
    if choice in ("1", "2"):
        name, episode = _ask_episode(input_fn)
        if name:
            _run(run_command, ["rerun", "episode", name, episode, *(["--jumeau"] if choice == "2" else [])])
    elif choice == "3":
        catalog = input_fn("Ouvrir aussi le catalogue de tous les épisodes dans Rerun ? (o/N) : ").strip().lower() == "o"
        _run(run_command, ["rerun", "qualite", *(["--catalogue"] if catalog else [])])
    elif choice == "4":
        _run(run_command, ["prepare"])
    elif choice == "5":
        name = input_fn("Nom du jeu préparé [formes_v2] : ").strip() or "formes_v2"
        _run(run_command, ["cible", name])
    elif choice == "6":
        _run(run_command, ["depose"])
    elif choice == "7":
        _run(run_command, ["push"])
    elif choice == "8":
        _run(run_command, ["train-commands"])
    elif choice == "9":
        log = input_fn("Fichier journal (train_<modèle>.log) : ").strip().strip('"')
        if log:
            steps = input_fn("Nombre total d'étapes (vide = inconnu) : ").strip()
            every = input_fn("Une sauvegarde toutes les N étapes (vide = inconnu) : ").strip()
            extra = (["--steps", steps] if steps.isdigit() else []) + (["--save-every", every] if every.isdigit() else [])
            _run(run_command, ["diagnose-training", log, *extra])


def _cameras_menu(input_fn, run_command) -> None:
    choice = _ask(input_fn, "Caméras", [
        "Reconnaître les caméras automatiquement (quelle caméra = quelle vue)",
        "Recaler les caméras sur la référence (en direct)",
        "Voir les 3 caméras en direct",
        "Remplacer les références par les caméras actuelles (nouveau montage)",
        "Remplacer les références par la 1re image d'un enregistrement",
    ])
    if choice == "1":
        _run(run_command, ["cameras", "--auto"])
    elif choice == "2":
        _run(run_command, ["cameras", "--align"])
    elif choice == "3":
        _run(run_command, ["photo"])
    elif choice == "4":
        _run(run_command, ["cameras", "--capture-references"])
    elif choice == "5":
        name = input_fn("Nom de l'enregistrement (ex. HEX_V2) : ").strip()
        if name:
            _run(run_command, ["cameras", "--references-from", name])


def _vision_menu(input_fn, run_command) -> None:
    _pick(input_fn, run_command, "Vision (YOLO)", [
        ("Photos de pièces conformes", ["photo", "--state", "bon"]),
        ("Photos de pièces NON conformes (couleur, déformation)", ["photo", "--state", "defaut_couleur"]),
        ("Annoter les photos de scène (rectangles)", ["annotate"]),
    ])


def _motors_menu(input_fn, run_command) -> None:
    _pick(input_fn, run_command, "Tests moteurs un par un", [
        ("Chaîne des moteurs du follower (les 6 répondent ?)", ["motors", "--id", DEFAULT_FOLLOWER_ID]),
        ("Chaîne des moteurs du leader", ["motors", "--id", DEFAULT_LEADER_ID, "--leader"]),
        ("Garde-fou du follower (petit mouvement de chaque articulation)", ["check", "--id", DEFAULT_FOLLOWER_ID]),
    ])


def _advanced_menu(input_fn, run_command) -> None:
    _pick(input_fn, run_command, "Réglages avancés", [
        ("Détecter et mémoriser les ports (débrancher un bras à la fois)", ["ports", *ARMS]),
        ("Configurer les IDs des moteurs du follower", ["motors", "--id", DEFAULT_FOLLOWER_ID, "--setup"]),
        ("Configurer les IDs des moteurs du leader", ["motors", "--id", DEFAULT_LEADER_ID, "--leader", "--setup"]),
        ("Calibrer le follower (⚠ invalide les modèles entraînés)", ["calibrate", "--id", DEFAULT_FOLLOWER_ID]),
        ("Calibrer le leader", ["calibrate", "--id", DEFAULT_LEADER_ID, "--leader"]),
        ("Réinstaller les calibrations du dépôt", ["calibrations", "--force"]),
        ("Configurer les caméras à la main (index ↔ vue)", ["cameras", "--setup"]),
        ("Mettre à jour le programme (git pull)", ["update"]),
    ])


def _more_menu(input_fn, run_command) -> None:
    choice = _ask(input_fn, "Plus", [
        "Téléopération (le follower copie le leader)",
        "Caméras (reconnaître, recaler, voir, nouvelles références)",
        "Vision : photos et annotation pour YOLO",
        "Installer ce PC (première fois)",
        "Tests moteurs un par un",
        "Réglages avancés (ports, IDs, calibration, mise à jour)",
    ])
    if choice == "1":
        _run(run_command, ["manual", *ARMS])
    elif choice == "2":
        _cameras_menu(input_fn, run_command)
    elif choice == "3":
        _vision_menu(input_fn, run_command)
    elif choice == "4":
        _run(run_command, ["install"])
    elif choice == "5":
        _motors_menu(input_fn, run_command)
    elif choice == "6":
        _advanced_menu(input_fn, run_command)


def run_in_subprocess(argv: list[str], call: Callable[[list[str]], int] | None = None) -> int:
    """Run one `so101` subcommand in a fresh Python process. A command that stops on an error inside
    the menu's own process can leave the arm's serial port open (seen at the lab on 19 Oct: COM7 stayed
    busy until the menu was closed); a separate process always releases it when it ends."""
    import subprocess
    import sys

    return (call or subprocess.call)([sys.executable, "-m", "robot_control.cli", *argv])


def _local_count(name: str) -> int:
    from lerobot.utils.constants import HF_LEROBOT_HOME

    from robot_control.modes.plan import count_episodes

    return count_episodes(name, HF_LEROBOT_HOME)


def run_menu(
    input_fn: Callable[[str], str] = input,
    run_command: Callable[[list[str]], int] | None = None,
    count: Callable[[str], int] = _local_count,
) -> None:
    if run_command is None:
        run_command = run_in_subprocess

    while True:
        print(
            "\n===== SO-101 =====\n"
            "  1. Préparer la séance (moteurs, garde-fou, caméras)\n"
            "  2. Enregistrer (plan v2)\n"
            "  3. Tester un modèle\n"
            "  4. Données et entraînement\n"
            "  5. Plus (téléopération, caméras, vision, réglages)\n"
            "  h. Aide   q. Quitter"
        )
        choice = input_fn("> ").strip().lower()
        if choice in ("q", ""):
            return
        if choice == "h":
            print(HELP_TEXT)
        elif choice == "1":
            _prepare_session(run_command)
        elif choice == "2":
            _record_menu(input_fn, run_command, count)
        elif choice == "3":
            _model_menu(input_fn, run_command)
        elif choice == "4":
            _data_menu(input_fn, run_command)
        elif choice == "5":
            _more_menu(input_fn, run_command)
        else:
            print("Choix inconnu. Tapez 'h' pour l'aide.")
