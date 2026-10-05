"""The `check` mode: pre-flight safety guard run before manual/debug/run."""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Protocol

from robot_control import config
from robot_control.hardware.bus import MotorCalibration
from robot_control.hardware.session import (
    ArmConnectionError,
    LeRobotBus,
    connect_follower,
    explain_motor_error,
    safe_disconnect,
)
from robot_control.safety.preflight import record_check_passed


class ReadWriteBus(Protocol):
    def read_positions(self) -> dict[str, int]: ...
    def write_goal_position(self, motor: str, position: int) -> None: ...
    def read_calibration(self) -> dict[str, MotorCalibration]: ...


@dataclass(frozen=True)
class CheckFailure:
    motor: str
    detail: str


@dataclass(frozen=True)
class CheckReport:
    failures: list[CheckFailure]

    @property
    def passed(self) -> bool:
        return not self.failures


def check_raw_positions(positions: dict[str, int], resolution: int = 4096) -> list[CheckFailure]:
    """Flag any motor whose raw reading falls outside a single encoder turn.

    A reading outside [0, resolution) means the logical position has drifted
    past a full turn (multi-turn accumulation) instead of reflecting the
    physical joint angle.
    """
    failures: list[CheckFailure] = []
    for motor, position in positions.items():
        if not (0 <= position < resolution):
            failures.append(
                CheckFailure(
                    motor=motor,
                    detail=(
                        f"position brute {position} hors de la plage encodeur "
                        f"[0, {resolution}) — accumulation multi-tours probable"
                    ),
                )
            )
    return failures


def compare_to_reference_calibration(
    live: dict[str, MotorCalibration],
    reference: dict[str, MotorCalibration],
    tolerance: int,
) -> list[CheckFailure]:
    """Flag any motor whose live calibration drifted beyond tolerance from the
    profile recorded by the `calibrate` mode."""
    failures: list[CheckFailure] = []
    for motor, expected in reference.items():
        measured = live.get(motor)
        if measured is None:
            failures.append(CheckFailure(motor=motor, detail="aucune calibration lue pour ce moteur"))
            continue

        fields = ("homing_offset", "range_min", "range_max")
        for field in fields:
            expected_value = getattr(expected, field)
            measured_value = getattr(measured, field)
            if abs(measured_value - expected_value) > tolerance:
                failures.append(
                    CheckFailure(
                        motor=motor,
                        detail=(
                            f"{field} mesuré {measured_value} hors tolérance (±{tolerance}) "
                            f"par rapport au profil enregistré ({expected_value})"
                        ),
                    )
                )
    return failures


