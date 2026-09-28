"""Real hardware integration.

LeRobot is imported lazily inside these functions (not at module load time)
so the rest of `robot_control` — and its test suite — doesn't require it to
be installed. This code talks to actual motors and has not been exercised
against real hardware; validate it at the lab before trusting it operationally
(see docs/quickstart.md).
"""

from __future__ import annotations

import re
import time
from typing import TYPE_CHECKING

from robot_control.hardware.bus import MotorCalibration
from robot_control.hardware.chain import ExpectedMotor, diagnose_chain

if TYPE_CHECKING:
    from lerobot.robots.so_follower import SO101Follower
    from lerobot.teleoperators.so_leader import SO101Leader


class ArmConnectionError(Exception):
    """A connection failure, already phrased for the operator (in French)."""


def expected_motors(bus) -> list[ExpectedMotor]:
    return [
        ExpectedMotor(name=name, id=motor.id, model=bus.model_number_table[motor.model])
        for name, motor in bus.motors.items()
    ]


def ping_all(bus) -> dict[int, int]:
    """Ping every expected motor ID one by one; returns {id: model_number} for those that answer."""
    found: dict[int, int] = {}
    for motor in bus.motors.values():
        model = bus.ping(motor.id)
        if model is not None:
            found[motor.id] = model
    return found


def connect_or_explain(arm, port: str, calibrate: bool = False, attempts: int = 3, delay_s: float = 0.7, sleep=None):
    """Connect `arm` (follower or leader); on failure raise ArmConnectionError
    with a diagnosis of the chain instead of LeRobot's raw traceback.

    A motor chain that does not answer is retried a few times first: on real
    hardware the first handshake after plugging in or powering on sometimes
    fails and the next one succeeds."""
    sleep = sleep or time.sleep
    try:
        for attempt in range(1, attempts + 1):
            try:
                arm.connect(calibrate=calibrate)
                return arm
            except RuntimeError:
                if attempt == attempts:
                    raise
                try:
                    arm.bus.port_handler.closePort()
                except Exception:
                    pass
                sleep(delay_s)
    except ConnectionError as error:
        raise ArmConnectionError(
            f"Impossible d'ouvrir le port {port}. Vérifiez que le bras est branché en USB, "
            "qu'aucun autre programme n'utilise ce port, et que c'est le bon port "
            "(so101 ports pour le retrouver)."
        ) from error
    except RuntimeError as error:
        try:
            diagnosis = diagnose_chain(expected_motors(arm.bus), ping_all(arm.bus))
        finally:
            try:
                arm.bus.port_handler.closePort()
            except Exception:
                pass

        lines = [f"Connexion au bras impossible sur {port}."]
        if diagnosis.ok:
            lines.append(f"Erreur inattendue : {error}")
        else:
            lines += [f"  - {line}" for line in diagnosis.advice]
            lines.append("Pour voir l'état de chaque moteur : so101 motors --id <id>")
        raise ArmConnectionError("\n".join(lines)) from error


def safe_disconnect(arm) -> list[str]:
    """Cut torque on EVERY motor (one by one, tolerating failures) then close the
    port. LeRobot's own disconnect stops at the first motor that errors, which
    would leave the following motors holding torque. Never raises; returns the
    names of motors that refused."""
    failed: list[str] = []
    for name in arm.bus.motors:
        try:
            arm.bus.write("Torque_Enable", name, 0, num_retry=3)
        except Exception:
            failed.append(name)
    try:
        arm.bus.port_handler.closePort()
    except Exception:
        pass
    return failed


def explain_motor_error(error: Exception) -> str | None:
    """Turn a known low-level motor error into an operator-facing message."""
    text = str(error)
    if "Overload" not in text:
        return None
    match = re.search(r"id_=(\d+)", text)
    which = f"Le moteur ID {match.group(1)}" if match else "Un moteur"
    return (
        f"{which} a déclenché sa protection de surcharge. Causes fréquentes : bras retenu ou bloqué "
        "(butée, objet, câble), mouvement trop brusque, alimentation insuffisante.\n"
        "Débranchez l'alimentation de la carte 5 secondes puis rebranchez-la pour effacer la protection, "
        "vérifiez que rien ne bloque le bras, et relancez. Si le bras est raide, il tient peut-être "
        "encore son couple : coupez l'alimentation."
    )


class LeRobotBus:
    """Adapts a connected LeRobot follower to the ReadWriteBus interface used
    by `modes.check` (see `hardware.bus.MockBus` for the interface tests use)."""

    def __init__(self, robot: "SO101Follower"):
        self._robot = robot

    def read_positions(self) -> dict[str, int]:
        return self._robot.bus.sync_read("Present_Position", normalize=False)

    def write_goal_position(self, motor: str, position: int) -> None:
        self._robot.bus.write("Goal_Position", motor, position, normalize=False)

    def read_calibration(self) -> dict[str, MotorCalibration]:
        return {
            motor: MotorCalibration(
                homing_offset=cal.homing_offset,
                range_min=cal.range_min,
                range_max=cal.range_max,
                id=cal.id,
                drive_mode=cal.drive_mode,
            )
            for motor, cal in self._robot.bus.read_calibration().items()
        }


def connect_follower(port: str, robot_id: str, calibrate: bool = False) -> "SO101Follower":
    """Connect to the SO-101 follower arm. The caller must call
    `robot.disconnect()` when done (or use `with connect_follower(...) as robot:`,
    supported by LeRobot's Robot base class)."""
    from lerobot.robots.so_follower import SO101Follower, SO101FollowerConfig

    robot = SO101Follower(SO101FollowerConfig(port=port, id=robot_id))
    return connect_or_explain(robot, port, calibrate=calibrate)


def connect_leader(port: str, teleop_id: str, calibrate: bool = False) -> "SO101Leader":
    """Connect to the SO-101 leader arm used for `manual` mode teleoperation."""
    from lerobot.teleoperators.so_leader import SO101Leader, SO101LeaderConfig

    leader = SO101Leader(SO101LeaderConfig(port=port, id=teleop_id))
    return connect_or_explain(leader, port, calibrate=calibrate)


def build_arm(port: str, arm_id: str, leader: bool = False):
    """Instantiate a follower or leader WITHOUT connecting, so its motor bus
    can be opened without the handshake (used by `so101 motors`)."""
    if leader:
        from lerobot.teleoperators.so_leader import SO101Leader, SO101LeaderConfig

        return SO101Leader(SO101LeaderConfig(port=port, id=arm_id))

    from lerobot.robots.so_follower import SO101Follower, SO101FollowerConfig

    return SO101Follower(SO101FollowerConfig(port=port, id=arm_id))
