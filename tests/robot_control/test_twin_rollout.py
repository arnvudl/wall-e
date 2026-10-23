import json

import numpy as np
import pytest

from robot_control.twin.rollout import ChunkScheduler


def make_predict(calls):
    def predict(observation):
        calls.append(observation)
        base = len(calls) * 1000.0
        return np.array([[base + i] * 6 for i in range(10)])      # a chunk of 10 distinguishable actions
    return predict


def test_the_synchronous_scheduler_holds_still_while_the_model_thinks():
    calls = []
    scheduler = ChunkScheduler(make_predict(calls), mode="sync", chunk=10, latency_ticks=3)
    outputs = [scheduler.act(observation=t) for t in range(20)]
    assert outputs[:3] == [None, None, None]                       # the first chunk takes 3 ticks to arrive
    assert outputs[3][0] == 1000.0 and outputs[12][0] == 1009.0   # then its 10 actions, one per tick
    assert outputs[13:16] == [None, None, None]                    # the arm waits again for the next chunk
    assert len(calls) == 2


def test_the_synchronous_scheduler_asks_the_model_with_the_observation_of_the_moment():
    calls = []
    scheduler = ChunkScheduler(make_predict(calls), mode="sync", chunk=10, latency_ticks=2)
    for t in range(4):
        scheduler.act(observation=f"obs{t}")
    assert calls == ["obs0"]                                       # the observation when the request was sent


def test_the_asynchronous_scheduler_never_waits_once_it_runs():
    calls = []
    scheduler = ChunkScheduler(make_predict(calls), mode="async", chunk=10, latency_ticks=2, threshold=0.7)
    outputs = [scheduler.act(observation=t) for t in range(40)]
    assert outputs[:2] == [None, None]
    assert all(o is not None for o in outputs[2:])                 # next chunk requested early enough: no stall
    assert len(calls) >= 4


def test_the_asynchronous_scheduler_fades_the_new_chunk_in_instead_of_jumping():
    def predict(observation):
        return np.full((10, 6), 100.0 if observation >= 5 else 0.0)    # the model changes its mind after tick 5

    scheduler = ChunkScheduler(predict, mode="async", chunk=10, latency_ticks=1, threshold=0.7)
    values = [scheduler.act(observation=t) for t in range(30)]
    values = np.array([v[0] for v in values if v is not None])
    steps = np.abs(np.diff(values))
    assert values.max() == 100.0
    assert steps.max() < 60.0                                         # a cross-fade, not a 100 jump


def test_a_scheduler_needs_a_known_mode():
    with pytest.raises(ValueError):
        ChunkScheduler(lambda o: np.zeros((10, 6)), mode="sometimes")


# --- a whole run in the simulator (needs MuJoCo and the SO-101 model) ------------------------------------------------------

def _sim(tmp_path_factory):
    pytest.importorskip("mujoco")
    from robot_control.twin.sim import MODEL_DIR, TwinSim

    if not (MODEL_DIR / "so101_new_calib.xml").is_file():
        pytest.skip("modèle du SO-101 absent")
    return TwinSim(work_dir=tmp_path_factory.mktemp("rollout_sim"))


REST = [0.0, -105.0, 95.0, 65.0, 0.0, 0.5]


def test_an_arm_that_stays_at_rest_does_not_move_the_piece_and_fails(tmp_path_factory, tmp_path):
    from robot_control.twin.rollout import Rollout
    from robot_control.twin.scene import load_scene

    class Idle:
        def act(self, observation):
            return np.array(REST)

    scene = load_scene()
    result = Rollout(_sim(tmp_path_factory)).run(Idle(), "circle", (0.115, -0.165), "Pick the circle", seconds=1.0,
                                                 zone=scene["zones"]["exchange"], rest_state=REST, record_to=tmp_path / "run")
    assert not result.success and result.pick_tick is None
    assert result.piece_end == pytest.approx((0.115, -0.165))
    assert result.ticks == 30 and np.allclose(result.states[-1], REST, atol=1e-6)
    meta = json.loads((tmp_path / "run" / "meta.json").read_text(encoding="utf-8"))
    assert meta["frames"] == 10 and meta["success"] is False and meta["piece"]["shape"] == "circle"
    assert (tmp_path / "run" / "dessus_0009.jpg").is_file()


def test_a_run_where_the_model_has_not_answered_yet_holds_the_arm(tmp_path_factory):
    from robot_control.twin.rollout import Rollout
    from robot_control.twin.scene import load_scene

    class Slow:
        def act(self, observation):
            return None

    result = Rollout(_sim(tmp_path_factory)).run(Slow(), "circle", (0.115, -0.165), "x", seconds=0.5,
                                                 zone=load_scene()["zones"]["exchange"], rest_state=REST)
    assert result.stalled_ticks == 15 and np.allclose(result.states[-1], REST)
