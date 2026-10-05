"""Entry point: `so101 <mode> [options]` (see docs/quickstart.md)."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime

from robot_control import config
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
    port = resolve_port_for_id(config.PORT_REGISTRY_PATH, robot_id)
    if port is None:
        if robot_id in load_known_ports(config.PORT_REGISTRY_PATH):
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
        "Lancez d'abord le garde-fou : menu « Test moteurs » puis 3, ou : so101 check --id <id>"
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
            print(f"--camera '{item}' invalide : format nom=index (ex: globale=2).")
            return {}
        cameras[name] = int(index)
    if not cameras:
        cameras = load_cameras(config.CAMERA_CONFIG_PATH)
    if not cameras:
        print("Aucune caméra configurée. Lancez : so101 cameras --setup")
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

    cameras_parser = subparsers.add_parser("cameras", help="Détecte les caméras (index + image de contrôle)")
    cameras_parser.add_argument("--setup", action="store_true", help="Associer chaque vue à un index et le mémoriser")

    subparsers.add_parser("photo", help="Mode photo : vue des caméras en direct, une touche = une photo par caméra")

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
    rec_parser.add_argument("--task", default="Prendre le triangle et le poser dans la zone d'échange")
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
        help="nom=index, répétable (ex: globale=2). Omis : caméras mémorisées par 'so101 cameras --setup'",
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
        return run_cameras_setup(config.CAMERA_CONFIG_PATH) if args.setup else run_cameras()

    if args.mode == "annotate":
        return run_annotate(config.PHOTOS_DIR / "scene")

    if args.mode == "photo":
        cameras = load_cameras(config.CAMERA_CONFIG_PATH)
        if not cameras:
            print("Caméras pas encore configurées : configuration maintenant.")
            if run_cameras_setup(config.CAMERA_CONFIG_PATH) != 0:
                return 1
            cameras = load_cameras(config.CAMERA_CONFIG_PATH)
        return run_photo(cameras, config.PHOTOS_DIR)

    if args.mode == "visualize":
        return run_visualize(args.name, args.episode)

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
        from robot_control.modes.rec import clean_dataset_name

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
