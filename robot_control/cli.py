"""Entry point: `so101 <mode> [options]` (see docs/quickstart.md)."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime

from robot_control import config
from robot_control.modes.calibrate import run_calibrate
from robot_control.modes.check import run_check_command
from robot_control.modes.debug_keyboard import DEFAULT_STEP, run_debug_keyboard
from robot_control.modes.manual import run_manual
from robot_control.modes.run import run_run
from robot_control.safety.preflight import is_check_still_valid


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
        "Lancez d'abord : so101 check --port <port> --id <id>"
    )
    return False


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="so101", description="Launcher de contrôle du bras SO-101")
    subparsers = parser.add_subparsers(dest="mode", required=True)

    check_parser = subparsers.add_parser("check", help="Garde-fou pré-vol")
    check_parser.add_argument("--port", required=True)
    check_parser.add_argument("--id", required=True)

    calibrate_parser = subparsers.add_parser("calibrate", help="Calibration guidée")
    calibrate_parser.add_argument("--port", required=True)
    calibrate_parser.add_argument("--id", required=True)

    manual_parser = subparsers.add_parser("manual", help="Téléopération leader -> follower")
    manual_parser.add_argument("--follower-port", required=True)
    manual_parser.add_argument("--follower-id", required=True)
    manual_parser.add_argument("--leader-port", required=True)
    manual_parser.add_argument("--leader-id", required=True)
    manual_parser.add_argument("--skip-check", action="store_true")

    debug_parser = subparsers.add_parser("debug", help="Contrôle articulation par articulation au clavier")
    debug_parser.add_argument("--port", required=True)
    debug_parser.add_argument("--id", required=True)
    debug_parser.add_argument("--step", type=int, default=DEFAULT_STEP)
    debug_parser.add_argument("--skip-check", action="store_true")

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

    if args.mode == "check":
        passed = run_check_command(args.port, args.id)
        return 0 if passed else 1

    if args.mode == "calibrate":
        run_calibrate(args.port, args.id)
        return 0

    if args.mode == "manual":
        if not _require_recent_check(args.skip_check):
            return 1
        run_manual(args.follower_port, args.follower_id, args.leader_port, args.leader_id)
        return 0

    if args.mode == "debug":
        if not _require_recent_check(args.skip_check):
            return 1
        run_debug_keyboard(args.port, args.id, step=args.step)
        return 0

    if args.mode == "run":
        if not _require_recent_check(args.skip_check):
            return 1
        run_run()
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
