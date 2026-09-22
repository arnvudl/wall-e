"""Motor bus abstraction: a real LeRobot-backed bus and a MockBus for tests."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class MotorCalibration:
    """Mirrors lerobot.motors.motors_bus.MotorCalibration's fields (id, drive_mode
    are carried through for round-tripping the on-disk format but are not used
    by the tolerance comparisons in `modes.check`)."""

    homing_offset: int
    range_min: int
    range_max: int
    id: int | None = None
    drive_mode: int | None = None


class MockBus:
    """In-memory stand-in for a LeRobot MotorsBus, used in tests without hardware."""

    def __init__(
        self,
        initial_positions: dict[str, int],
        calibration: dict[str, MotorCalibration] | None = None,
        write_behavior: Callable[[str, int], int] | None = None,
    ):
        self._positions = dict(initial_positions)
        self._calibration = dict(calibration) if calibration else {}
        self._write_behavior = write_behavior or (lambda motor, commanded: commanded)

    def read_positions(self) -> dict[str, int]:
        return dict(self._positions)

    def write_goal_position(self, motor: str, position: int) -> None:
        self._positions[motor] = self._write_behavior(motor, position)

    def read_calibration(self) -> dict[str, MotorCalibration]:
        return dict(self._calibration)
