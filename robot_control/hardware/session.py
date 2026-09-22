"""Real hardware integration.

LeRobot is imported lazily inside these functions (not at module load time)
so the rest of `robot_control` — and its test suite — doesn't require it to
be installed. This code talks to actual motors and has not been exercised
against real hardware; validate it at the lab before trusting it operationally
(see docs/quickstart.md).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from robot_control.hardware.bus import MotorCalibration

if TYPE_CHECKING:
    from lerobot.robots.so_follower import SO101Follower
    from lerobot.teleoperators.so_leader import SO101Leader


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
    robot.connect(calibrate=calibrate)
    return robot


def connect_leader(port: str, teleop_id: str) -> "SO101Leader":
    """Connect to the SO-101 leader arm used for `manual` mode teleoperation."""
    from lerobot.teleoperators.so_leader import SO101Leader, SO101LeaderConfig

    leader = SO101Leader(SO101LeaderConfig(port=port, id=teleop_id))
    leader.connect()
    return leader
