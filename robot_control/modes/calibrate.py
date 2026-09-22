"""The `calibrate` mode: runs LeRobot's own calibration procedure and persists
the resulting profile (same format `check` later compares against).

Not exercised against real hardware yet — see docs/calibration.md.
"""

from __future__ import annotations

from robot_control.hardware.session import connect_follower, connect_leader


def run_calibrate(port: str, robot_id: str) -> None:
    """Calibrate the follower arm."""
    robot = connect_follower(port, robot_id, calibrate=False)
    try:
        robot.calibrate()
        print(f"Calibration enregistrée dans {robot.calibration_fpath}")
    finally:
        robot.disconnect()


def run_calibrate_leader(port: str, teleop_id: str) -> None:
    """Calibrate the leader arm (used for `manual` teleoperation)."""
    leader = connect_leader(port, teleop_id)
    try:
        leader.calibrate()
        print(f"Calibration enregistrée dans {leader.calibration_fpath}")
    finally:
        leader.disconnect()
