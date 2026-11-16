"""LeRobot's asynchronous robot client, with the two chunks cross-faded on their overlap (see
`robot_control.modes.async_inference.ramp_merge`). Same arguments as `python -m lerobot.async_inference.robot_client`;
started by `so101 test-model` (mode 3)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lerobot.async_inference import robot_client  # noqa: E402

from robot_control.modes.async_inference import install_ramp_blend  # noqa: E402

if __name__ == "__main__":
    install_ramp_blend(robot_client.RobotClient)
    robot_client.register_third_party_plugins()
    robot_client.async_client()
