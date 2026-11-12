import numpy as np
import pytest

torch = pytest.importorskip("torch")

from robot_control.modes.train_commands import CAMERA_RENAME_SMOLVLA  # noqa: E402
from robot_control.twin.model_policy import CAMERA_KEYS, observation_to_batch  # noqa: E402
from robot_control.twin.rollout import Observation  # noqa: E402


def test_the_cameras_get_the_names_the_model_was_trained_with():
    assert CAMERA_KEYS["dessus"] == CAMERA_RENAME_SMOLVLA["observation.images.dessus"]
    assert CAMERA_KEYS["pc"] == CAMERA_RENAME_SMOLVLA["observation.images.pc"]
    assert set(CAMERA_KEYS.values()) == {f"observation.images.camera{i}" for i in (1, 2, 3)}


def test_an_observation_becomes_the_batch_a_policy_expects():
    images = {name: np.full((360, 640, 3), (10 * i, 20, 200), np.uint8) for i, name in enumerate(("dessus", "pc", "paysage"))}
    observation = Observation(np.arange(6, dtype=float), "Pick the circle", lambda: images)
    batch = observation_to_batch(observation, device="cpu")
    assert batch["observation.state"].shape == (1, 6) and batch["task"] == ["Pick the circle"]
    image = batch["observation.images.camera1"]
    assert image.shape == (1, 3, 360, 640) and image.dtype == torch.float32
    assert float(image.max()) <= 1.0 and float(image.min()) >= 0.0
    assert float(image[0, 0, 0, 0]) == pytest.approx(200 / 255)          # channel 0 is red: the BGR image is turned to RGB


def test_a_model_trained_with_the_target_posture_gets_it_after_the_joints():
    images = {name: np.zeros((360, 640, 3), np.uint8) for name in ("dessus", "pc", "paysage")}
    observation = Observation(np.arange(6, dtype=float), "Pick the circle", lambda: images)
    batch = observation_to_batch(observation, device="cpu", target=[7, 8, 9, 10])
    assert batch["observation.state"].tolist() == [[0, 1, 2, 3, 4, 5, 7, 8, 9, 10]]
