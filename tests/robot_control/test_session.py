import json
import threading

import numpy as np

from robot_control.auto.chunker import LiveChunker
from robot_control.auto.session import Bridge, SessionLoop, SessionRunner, result_of
from robot_control.target.trial import REST, V2Trial


class Piece:
    task = "Take the yellow hexagon"
    centre_m = (0.1, -0.15)


class DropStub:
    name = "case_1_1"
    orders = np.tile(np.array([10.0, 0, 0, 0, 0, 30.0]), (20, 1))


def make_loop(tmp_path, chunk_value=None, wanted=True):
    control = tmp_path / "control.json"
    control.write_text(json.dumps({"run": wanted}))
    seen = {}

    def builder(obs, wants_target, task, case, target_xy):
        seen.update(task=task, case=case, target=target_xy)
        return V2Trial(DropStub(), None), "scene"

    chunker = LiveChunker(lambda frame: np.tile(np.array([1.0, 2, 3, 4, 5, 6]), (50, 1)), "sync", chunk=50)
    loop = SessionLoop(Bridge(), builder, chunker, wants_target=False, control_file=control, log=lambda line: None, finish_ticks=2)
    return loop, seen, control


def frame(state=(0.0, -100, 90, 60, 20, 0.5)):
    return {"observation.state": np.array(state, np.float32), "observation.images.dessus": np.zeros((4, 4, 3), np.uint8)}


def erase(scene, view, image):
    return image


def test_the_arm_holds_its_position_when_nothing_is_asked(tmp_path):
    loop, _, _ = make_loop(tmp_path)
    first = loop.step(frame((1, 2, 3, 4, 5, 6)), erase)
    again = loop.step(frame((9, 9, 9, 9, 9, 9)), erase)
    assert list(first) == list(again) == [1, 2, 3, 4, 5, 6]


def test_a_request_starts_a_trial_for_that_piece_and_the_model_orders_are_played(tmp_path):
    loop, seen, _ = make_loop(tmp_path)
    loop.bridge.submit(Piece(), "case_2_1")
    order = loop.step(frame(), erase)
    assert seen == {"task": Piece.task, "case": "case_2_1", "target": Piece.centre_m}
    assert list(order) == [1, 2, 3, 4, 5, 6]


def test_stop_on_the_page_goes_back_to_rest_and_reports_a_stop(tmp_path):
    loop, _, control = make_loop(tmp_path)
    runner = SessionRunner(loop.bridge)
    holder = {}
    thread = threading.Thread(target=lambda: holder.update(result=runner.run(Piece(), "case_1_1")))
    thread.start()
    while loop.bridge.request is None:
        pass
    loop.step(frame(), erase)
    control.write_text(json.dumps({"run": False}))
    for _ in range(10):                              # the next multiple of 10 reads the page
        loop.step(frame(), erase)
    while not loop.bridge.done.is_set():
        last = loop.step(frame(), erase)
    thread.join(2)
    assert holder["result"].stopped
    assert np.allclose(last, REST)
    assert np.allclose(loop.hold, REST)               # then it holds the rest position until the next piece


def test_result_of_maps_the_outcomes():
    assert result_of("depose", 5).success
    assert result_of("arret", 5).stopped
    result = result_of("echec", 5)
    assert not result.success and not result.stopped
    assert not result_of("", 5).success


def test_failed_grasp_waits_for_measured_rest_and_fresh_images(tmp_path):
    loop, _, _ = make_loop(tmp_path)
    loop.bridge.submit(Piece(), "case_1_1")
    loop.step(frame(), erase)
    loop.trial.abort(np.zeros(6))
    while loop.trial.phase != "fini":
        loop.step(frame(), erase)
    for _ in range(20):
        loop.step(frame(np.zeros(6)), erase)
    assert not loop.bridge.done.is_set()
    for _ in range(20):
        obs = frame(REST)
        obs["observation.images.dessus"][:] = 123
        loop.step(obs, erase)
    assert loop.bridge.done.is_set()
    assert loop.bridge.result.retryable
    assert np.all(loop.bridge.snapshot() == 123)


def test_failed_return_that_never_reaches_rest_stops_instead_of_retrying(tmp_path):
    loop, _, _ = make_loop(tmp_path)
    loop.bridge.submit(Piece(), "case_1_1")
    loop.step(frame(), erase)
    loop.trial.abort(np.zeros(6))
    for _ in range(320):                                  # the return at the exchange speed (0.6) lasts 150 ticks
        loop.step(frame(np.zeros(6)), erase)
    assert loop.bridge.result.stopped
    assert not loop.bridge.result.retryable
