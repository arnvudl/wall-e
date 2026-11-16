"""LeRobot's asynchronous policy server, with an optional smaller random start for SmolVLA.

Started by `so101 test-model` (mode 3); the noise scale comes from SO101_NOISE_SCALE (1 = unchanged).
Other options are LeRobot's own: --host --port --fps.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lerobot.async_inference.policy_server import serve  # noqa: E402
from lerobot.policies.smolvla import modeling_smolvla  # noqa: E402

from robot_control.modes.async_inference import scale_flow_noise  # noqa: E402

if __name__ == "__main__":
    scale_flow_noise(modeling_smolvla, float(os.environ.get("SO101_NOISE_SCALE", "1")))
    serve()
