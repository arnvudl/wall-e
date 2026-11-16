"""Interactive menu: `so101` with no arguments. Every entry runs the same
subcommand you could type by hand (shown before it runs), so the menu is only
a friendlier front door — see docs/strategie.md for the whole workflow.

Seven entries follow a lab session: prepare, record, automatic mode, pieces' photos, test a model, send data and train, more. Everything
else is under "Plus". The analysis and data tools that Claude runs are not in the menu: see docs/outils.md.
"""

from __future__ import annotations

from typing import Callable

DEFAULT_FOLLOWER_ID = "mon_bras_follower"
DEFAULT_LEADER_ID = "mon_bras_leader"
ARMS = ["--follower-id", DEFAULT_FOLLOWER_ID, "--leader-id", DEFAULT_LEADER_ID]

HELP_TEXT = """
=== Aide ===
Tapez le numéro d'une entrée puis Entrée. 'q' ou Entrée vide = retour / quitter.

1 Préparer la séance   Enchaîne : les 6 moteurs du follower (et du leader si on le dit) répondent, garde-fou du follower (petit
                       mouvement de chaque articulation, valable 30 min), recalage des caméras sur la
                       référence (Entrée = valider la vue). S'arrête à la première erreur.
2 Enregistrer          Le plan v2 avec le nombre d'épisodes déjà enregistrés sur ce PC. Choisir une
                       ligne lance l'enregistrement : 1 = un épisode, 2 = stopper, 3 = quitter.
3 Mode automatique     1 = photo de la cellule vide (tapis sans pièce, à refaire si une caméra a bougé),
                       2 = lancer : la caméra du dessus voit les pièces, la file d'attente choisit la
                       suivante, le robot la prend (conforme : zone d'échange, non conforme : poubelle).
                       La page montre la file et a Marche / Arrêter. 3 = idem avec les étoiles
                       (ignorées pendant la phase de test).
4 Photos des pièces    Pour régler la conformité, guidé : 1 = les 4 pièces conformes sur les 9 cases,
                       2 = les défauts (plus grandes, plus petites, autres couleurs) sur les 9 cases,
                       3 = plusieurs pièces en même temps, 4 = annotation des scènes.
5 Tester un modèle     Essais notés (taux de réussite avec intervalle de confiance), correction au leader
                       (DAgger), bilan, revoir un essai, photo de la cellule vide (essais v2).
6 Données              Envoyer un jeu de données sur Hugging Face, commandes d'entraînement.
7 Plus                 Téléopération, caméras, installer ce PC,
                       réglages avancés.
                       (Les outils d'analyse et de données que lance Claude : docs/outils.md.)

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


LEADER_STEP = ["motors", "--id", DEFAULT_LEADER_ID, "--leader"]
PREPARE_STEPS = [
    ["motors", "--id", DEFAULT_FOLLOWER_ID],
    LEADER_STEP,
    ["check", "--id", DEFAULT_FOLLOWER_ID],
    ["cameras", "--align"],
]


def _prepare_session(input_fn, run_command) -> None:
    # The leader arm is only for recording and teleoperation: the automatic mode does not need it (often unplugged).
    with_leader = input_fn("Bras leader branché (enregistrement, téléopération) ? (o/N) : ").strip().lower() == "o"
    steps = [step for step in PREPARE_STEPS if with_leader or step is not LEADER_STEP]
    print("\nPréparation : moteurs du follower, " + ("moteurs du leader, " if with_leader else "") + "garde-fou, recalage des caméras.")
    for argv in steps:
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


def _auto_menu(input_fn, run_command) -> None:
    choice = _ask(input_fn, "Mode automatique", [
        "Photo de la cellule vide (tapis sans pièce, bras au repos ; à refaire si une caméra a bougé)",
        "Lancer le mode automatique (page avec la file d'attente, Marche / Arrêter)",
        "Lancer en traitant aussi les étoiles (ignorées pendant la phase de test)",
    ])
    if choice == "1":
        _run(run_command, ["vide"])
    elif choice == "2":
        _run(run_command, ["auto", *ARMS])
    elif choice == "3":
        _run(run_command, ["auto", *ARMS, "--etoiles"])


def _photos_menu(input_fn, run_command) -> None:
    choice = _ask(input_fn, "Photos des pièces (guidé : ESPACE = photo, n = passer la case, s = passer la série)", [
        "Pièces CONFORMES : les 4 pièces, chacune sur les 9 cases",
        "Pièces NON CONFORMES : plus grandes, plus petites, autres couleurs, sur les 9 cases (série passable)",
        "PLUSIEURS pièces en même temps (scènes, ESPACE = photo, q = quitter)",
        "Annoter les scènes (rectangles)",
    ])
    if choice == "1":
        _run(run_command, ["photo", "--guide", "conformes"])
    elif choice == "2":
        _run(run_command, ["photo", "--guide", "defauts"])
    elif choice == "3":
        _run(run_command, ["photo", "--scene"])
    elif choice == "4":
        _run(run_command, ["annotate"])


def _model_menu(input_fn, run_command) -> None:
    choice = _ask(input_fn, "Tester un modèle", [
        "Essais sur le bras (notés réussi / raté) ou correction au leader",
        "Bilan des essais (taux de réussite et intervalle de confiance)",
        "Revoir un essai gardé dans Rerun (ce que le modèle a prévu, bloc par bloc)",
        "Photo de la cellule vide (avant les essais v2, sans pièce sur le tapis ; aussi en 3 → 1)",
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


def _data_menu(input_fn, run_command) -> None:
    _pick(input_fn, run_command, "Données et entraînement", [
        ("Envoyer un jeu de données sur Hugging Face (garder la copie locale : répondre N)", ["push"]),
        ("Commandes d'entraînement (Runpod ou serveur de l'école)", ["train-commands"]),
    ])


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


def _advanced_menu(input_fn, run_command) -> None:
    _pick(input_fn, run_command, "Réglages avancés", [
        ("Détecter et mémoriser les ports (débrancher un bras à la fois)", ["ports", *ARMS]),
        ("Chaîne des moteurs du follower (les 6 répondent ?)", ["motors", "--id", DEFAULT_FOLLOWER_ID]),
        ("Chaîne des moteurs du leader", ["motors", "--id", DEFAULT_LEADER_ID, "--leader"]),
        ("Garde-fou du follower (petit mouvement de chaque articulation)", ["check", "--id", DEFAULT_FOLLOWER_ID]),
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
        "Installer ce PC (première fois)",
        "Réglages avancés (ports, moteurs, IDs, calibration, mise à jour)",
    ])
    if choice == "1":
        _run(run_command, ["manual", *ARMS])
    elif choice == "2":
        _cameras_menu(input_fn, run_command)
    elif choice == "3":
        _run(run_command, ["install"])
    elif choice == "4":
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
            "  3. Mode automatique (cellule vide, file d'attente, Marche / Arrêter)\n"
            "  4. Photos des pièces (conformes, non conformes, plusieurs pièces)\n"
            "  5. Tester un modèle (essais notés, bilan)\n"
            "  6. Données (envoyer sur Hugging Face, entraînement)\n"
            "  7. Plus (téléopération, caméras, réglages)\n"
            "  h. Aide   q. Quitter"
        )
        choice = input_fn("> ").strip().lower()
        if choice in ("q", ""):
            return
        if choice == "h":
            print(HELP_TEXT)
        elif choice == "1":
            _prepare_session(input_fn, run_command)
        elif choice == "2":
            _record_menu(input_fn, run_command, count)
        elif choice == "3":
            _auto_menu(input_fn, run_command)
        elif choice == "4":
            _photos_menu(input_fn, run_command)
        elif choice == "5":
            _model_menu(input_fn, run_command)
        elif choice == "6":
            _data_menu(input_fn, run_command)
        elif choice == "7":
            _more_menu(input_fn, run_command)
        else:
            print("Choix inconnu. Tapez 'h' pour l'aide.")