def sweep_motor_and_detect_anomalies(
    bus: ReadWriteBus,
    motor: str,
    range_min: int,
    range_max: int,
    step: int = 50,
    jump_tolerance: int = 80,
    settle_time_s: float = 0.3,
    sleep: Callable[[float], None] = time.sleep,
    margin: int = 0,
    load_tolerant: bool = False,
    min_travel: int = 20,
) -> list[CheckFailure]:
    """Drive `motor` from range_min to range_max in small steps, flagging any
    jump (à-coup) or reversal (inversion de sens) observed while it moves, and
    confirming it actually reaches both bounds.

    The recorded bounds are the physical stops, so the sweep stays `margin`
    ticks inside them (pushing a motor against its stop strains the gears),
    and it first ramps gently from the current position to the start of the
    sweep instead of jumping there in one command.

    A real servo takes time to physically reach a goal position, so each step
    waits `settle_time_s` before reading back — without it, the read-back
    would just see the pre-move position and falsely report a jump/inversion.

    With `load_tolerant` (the small default wiggle), a joint that stops short
    of its goal is accepted: a wrist holding the gripper against gravity lags
    ~100 ticks behind with the servo's gentle gains, and a joint fighting
    gravity may barely move toward a goal only 150 ticks away (it follows the
    leader fine, where the gap is much larger). So the wiggle only proves the
    motor is alive and powered: at least `min_travel` ticks of movement.
    """
    low = range_min + margin
    high = range_max - margin

    start = bus.read_positions()[motor]
    direction = 1 if low >= start else -1
    for target in list(range(start + direction * step, low, direction * step)):
        bus.write_goal_position(motor, target)
        sleep(settle_time_s)

    waypoints = list(range(low, high, step)) + [high]

    failures: list[CheckFailure] = []
    previous_position: int | None = None
    seen: list[int] = []
    for target in waypoints:
        bus.write_goal_position(motor, target)
        sleep(settle_time_s)
        position = bus.read_positions()[motor]
        seen.append(position)

        if previous_position is not None and position < previous_position - jump_tolerance:
            failures.append(
                CheckFailure(
                    motor=motor,
                    detail=(
                        f"inversion de sens détectée: la position a reculé de "
                        f"{previous_position} à {position} alors que la commande avançait"
                    ),
                )
            )

        if not load_tolerant and abs(position - target) > jump_tolerance:
            failures.append(
                CheckFailure(
                    motor=motor,
                    detail=(
                        f"à-coup détecté: commande {target}, position lue {position} "
                        f"(écart > {jump_tolerance})"
                    ),
                )
            )

        previous_position = position

    if load_tolerant:
        # Near a calibrated stop the wiggle window is clipped short, so only ask
        # for half of what was actually commanded (start -> far end of the window).
        seen.append(start)
        commanded = max(high, start) - min(low, start)
        required = min(min_travel, commanded // 2)
        if seen and max(seen) - min(seen) < required:
            failures.append(
                CheckFailure(
                    motor=motor,
                    detail=f"ne bouge pas: déplacement {max(seen) - min(seen)} ticks (< {required}) sur la commande",
                )
            )
        return failures

    if previous_position is not None and abs(previous_position - high) > jump_tolerance:
        failures.append(
            CheckFailure(
                motor=motor,
                detail=(
                    f"n'a pas atteint la borne attendue {high} "
                    f"(position finale {previous_position})"
                ),
            )
        )

    return failures


def run_check(
    bus: ReadWriteBus,
    reference_calibration: dict[str, MotorCalibration],
    tolerance: int = 20,
    step: int = 50,
    jump_tolerance: int = 80,
    resolution: int = 4096,
    settle_time_s: float = 0.3,
    sleep: Callable[[float], None] = time.sleep,
    margin: int = 0,
    amplitude: int | None = None,
) -> CheckReport:
    """Run the full pre-flight guard: raw position sanity, a sweep of every
    joint's known range, and a comparison against the recorded calibration."""
    failures: list[CheckFailure] = []

    start_positions = bus.read_positions()
    failures += check_raw_positions(start_positions, resolution=resolution)

    for motor, calibration in reference_calibration.items():
        range_min, range_max = calibration.range_min, calibration.range_max
        if amplitude is not None and motor in start_positions:
            # Joints are coupled (e.g. lowering the shoulder with the elbow
            # folded drives the arm into itself), so by default each joint only
            # wiggles a little around where the arm currently rests.
            current = start_positions[motor]
            range_min = max(range_min, current - amplitude - margin)
            range_max = min(range_max, current + amplitude + margin)
        failures += sweep_motor_and_detect_anomalies(
            bus,
            motor=motor,
            range_min=range_min,
            range_max=range_max,
            step=step,
            jump_tolerance=jump_tolerance,
            settle_time_s=settle_time_s,
            sleep=sleep,
            margin=margin,
            load_tolerant=amplitude is not None,
        )

    failures += compare_to_reference_calibration(
        bus.read_calibration(), reference_calibration, tolerance=tolerance
    )

    return CheckReport(failures=failures)


def run_check_command(
    port: str, robot_id: str, check_config: config.CheckConfig | None = None, full: bool = False
) -> bool:
    """CLI entry point for `so101 check`: connects, runs the guard, prints a
    French report, and records a pass so `manual`/`debug`/`run` can proceed.

    Returns True if the check passed.
    """
    check_config = check_config or config.CheckConfig()

    robot = connect_follower(port, robot_id, calibrate=False)
    try:
        reference_calibration = robot.calibration
        if not reference_calibration:
            print(
                "Aucun profil de calibration trouvé pour "
                f"'{robot_id}' ({robot.calibration_fpath}). "
                "Lancez d'abord : so101 calibrate --port <port> --id <id>"
            )
            return False

        for motor in robot.bus.motors:
            robot.bus.write("Acceleration", motor, check_config.acceleration)

        report = run_check(
            LeRobotBus(robot),
            reference_calibration=reference_calibration,
            tolerance=check_config.tolerance_ticks,
            step=check_config.sweep_step,
            jump_tolerance=check_config.jump_tolerance_ticks,
            resolution=check_config.encoder_resolution,
            settle_time_s=check_config.settle_time_s,
            margin=check_config.sweep_margin_ticks,
            amplitude=None if full else check_config.wiggle_amplitude_ticks,
        )
    except RuntimeError as error:
        explanation = explain_motor_error(error)
        if explanation is None:
            raise
        raise ArmConnectionError(explanation) from error
    finally:
        failed = safe_disconnect(robot)
        if failed:
            print(f"Attention : couple non coupé sur {', '.join(failed)}. Coupez l'alimentation de la carte.")

    if report.passed:
        print("Garde-fou : OK — tous les moteurs sont dans les tolérances attendues.")
        record_check_passed(config.PREFLIGHT_STATE_PATH, now=datetime.now())
        return True

    print("Garde-fou : ÉCHEC — lancement bloqué. Détails :")
    for failure in report.failures:
        print(f"  - [{failure.motor}] {failure.detail}")
    return False
