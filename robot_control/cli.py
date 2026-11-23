"""Entry point: `so101 <mode> [options]` (see docs/v1.md)."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

from robot_control import config
from robot_control.modes.async_inference import validate_noise_scale
from robot_control.auto.noise import DEFAULT_AUTO_NOISE, NoiseProfile
from robot_control.hardware.port_registry import load_known_ports, resolve_port_for_id
from robot_control.hardware.session import ArmConnectionError
from robot_control.modes.calibrate import run_calibrate, run_calibrate_leader
from robot_control.modes.check import run_check_command
from robot_control.modes.debug_keyboard import DEFAULT_STEP, run_debug_keyboard
from robot_control.modes.manual import run_manual
from robot_control.modes.motors import run_motors
from robot_control.modes.ports import run_ports
from robot_control.hardware.camera_store import load_cameras
from robot_control.hardware.cameras import lerobot_backend_name
from robot_control.modes.annotate import run_annotate
from robot_control.modes.photo import run_photo
from robot_control.modes.rec import run_rec_menu
from robot_control.modes.pickplace import dataset_exists, run_pickplace
from robot_control.modes.record import (
    build_record_command,
    run_cameras,
    run_cameras_setup,
    run_record,
    run_visualize,
)
from robot_control.modes.run import run_run
from robot_control.modes.setup import run_setup
from robot_control.safety.confirm import confirm_workspace_clear
from robot_control.safety.preflight import is_check_still_valid


def _resolve_port(explicit_port: str | None, robot_id: str) -> str | None:
    if explicit_port:
        return explicit_port
    registry = config.port_registry_path()
    port = resolve_port_for_id(registry, robot_id)
    if port is None:
        if robot_id in load_known_ports(registry):
            print(
                f"Le bras '{robot_id}' est connu mais n'est pas détecté par Windows : vérifiez que son câble "
                "USB est branché sur le PC et que la carte est alimentée (LED PWR allumée)."
            )
        else:
            print(
                f"Port inconnu pour '{robot_id}'. Lancez d'abord : "
                f"so101 ports --follower-id {robot_id} (ou --leader-id {robot_id})."
            )
    return port


def _require_recent_check(skip_check: bool) -> bool:
    if skip_check:
        print("--skip-check utilisé : garde-fou ignoré (usage avancé uniquement).")
        return True

    check_config = config.CheckConfig()
    if is_check_still_valid(config.PREFLIGHT_STATE_PATH, now=datetime.now(), max_age=check_config.max_age):
        return True

    print(
        "Lancement bloqué : aucun 'check' réussi récent "
        f"(valide {check_config.max_age} après exécution). "
        "Lancez d'abord le garde-fou : menu 4 Plus → 4 « Tester le bras », ou : so101 check --id <id>"
    )
    return False


def _confirm_movement(auto_yes: bool) -> bool:
    if auto_yes:
        return True
    if confirm_workspace_clear():
        return True
    print("Annulé.")
    return False


def _cameras_from_args(items: list[str]) -> dict[str, int]:
    """Cameras from --camera name=index, else the ones saved by `cameras --setup`.
    Prints the reason and returns {} when none can be found."""
    cameras: dict[str, int] = {}
    for item in items:
        name, _, index = item.partition("=")
        if not name or not index.isdigit():
            print(f"--camera '{item}' invalide : format nom=index (ex: dessus=1).")
            return {}
        cameras[name] = int(index)
    if not cameras:
        cameras = load_cameras(config.CAMERA_CONFIG_PATH)
    if not cameras:
        print("Aucune caméra configurée : menu 2 → 4, reconnaître les caméras (ou so101 cameras --auto).")
    return cameras


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="so101", description="Launcher de contrôle du bras SO-101")
    subparsers = parser.add_subparsers(dest="mode")

    ports_parser = subparsers.add_parser("ports", help="Détection des ports (remplace lerobot-find-port)")
    ports_parser.add_argument("--follower-id", required=True)
    ports_parser.add_argument("--leader-id", default=None)

    setup_parser = subparsers.add_parser("setup", help="Flux guidé : ports + calibration des deux bras")
    setup_parser.add_argument("--follower-id", required=True)
    setup_parser.add_argument("--leader-id", required=True)

    motors_parser = subparsers.add_parser(
        "motors", help="Diagnostic de la chaîne moteur par moteur, et configuration des IDs (--setup)"
    )
    motors_parser.add_argument("--port", default=None, help="Omis : résolu depuis 'so101 ports'")
    motors_parser.add_argument("--id", required=True)
    motors_parser.add_argument("--leader", action="store_true", help="Cibler le bras leader (par défaut : follower)")
    motors_parser.add_argument("--setup", action="store_true", help="Configurer les IDs un moteur à la fois")
    motors_parser.add_argument("--motor", default=None, help="Avec --setup : ne configurer que ce moteur (ex: gripper)")

    check_parser = subparsers.add_parser("check", help="Garde-fou pré-vol")
    check_parser.add_argument("--port", default=None, help="Omis : résolu depuis 'so101 ports'")
    check_parser.add_argument("--id", required=True)
    check_parser.add_argument("--yes", action="store_true", help="Ignore la confirmation de sécurité")
    check_parser.add_argument(
        "--full", action="store_true",
        help="Balayage sur toute la plage de chaque articulation (bras d'abord placé en pose dépliée)",
    )

    calibrate_parser = subparsers.add_parser("calibrate", help="Calibration guidée")
    calibrate_parser.add_argument("--port", default=None, help="Omis : résolu depuis 'so101 ports'")
    calibrate_parser.add_argument("--id", required=True)
    calibrate_parser.add_argument("--leader", action="store_true", help="Calibrer le bras leader (par défaut : follower)")

    manual_parser = subparsers.add_parser("manual", help="Téléopération leader -> follower")
    manual_parser.add_argument("--follower-port", default=None, help="Omis : résolu depuis 'so101 ports'")
    manual_parser.add_argument("--follower-id", required=True)
    manual_parser.add_argument("--leader-port", default=None, help="Omis : résolu depuis 'so101 ports'")
    manual_parser.add_argument("--leader-id", required=True)
    manual_parser.add_argument("--skip-check", action="store_true")
    manual_parser.add_argument("--yes", action="store_true", help="Ignore la confirmation de sécurité")

    debug_parser = subparsers.add_parser("debug", help="Contrôle articulation par articulation au clavier")
    debug_parser.add_argument("--port", default=None, help="Omis : résolu depuis 'so101 ports'")
    debug_parser.add_argument("--id", required=True)
    debug_parser.add_argument("--step", type=int, default=DEFAULT_STEP)
    debug_parser.add_argument("--skip-check", action="store_true")
    debug_parser.add_argument("--yes", action="store_true", help="Ignore la confirmation de sécurité")

    cameras_parser = subparsers.add_parser("cameras", help="Caméras : détection, reconnaissance, recalage, références")
    cameras_parser.add_argument("--setup", action="store_true", help="Associer chaque vue à un index à la main")
    cameras_parser.add_argument("--auto", action="store_true", help="Reconnaître les vues en les comparant aux références")
    cameras_parser.add_argument("--align", action="store_true", help="Recaler les caméras en direct sur les références")
    cameras_parser.add_argument("--references-from", default=None, help="Références = 1re image de cet enregistrement")
    cameras_parser.add_argument("--episode", type=int, default=0, help="Avec --references-from : numéro d'épisode")
    cameras_parser.add_argument("--capture-references", action="store_true", help="Références = caméras actuelles")

    photo_parser = subparsers.add_parser("photo", help="Mode photo : vue des caméras en direct, une touche = une photo par caméra")
    photo_parser.add_argument("--guide", choices=["etoile", "conformes", "defauts"], default=None,
                              help="Photos guidées sur les 9 cases : les 4 pièces conformes, ou les défauts (plus grand, plus petit, autre couleur)")
    photo_parser.add_argument("--scene", action="store_true", help="Démarrer en mode scène (plusieurs pièces à la fois)")
    photo_parser.add_argument("--state", default="conforme",
                              help="État de départ : conforme, plus_petit, plus_grand, autre_couleur, bord_plus_long, bord_plus_court")

    subparsers.add_parser("install", help="Installer ce PC : calibrations du dépôt, ports, caméras, moteurs")
    subparsers.add_parser("prepare", help="Préparer les données pour l'entraînement (fusion, consignes, jeu de test)")
    subparsers.add_parser("train-commands", help="Générer les commandes d'entraînement (Runpod / serveur de l'école)")
    diagnose_parser = subparsers.add_parser(
        "diagnose-training", help="Lire le journal d'un entraînement : meilleure étape, sur-apprentissage, plateau"
    )
    diagnose_parser.add_argument("log", help="Fichier train_<modèle>.log copié depuis le pod ou le serveur")
    diagnose_parser.add_argument("--steps", type=int, default=None, help="Nombre total d'étapes (pour nommer la sauvegarde à tester)")
    diagnose_parser.add_argument("--save-every", type=int, default=None, help="Une sauvegarde toutes les N étapes (save_freq)")
    test_model_parser = subparsers.add_parser("test-model", help="Tester un modèle sur le bras (essais notés ou correction DAgger)")
    test_model_parser.add_argument("--follower-id", required=True)
    test_model_parser.add_argument("--leader-id", required=True)
    test_model_parser.add_argument("--skip-check", action="store_true")
    test_model_parser.add_argument("--yes", action="store_true", help="Ignore la confirmation de sécurité")
    subparsers.add_parser("results", help="Bilan des essais notés (taux de réussite, intervalle de confiance)")
    sim_parser = subparsers.add_parser("sim", help="Atelier virtuel MuJoCo : mouvements, caméras simulées et modèles (sans matériel)")
    sim_parser.add_argument("--install", action="store_true", help="Télécharger le modèle 3D public à sa révision fixe")
    sim_parser.add_argument("--headless", action="store_true", help="Vérifier la simulation et écrire quatre images, sans interface")
    sim_parser.add_argument("--frames", type=int, default=60, help="Nombre d’images du test sans interface")
    sim_parser.add_argument("--physics", action="store_true", help="Avec --headless : simuler aussi la réponse mécanique")
    sim_parser.add_argument("--port", type=int, default=8765, help="Port du tableau de bord local")
    sim_parser.add_argument("--no-browser", action="store_true", help="Ne pas ouvrir le navigateur automatiquement")
    from pathlib import Path

    sim_parser.add_argument("--clips", type=Path, default=None, help="Banque de mouvements .npz à afficher")
    sim_parser.add_argument("--bank", type=Path, default=None, help="Banque d’observations réelles à utiliser")
    sim_parser.add_argument("--import-dataset", type=Path, default=None, help="Construire la banque depuis un enregistrement local (copie, jamais modifié)")
    sim_parser.add_argument("--benchmark", default=None, metavar="MODELE", help="Comparer un modèle sur toutes les observations réelles")
    sim_parser.add_argument("--output", type=Path, default=None, help="Dossier des résultats du test")
    subparsers.add_parser("update", help="Mettre à jour le programme (git pull)")

    subparsers.add_parser("annotate", help="Annoter les photos de scène (rectangles + forme)")

    calibrations_parser = subparsers.add_parser(
        "calibrations", help="Installe sur ce PC les calibrations des bras versionnées dans le dépôt"
    )
    calibrations_parser.add_argument("--force", action="store_true", help="Remplace un fichier différent (copie .bak gardée)")

    subparsers.add_parser("push", help="Envoie un enregistrement sur Hugging Face (privé), vérifie, libère la place")

    rec_parser = subparsers.add_parser("rec", help="Enregistrement simple : 1 enregistrer un épisode, 2 stopper, 3 quitter")
    rec_parser.add_argument("--follower-id", required=True)
    rec_parser.add_argument("--leader-id", required=True)
    rec_parser.add_argument("--name", default="triangle_good", help="Nom du jeu de données")
    rec_parser.add_argument("--task", default=None, help="Consigne (en anglais). Omis : proposée d'après le nom")
    rec_parser.add_argument("--no-display", action="store_true", help="Sans la fenêtre Rerun des caméras")
    rec_parser.add_argument("--skip-check", action="store_true")
    rec_parser.add_argument("--yes", action="store_true", help="Ignore la confirmation de sécurité")

    pickplace_parser = subparsers.add_parser("pickplace", help="Session guidée d'enregistrement du pick and place")
    pickplace_parser.add_argument("--follower-id", required=True)
    pickplace_parser.add_argument("--leader-id", required=True)
    pickplace_parser.add_argument("--name", default="triangle_good", help="Nom du jeu de données")
    pickplace_parser.add_argument("--task", default="Prendre le triangle et le poser dans la zone d'échange")
    pickplace_parser.add_argument("--positions", type=int, default=5)
    pickplace_parser.add_argument("--episodes", type=int, default=10, help="Épisodes par position")
    pickplace_parser.add_argument("--skip-check", action="store_true")
    pickplace_parser.add_argument("--yes", action="store_true", help="Ignore la confirmation de sécurité")

    record_parser = subparsers.add_parser("record", help="Enregistre des démonstrations (caméras + bras)")
    record_parser.add_argument("--follower-id", required=True)
    record_parser.add_argument("--leader-id", required=True)
    record_parser.add_argument(
        "--camera", action="append", default=[],
        help="nom=index, répétable (ex: dessus=1). Omis : caméras mémorisées par 'so101 cameras --setup'",
    )
    record_parser.add_argument("--name", default="triangle_good", help="Nom du jeu de données")
    record_parser.add_argument("--task", default="Prendre le triangle et le poser dans la zone d'échange")
    record_parser.add_argument("--episodes", type=int, default=10)
    record_parser.add_argument("--resume", action="store_true", help="Ajouter à un jeu de données existant")
    record_parser.add_argument("--skip-check", action="store_true")
    record_parser.add_argument("--yes", action="store_true", help="Ignore la confirmation de sécurité")

    visualize_parser = subparsers.add_parser("visualize", help="Relit un épisode enregistré")
    visualize_parser.add_argument("--name", default="triangle_good")
    visualize_parser.add_argument("--episode", type=int, default=0)

    rerun_parser = subparsers.add_parser("rerun", help="Revoir dans Rerun : un épisode en 3D, la qualité de tous, un essai du modèle")
    rerun_sub = rerun_parser.add_subparsers(dest="rerun_mode", required=True)
    rerun_episode = rerun_sub.add_parser("episode", help="Un épisode : bras en 3D dans la cellule, caméras en place, courbes")
    rerun_episode.add_argument("dataset", help="ex. STAR_V2")
    rerun_episode.add_argument("episode", type=int)
    rerun_episode.add_argument("--jumeau", action="store_true", help="le jumeau MuJoCo rejoue les mêmes ordres, à côté")
    rerun_episode.add_argument("--images-jumeau", type=int, default=0, metavar="N",
                               help="images du jumeau toutes les N images (lent : environ 1 s par image ; 6 = 5 par seconde)")
    rerun_episode.add_argument("--une-image-sur", type=int, default=1, metavar="N", help="alléger : une image des caméras sur N")
    rerun_quality = rerun_sub.add_parser("qualite", help="Contrôle de tous les épisodes, et catalogue Rerun")
    rerun_quality.add_argument("datasets", nargs="*", help="par défaut : tous les jeux _V2 de ce PC")
    rerun_quality.add_argument("--catalogue", action="store_true", help="ouvrir tous les épisodes dans le catalogue Rerun")
    rerun_quality.add_argument("--images", type=int, default=0, metavar="N",
                               help="mettre les images des caméras dans les fichiers du catalogue (une sur N)")
    rerun_open = rerun_sub.add_parser("ouvrir", help="Ouvrir un fichier Rerun (par défaut le dernier essai du modèle)")
    rerun_open.add_argument("path", nargs="?")

    remove_parser = subparsers.add_parser("retirer", help="Retirer des épisodes ratés d'un enregistrement (l'ancien va à la corbeille)")
    remove_parser.add_argument("dataset", help="ex. POUBELLE_V2")
    remove_parser.add_argument("episodes", type=int, nargs="+")
    remove_parser.add_argument("--yes", action="store_true", help="sans confirmation")
    auto_parser = subparsers.add_parser("auto", help="Mode automatique : la file d'attente des pièces, le robot les prend (page de suivi)")
    auto_parser.add_argument("--follower-id", default="mon_bras_follower")
    auto_parser.add_argument("--leader-id", default="mon_bras_leader")
    auto_parser.add_argument("--model", default=None, help="modèle SmolVLA v2 (défaut : smolvla_formes_v2_cible_reg_step2000)")
    auto_parser.add_argument("--jumeau", action="store_true", help="dans le jumeau numérique, sans le bras")
    auto_parser.add_argument("--pieces", default=None, help='jumeau : "circle:0.12:-0.15 star:0.06:-0.22" (forme:x:y en mètres)')
    auto_parser.add_argument("--inference", choices=["sync", "async"], default="async",
                             help="inférence des paquets : asynchrone (défaut, le bras n'attend pas le modèle) ou synchrone")
    auto_parser.add_argument("--noise-scale", type=validate_noise_scale, default=DEFAULT_AUTO_NOISE,
                             help="facteur de bruit du modèle entre 0 et 1 : 0.55 par défaut ; 1 = habituel (réel et jumeau)")
    auto_parser.add_argument('--near-noise-scale', type=validate_noise_scale, default=None,
                             help='essai progressif : bruit réduit près de la posture cible, désactivé par défaut')
    auto_parser.add_argument("--port", type=int, default=8765, help="port de la page de suivi")
    auto_parser.add_argument("--sans-page", action="store_true", help="pas de page, seulement le terminal")
    auto_parser.add_argument("--demarrer", action="store_true", help="démarrer tout de suite (sinon : bouton Marche)")
    auto_parser.add_argument("--une-fois", action="store_true", help="s'arrêter quand il n'y a plus de pièce à prendre")
    auto_parser.add_argument("--etoiles", action="store_true", help="(inutile : les étoiles sont traitées par défaut)")
    auto_parser.add_argument("--sans-etoiles", action="store_true", help="laisser les étoiles sur le tapis (ancienne phase de test)")
    auto_parser.add_argument("--tolerance", type=float, default=None, help="tolérance de taille d'une pièce conforme (défaut 0,20)")
    auto_parser.add_argument("--skip-check", action="store_true")
    auto_parser.add_argument("--yes", action="store_true", help="Ignore la confirmation de sécurité")
    subparsers.add_parser("vide", help="Photo de la cellule vide (sans pièce, bras au repos), pour effacer les pièces pendant les essais v2")
    erase_parser = subparsers.add_parser("effacer", help="Copies des enregistrements avec les pièces autres que la cible effacées")
    erase_parser.add_argument("datasets", nargs="*", help="par défaut : les jeux MULTI de ce PC")
    target_parser = subparsers.add_parser("cible", help="v2 : posture cible et coupe après la prise, à partir d'un jeu préparé")
    target_parser.add_argument("name", help="nom du jeu préparé (so101_<nom>_train et _test)")
    target_parser.add_argument("--part", type=float, default=0.25, help="part des épisodes qui reçoivent la posture du traducteur")
    drop_parser = subparsers.add_parser("depose", help="v2 : trajets de dépose par case de la zone d'échange, tirés des démos")
    drop_parser.add_argument("datasets", nargs="*", help="par défaut : tous les jeux _V2 de ce PC (POUBELLE donne le trajet vers la poubelle)")
    drop_parser.add_argument("--grille", type=int, nargs=2, default=[2, 2], metavar=("LIGNES", "COLONNES"))

    run_parser = subparsers.add_parser("run", help="Pipeline complet (stub)")
    run_parser.add_argument("--skip-check", action="store_true")

    return parser


def main(argv: list[str] | None = None) -> int:
    # Windows consoles often default to a legacy codepage that mangles the
    # accented characters in our French messages; force UTF-8 output.
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    args = build_parser().parse_args(argv)
    if args.mode is None:
        from robot_control.menu import run_menu

        run_menu()
        return 0
    try:
        return _dispatch(args)
    except ArmConnectionError as error:
        print(f"\n{error}")
        return 1


def _dispatch(args: argparse.Namespace) -> int:
    if args.mode == "sim":
        from robot_control.modes.simulate import run_simulate

        return run_simulate(args)

    if args.mode == "ports":
        run_ports(follower_id=args.follower_id, leader_id=args.leader_id)
        return 0

    if args.mode == "setup":
        run_setup(follower_id=args.follower_id, leader_id=args.leader_id)
        return 0

    if args.mode == "motors":
        port = _resolve_port(args.port, args.id)
        if port is None:
            return 1
        ok = run_motors(port, args.id, leader=args.leader, setup=args.setup, only_motor=args.motor)
        return 0 if ok else 1

    if args.mode == "check":
        port = _resolve_port(args.port, args.id)
        if port is None:
            return 1
        if args.full:
            input(
                "Balayage COMPLET : placez d'abord le bras en pose dépliée (bras vertical, avant-bras "
                "horizontal, rien qui bloque), puis appuyez sur Entrée..."
            )
        if not _confirm_movement(args.yes):
            return 1
        passed = run_check_command(port, args.id, full=args.full)
        return 0 if passed else 1

    if args.mode == "calibrate":
        port = _resolve_port(args.port, args.id)
        if port is None:
            return 1
        if args.leader:
            run_calibrate_leader(port, args.id)
        else:
            run_calibrate(port, args.id)
        return 0

    if args.mode == "manual":
        follower_port = _resolve_port(args.follower_port, args.follower_id)
        leader_port = _resolve_port(args.leader_port, args.leader_id)
        if follower_port is None or leader_port is None:
            return 1
        if not _require_recent_check(args.skip_check):
            return 1
        if not _confirm_movement(args.yes):
            return 1
        run_manual(follower_port, args.follower_id, leader_port, args.leader_id)
        return 0

    if args.mode == "debug":
        port = _resolve_port(args.port, args.id)
        if port is None:
            return 1
        if not _require_recent_check(args.skip_check):
            return 1
        if not _confirm_movement(args.yes):
            return 1
        run_debug_keyboard(port, args.id, step=args.step)
        return 0

    if args.mode == "cameras":
        from robot_control.modes import camera_check

        if args.auto:
            return camera_check.run_identify(config.CAMERA_CONFIG_PATH, config.CAMERA_REFERENCES_DIR)
        if args.align:
            return camera_check.run_align(config.CAMERA_CONFIG_PATH, config.CAMERA_REFERENCES_DIR)
        if args.references_from:
            from lerobot.utils.constants import HF_LEROBOT_HOME

            from robot_control.modes.record import DATASET_ORG

            root = HF_LEROBOT_HOME / DATASET_ORG / f"so101_{args.references_from}"
            return camera_check.run_references_from_dataset(root, config.CAMERA_REFERENCES_DIR, args.episode)
        if args.capture_references:
            return camera_check.run_capture_references(config.CAMERA_CONFIG_PATH, config.CAMERA_REFERENCES_DIR)
        return run_cameras_setup(config.CAMERA_CONFIG_PATH) if args.setup else run_cameras()

    if args.mode == "install":
        from robot_control.modes.workflows import run_install

        return run_install(lambda arm: resolve_port_for_id(config.port_registry_path(), arm))

    if args.mode == "prepare":
        from lerobot.utils.constants import HF_LEROBOT_HOME

        from robot_control.modes.workflows import run_prepare

        return run_prepare(HF_LEROBOT_HOME)

    if args.mode == "train-commands":
        from lerobot.utils.constants import HF_LEROBOT_HOME

        from robot_control.modes.workflows import run_train_commands

        return run_train_commands(HF_LEROBOT_HOME)

    if args.mode == "diagnose-training":
        from robot_control.modes.diagnose import run_diagnose_training

        return run_diagnose_training(Path(args.log), save_every=args.save_every, total_steps=args.steps)

    if args.mode == "results":
        from robot_control.modes.evaluation import format_summary, summarize

        print(format_summary(summarize(config.PROJECT_ROOT / "robot_control_data" / "evaluations.csv")))
        return 0

    if args.mode == "update":
        import subprocess

        remotes = subprocess.run(["git", "remote"], cwd=config.PROJECT_ROOT, capture_output=True, text=True).stdout.strip()
        if not remotes:
            print("Ce dossier n'est relié à aucun dépôt Git distant (GitHub/GitLab) : rien à mettre à jour.")
            return 1
        return subprocess.call(["git", "pull", "--ff-only"], cwd=config.PROJECT_ROOT)

    if args.mode == "test-model":
        from robot_control.modes.record import run_lerobot
        from robot_control.modes.workflows import run_test_model

        follower_port = _resolve_port(None, args.follower_id)
        if follower_port is None:
            return 1
        leader_port = resolve_port_for_id(config.port_registry_path(), args.leader_id)
        cameras = _cameras_from_args([])
        if not cameras:
            return 1
        if not _require_recent_check(args.skip_check):
            return 1
        if not _confirm_movement(args.yes):
            return 1
        return run_test_model(
            follower_port, args.follower_id, leader_port, args.leader_id, cameras, lerobot_backend_name(), run_lerobot,
        )

    if args.mode == "annotate":
        return run_annotate(config.PHOTOS_DIR / "scene")

    if args.mode == "photo":
        cameras = load_cameras(config.CAMERA_CONFIG_PATH)
        if not cameras:
            print("Caméras pas encore configurées : configuration maintenant.")
            if run_cameras_setup(config.CAMERA_CONFIG_PATH) != 0:
                return 1
            cameras = load_cameras(config.CAMERA_CONFIG_PATH)
        if args.guide:
            from robot_control.modes.photo_guided import SETS, run_guided
            from robot_control.rerun_view.cell import load_cameras as calibrated_cameras

            return run_guided(cameras, config.PHOTOS_DIR, SETS[args.guide], top_camera=calibrated_cameras().get("dessus"))
        return run_photo(cameras, config.PHOTOS_DIR, initial_state=args.state, scene_mode=args.scene)

    if args.mode == "visualize":
        return run_visualize(args.name, args.episode)

    if args.mode == "retirer":
        from robot_control.rerun_view.episode import dataset_root
        from robot_control.target.dataset_edit import remove_episodes

        root = dataset_root(args.dataset)
        if not root.is_dir():
            print(f"Introuvable : {root}")
            return 1
        print(f"{args.dataset} : retirer les épisodes {', '.join(map(str, args.episodes))}. Les suivants seront renumérotés ; "
              "l'enregistrement actuel ira à la corbeille.")
        if not args.yes and input("Confirmer ? (o/N) : ").strip().lower() != "o":
            print("Annulé.")
            return 0
        try:
            kept = remove_episodes(root, args.episodes)
        except (KeyError, RuntimeError, FileExistsError) as error:
            print(error)
            return 1
        print(f"Fait : {kept} épisodes gardés. On peut continuer à enregistrer sous le même nom.")
        return 0

    if args.mode == "auto":
        NoiseProfile(args.noise_scale, args.near_noise_scale)
        from robot_control.modes import auto_mode
        from robot_control.auto.real import DEFAULT_MODEL

        if args.jumeau:
            return auto_mode.run_auto_twin(args.model or "Wall-E-Romo/smolvla_formes_v2_cible",
                                           args.pieces or auto_mode.DEFAULT_TWIN_PIECES, args.inference, args.port,
                                           not args.sans_page, args.demarrer, noise_scale=args.noise_scale, near_noise_scale=args.near_noise_scale)
        follower_port = _resolve_port(None, args.follower_id)
        if follower_port is None:
            return 1
        cameras = _cameras_from_args([])
        if not cameras:
            return 1
        # No 30-minute check gate for the cell (decided 23 Nov): motor and gripper tests are in menu Plus → 4.
        # The movement confirmation below stays.
        if not _confirm_movement(args.yes):
            return 1
        return auto_mode.run_auto_real(follower_port, args.follower_id, cameras, lerobot_backend_name(), args.model or DEFAULT_MODEL,
                                       args.port, not args.sans_page, args.demarrer, args.une_fois, args.tolerance, args.inference,
                                       noise_scale=args.noise_scale, near_noise_scale=args.near_noise_scale,
                                       with_stars=not args.sans_etoiles)

    if args.mode == "vide":
        from robot_control.hardware.camera_store import load_cameras as configured_cameras
        from robot_control.target.live_scene import capture_empty_cells

        cameras = configured_cameras(config.CAMERA_CONFIG_PATH)
        if not cameras:
            print("Caméras pas encore configurées (menu 2 → 4).")
            return 1
        input("Retirez toutes les pièces du tapis, bras au repos, caméras à leur place pour la séance. Entrée...")
        for name, path in capture_empty_cells(cameras).items():
            print(f"  {name} : {path}")
        print("Cellule vide gardée. Ne bougez plus les caméras pendant les essais.")
        return 0

    if args.mode == "effacer":
        from lerobot.utils.constants import HF_LEROBOT_HOME

        from robot_control.modes.rerun_tools import local_datasets
        from robot_control.modes.target_prep import run_erase

        datasets = args.datasets or [d for d in local_datasets() if d.startswith("MULTI") and not d.endswith("_EFFACE")]
        return run_erase(datasets, HF_LEROBOT_HOME)

    if args.mode == "cible":
        from lerobot.utils.constants import HF_LEROBOT_HOME

        from robot_control.modes.target_prep import run_target

        return run_target(args.name, HF_LEROBOT_HOME, share=args.part)

    if args.mode == "depose":
        from robot_control.modes.rerun_tools import local_datasets
        from robot_control.modes.target_prep import run_drops

        datasets = args.datasets or [d for d in local_datasets() if not d.endswith("_EFFACE")]
        return run_drops(datasets, *args.grille)

    if args.mode == "rerun":
        from robot_control.modes import rerun_tools

        if args.rerun_mode == "episode":
            return rerun_tools.run_episode(args.dataset, args.episode, twin=args.jumeau,
                                           twin_pictures_every=args.images_jumeau, every=args.une_image_sur)
        if args.rerun_mode == "qualite":
            return rerun_tools.run_quality(args.datasets, pictures_every=args.images, serve=args.catalogue)
        return rerun_tools.run_open(args.path)

    if args.mode == "record":
        follower_port = _resolve_port(None, args.follower_id)
        leader_port = _resolve_port(None, args.leader_id)
        if follower_port is None or leader_port is None:
            return 1
        cameras = _cameras_from_args(args.camera)
        if not cameras:
            return 1
        if not _require_recent_check(args.skip_check):
            return 1
        if not _confirm_movement(args.yes):
            return 1
        command = build_record_command(
            follower_port, leader_port, args.follower_id, args.leader_id,
            cameras, args.name, args.task, args.episodes, resume=args.resume,
                camera_backend=lerobot_backend_name(),
        )
        return run_record(command)

    if args.mode == "calibrations":
        from lerobot.utils.constants import HF_LEROBOT_CALIBRATION

        from robot_control.hardware.calibration_sync import install_calibrations

        results = install_calibrations(config.CALIBRATION_REPO_DIR, HF_LEROBOT_CALIBRATION, force=args.force)
        for name, status in results:
            print(f"  {name:<50} {status}")
        if any(status == "différent, conservé" for _, status in results):
            print(
                "Un fichier différent existe déjà sur ce PC : il a été gardé. Si ce PC doit piloter les bras "
                "avec les modèles entraînés, relancez avec --force (l'ancien est sauvegardé en .bak)."
            )
        return 0

    if args.mode == "push":
        from lerobot.utils.constants import HF_LEROBOT_HOME

        from robot_control.modes.push import LeRobotHub, run_push

        return run_push(HF_LEROBOT_HOME, config.HF_ORG, LeRobotHub())

    if args.mode == "rec":
        from robot_control.hardware.recorder import LeRobotRecorder
        from robot_control.modes.prepare import suggest_instruction
        from robot_control.modes.rec import clean_dataset_name

        args.task = args.task or suggest_instruction(args.name)

        if clean_dataset_name(args.name) != args.name:
            print(f"Nom '{args.name}' invalide (lettres, chiffres, _ et - uniquement). Par exemple : {clean_dataset_name(args.name) or 'hexagone_v2'}")
            return 1

        follower_port = _resolve_port(None, args.follower_id)
        leader_port = _resolve_port(None, args.leader_id)
        if follower_port is None or leader_port is None:
            return 1
        cameras = _cameras_from_args([])
        if not cameras:
            return 1
        if not _require_recent_check(args.skip_check):
            return 1
        if not _confirm_movement(args.yes):
            return 1
        recorder = LeRobotRecorder(
            follower_port, args.follower_id, leader_port, args.leader_id, cameras, args.name, args.task,
            display=not args.no_display, camera_backend=lerobot_backend_name(),
        )
        print("Connexion des bras et des caméras (environ dix secondes)...")
        try:
            recorder.open()
            if not recorder.fast_encoding:
                print("Jeu de données existant encodé en AV1 : on garde ce format (sauvegarde ~15 s par épisode).")
            if recorder.resumed:
                print(f"Jeu de données '{args.name}' existant : les épisodes s'ajoutent à la suite ({recorder.episode_count} déjà).")
            print(
                "Le follower copie le leader dès maintenant. Dans le menu : 1 lance un épisode, "
                "puis 2 (pendant l'épisode) le stoppe et le sauvegarde, d l'annule, 3 quitte."
            )
            run_rec_menu(recorder)
        finally:
            print("Sauvegarde et déconnexion...")
            recorder.close()
        return 0

    if args.mode == "pickplace":
        follower_port = _resolve_port(None, args.follower_id)
        leader_port = _resolve_port(None, args.leader_id)
        if follower_port is None or leader_port is None:
            return 1
        cameras = _cameras_from_args([])
        if not cameras:
            return 1
        if not _require_recent_check(args.skip_check):
            return 1
        if not _confirm_movement(args.yes):
            return 1

        def record_series(episodes: int, resume: bool) -> int:
            return run_record(build_record_command(
                follower_port, leader_port, args.follower_id, args.leader_id,
                cameras, args.name, args.task, episodes, resume=resume,
                camera_backend=lerobot_backend_name(),
            ))

        return run_pickplace(
            record_series,
            lambda: dataset_exists(args.name),
            config.JOURNAL_PATH,
            positions=args.positions,
            episodes_per_position=args.episodes,
        )

    if args.mode == "run":
        if not _require_recent_check(args.skip_check):
            return 1
        run_run()
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
