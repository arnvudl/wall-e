"""The `manual` mode: classic leader -> follower teleoperation.

Not exercised against real hardware yet — see docs/quickstart.md.
"""

from __future__ import annotations

from robot_control.hardware.session import connect_follower, connect_leader, safe_disconnect


def run_manual(follower_port: str, follower_id: str, leader_port: str, leader_id: str) -> None:
    robot = connect_follower(follower_port, follower_id, calibrate=False)
    leader = connect_leader(leader_port, leader_id)
    if not leader.is_calibrated:
        print(f"Le leader '{leader_id}' n'est pas calibré. Lancez : so101 calibrate --id {leader_id} --leader")
        safe_disconnect(leader)
        safe_disconnect(robot)
        return
    print("Téléopération manuelle en cours — Ctrl+C pour arrêter.")
    try:
        while True:
            action = leader.get_action()
            robot.send_action(action)
    except KeyboardInterrupt:
        print("Arrêt de la téléopération.")
    finally:
        safe_disconnect(leader)
        safe_disconnect(robot)
