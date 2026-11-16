"""The trace of a model trial: it must log steps and chunks without the arm (into memory here)."""

import numpy as np
import pytest

from robot_control.rerun_view.kinematics import URDF_FILE
from robot_control.rerun_view.live import frame_parts

pytestmark = pytest.mark.skipif(not URDF_FILE.is_file(), reason="modèle du SO-101 absent")


def test_steps_and_chunks_are_logged():
    import rerun as rr

    from robot_control.rerun_view.live import ModelTrace

    rec = rr.RecordingStream("test_trace")
    memory = rec.memory_recording()
    trace = ModelTrace(rec, camera_names=["dessus", "pc", "paysage"])
    rest = np.array([0.0, -105.0, 95.0, 65.0, 0.0, 0.5])
    plan = rest + np.linspace(0, 10, 50)[:, None]
    trace.chunk(0, plan, 0.8)
    picture = np.zeros((360, 640, 3), np.uint8)
    for tick in range(4):
        trace.tick(tick, rest, plan[tick], {"observation.images.dessus": picture}, 0.01)
    rec.flush()
    assert trace.chunks == 1
    assert len(memory.drain_as_bytes()) > 10_000


def test_a_dataset_frame_gives_its_joints_and_its_pictures():
    frame = {"observation.state": [1, 2, 3, 4, 5, 6], "observation.images.pc": np.zeros((2, 2, 3)), "task": "x"}
    state, images = frame_parts(frame)
    assert state.tolist() == [1, 2, 3, 4, 5, 6]
    assert list(images) == ["observation.images.pc"]
