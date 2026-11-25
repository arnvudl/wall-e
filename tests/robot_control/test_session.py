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


def test_gripper_speed_limits_how_fast_the_gripper_target_moves(tmp_path):
    loop, _, _ = make_loop(tmp_path)
    loop.gripper_speed = 0.5                                     # at most 3 units a tick
    order = loop._limit_gripper(np.array([0, 0, 0, 0, 0, 30.0]), frame((0, 0, 0, 0, 0, 0.0)))
    assert order[5] == 3.0
    assert loop._limit_gripper(np.array([0, 0, 0, 0, 0, 30.0]), frame())[5] == 6.0       # keeps closing from its last target
    assert loop._limit_gripper(np.array([0, 0, 0, 0, 0, 0.0]), frame())[5] == 3.0        # and opens at the same rate
    loop.gripper_speed = 1.0                                      # 1 = the model's own orders, untouched
    assert loop._limit_gripper(np.array([0, 0, 0, 0, 0, 30.0]), frame())[5] == 30.0


def test_gripper_force_is_set_once_per_change_and_a_failure_does_not_stop_the_loop(tmp_path):
    from robot_control.auto.runtime import RuntimeTuning, request_settings

    tuning = RuntimeTuning(tmp_path, {'noise_scale': .55, 'near_noise_scale': None, 'num_steps': 10, 'inference': 'async'}, supports_target=False)
    loop, _, _ = make_loop(tmp_path)
    loop.runtime = tuning
    sent, logged = [], []
    loop.set_force = sent.append
    loop.log = logged.append
    loop._live_gripper_and_erase()
    assert sent == []                                             # 100 % is already LeRobot's limit: nothing written
    snap = tuning.snapshot()
    request_settings(tmp_path, {**snap['settings'], 'gripper_force': 60.0, 'erase': False}, snap['revision'], snap['session_id'])
    loop._live_gripper_and_erase()
    loop._live_gripper_and_erase()
    assert sent == [60.0] and loop.erase_on is False
    loop.set_force = lambda percent: (_ for _ in ()).throw(RuntimeError("bus"))
    snap = tuning.snapshot()
    request_settings(tmp_path, {**snap['settings'], 'gripper_force': 40.0}, snap['revision'], snap['session_id'])
    loop._live_gripper_and_erase()                                # no exception
    assert any("non réglée" in line for line in logged)


def test_rec_stop_and_the_human_decision_drive_the_recorder(tmp_path):
    import time

    from robot_control.auto.recorder import Recorder
    from robot_control.auto.state import write_json

    loop, _, _ = make_loop(tmp_path)
    recycled, published = [], {}
    loop.recorder = Recorder(tmp_path / "rec", every=1, recycle=recycled.append)
    loop.record_file = tmp_path / "record.json"
    loop.publish_runtime = lambda **fields: published.update(fields)
    write_json(loop.record_file, {"want": True, "decision": None})
    for _ in range(3):
        loop.step(frame(), erase)
    assert loop.recorder.active and published["recording"]["active"]
    write_json(loop.record_file, {"want": False, "decision": None})
    for _ in range(11):                                           # the poll runs every 10 ticks
        loop.step(frame(), erase)
    for _ in range(100):                                          # the writer finishes in its own thread
        if loop.pending_recording:
            break
        time.sleep(0.05)
    assert loop.pending_recording and not loop.recorder.active
    identifier = loop.pending_recording["id"]
    assert (tmp_path / "rec" / "_pending" / identifier / "episode.json").is_file()
    write_json(loop.record_file, {"want": False, "decision": "delete"})
    for _ in range(11):
        loop.step(frame(), erase)
    assert recycled == [tmp_path / "rec" / "_pending" / identifier] and loop.pending_recording is None


def test_off_opens_the_gripper_where_it_is_then_folds_back_to_rest_and_ends_the_trial(tmp_path):
    from robot_control.auto.session import OPEN_GRIPPER, RELEASE_OPEN_TICKS
    from robot_control.auto.state import read_json, write_json
    from robot_control.target.trial import REST, RETURN_TICKS

    loop, _, control = make_loop(tmp_path)
    runner = SessionRunner(loop.bridge)
    results = []
    thread = threading.Thread(target=lambda: results.append(runner.run(Piece(), "case_1_1")))
    thread.start()
    state = (5.0, -50, 60, 40, 20, 12.0)                         # the arm holds a piece away from rest
    for _ in range(3):
        loop.step(frame(state), erase)
    write_json(control, {"run": False, "release": True})
    orders = [loop.step(frame(state), erase) for _ in range(RELEASE_OPEN_TICKS + 3)]
    assert orders[-1][5] == OPEN_GRIPPER and np.allclose(orders[-1][:5], orders[0][:5], atol=3)     # open, the joints barely moved
    for _ in range(int(RETURN_TICKS / loop.exchange_speed) + 5):
        last = loop.step(frame(state), erase)
        if loop._release is None:
            break
    thread.join(timeout=5)
    assert np.allclose(last[:5], REST[:5], atol=1.0) and loop._release is None
    assert results and results[0].stopped
    saved = read_json(control, {})
    assert saved.get("run") is False and "release" not in saved
    assert np.allclose(loop.step(frame(state), erase), REST, atol=1.0)                           # and it stays at rest


def test_tick_timing_counts_the_late_ticks_and_reports_the_slowest_ones(tmp_path, monkeypatch):
    import robot_control.auto.session as session

    loop, _, _ = make_loop(tmp_path)
    times = iter([0.0, 0.001, 0.034, 0.035, 0.100, 0.101])        # a normal tick, then one that came 66 ms after the last
    monkeypatch.setattr(session.time, "perf_counter", lambda: next(times))
    for _ in range(3):
        loop.step(frame(), erase)
    timing = loop.tick_timing()
    assert loop.late_ticks == 1 and timing["late_ticks"] == 1
    assert 65 < timing["period_max_ms"] < 67 and timing["step_max_ms"] < 2


def test_the_roll_is_brought_to_the_demonstrated_grasp_gradually_and_only_while_the_model_approaches(tmp_path):
    class Triangle(Piece):
        roll_base = 100.0                                          # one demonstrated roll inside the allowed range

    loop, _, _ = make_loop(tmp_path)
    loop.bridge.submit(Triangle(), "case_1_2")
    first = loop.step(frame(), erase)                              # the arm's roll is 20, the model asks for 5, the demonstrated one is 100
    second = loop.step(frame(), erase)
    assert list(first[:4]) == [1, 2, 3, 4] and first[5] == 6       # nothing but the roll is touched
    assert first[4] == 22.5 and second[4] == 25.0                  # 2.5 degrees a step, towards 100
    (tmp_path / "other").mkdir()
    plain, _, _ = make_loop(tmp_path / "other")
    plain.bridge.submit(Piece(), "case_1_2")
    assert plain.step(frame(), erase)[4] == 5                      # without a roll to reach, the model's order goes through unchanged


def test_grasp_lower_lowers_the_target_posture_given_to_the_model_when_a_piece_starts(tmp_path):
    from robot_control.auto.runtime import RuntimeTuning, request_settings
    from robot_control.rerun_view.kinematics import ArmKinematics

    kin = ArmKinematics.from_file()
    tuning = RuntimeTuning(tmp_path, {'noise_scale': .55, 'near_noise_scale': None, 'num_steps': 10, 'inference': 'async'}, supports_target=True)
    target = np.array([5.0, -40.0, 55.0, 35.0])

    def builder(obs, wants_target, task, case, target_xy, **kwargs):
        return V2Trial(DropStub(), target.copy()), "scene"

    control = tmp_path / "control.json"
    control.write_text(json.dumps({"run": True}))
    logged = []
    loop = SessionLoop(Bridge(), builder, LiveChunker(lambda f: np.zeros((50, 6)), "sync", chunk=50), wants_target=True, control_file=control,
                       log=logged.append, finish_ticks=2, runtime=tuning)
    loop.bridge.submit(Piece(), "case_1_1")
    loop.step(frame(), erase)
    assert np.array_equal(loop.trial.target, target)                                      # 0 mm: untouched
    snap = tuning.snapshot()
    request_settings(tmp_path, {**snap['settings'], 'grasp_lower': 8.0}, snap['revision'], snap['session_id'])
    loop.trial = None
    loop.bridge.submit(Piece(), "case_1_1")
    loop.step(frame(), erase)
    before = kin.tool_point(np.array([*target, 20.0, 0.5]))[2]
    after = kin.tool_point(np.array([*loop.trial.target, 20.0, 0.5]))[2]
    assert before - after == __import__("pytest").approx(0.008, abs=0.002) and any("abaissée" in line for line in logged)


def test_the_recording_notes_which_piece_each_approach_is_about(tmp_path):
    from robot_control.auto.recorder import Recorder
    from robot_control.auto.state import write_json

    class Hexagon(Piece):
        shape, conform = "hexagon", True

    loop, _, _ = make_loop(tmp_path)
    loop.recorder = Recorder(tmp_path / "rec", every=1)
    loop.record_file = tmp_path / "record.json"
    write_json(loop.record_file, {"want": True, "decision": None})
    loop.step(frame(), erase)                                         # the poll starts the recording
    loop.bridge.submit(Hexagon(), "case_2_1")
    loop.step(frame(), erase)
    events = loop.recorder._events
    assert len(events) == 1 and events[0]["shape"] == "hexagon" and events[0]["case"] == "case_2_1"
    assert events[0]["centre_mm"] == [100.0, -150.0] and events[0]["aim_mm"] == [100.0, -150.0]
    loop.recorder.stop()


# ADR-002: no try with a suspicious closed gripper, the camera check of the grasp, the details of each try.

def test_a_closed_gripper_read_too_high_at_rest_starts_no_try(tmp_path):
    loop, seen, _ = make_loop(tmp_path)
    for _ in range(5):
        loop.step(frame((0, -100, 90, 60, 20, 12.0)), erase)        # idle, closed gripper read at 12 %
    loop.bridge.submit(Piece(), "case_1_1")
    order = loop.step(frame((0, -100, 90, 60, 20, 12.0)), erase)
    assert loop.trial is None and not seen                          # the model was never asked
    assert loop.bridge.result.stopped and "12.0 %" in loop.bridge.result.note
    assert order[5] == 12.0                                         # the arm holds still


def test_the_measured_closed_gripper_sets_the_thresholds_of_the_try(tmp_path):
    loop, _, _ = make_loop(tmp_path)
    for _ in range(5):
        loop.step(frame((0, -100, 90, 60, 20, 6.0)), erase)
    loop.bridge.submit(Piece(), "case_1_1")
    loop.step(frame((0, -100, 90, 60, 20, 6.0)), erase)
    assert loop.trial.gripper_zero == 6.0 and loop.trial.watch.low == 10.5


class Stuck:
    shape, conform = "hexagon", True
    task = "Take the yellow hexagon"
    centre_m = (0.1, -0.15)


def _held_trial(loop, checker):
    loop.grasp_checker = checker
    loop.bridge.submit(Stuck(), "case_1_1")
    loop.step(frame(), erase)
    trial = loop.trial
    trial.phase, trial.outcome, trial.step = "depose", "depose", 0
    trial.path = np.tile(np.array([0.0, -100, 90, 60, 20, 2.0]), (200, 1))      # gripper closed all along: carrying
    return trial


def _until_checked(loop, far=(-60.0, -40, 40, 40, 20, 2.0)):
    import time

    for _ in range(200):
        loop.step(frame(far), erase)
        if loop.trial is None or loop.trial.phase != "depose":
            return
        time.sleep(0.005)


def test_a_piece_still_on_the_mat_during_the_drop_ends_the_try_as_a_miss(tmp_path):
    loop, _, _ = make_loop(tmp_path)
    asked = []
    trial = _held_trial(loop, lambda image, xy, shape, tool: asked.append((xy, shape)) or True)
    _until_checked(loop)
    assert asked and asked[0] == ((0.1, -0.15), "hexagon")
    assert trial.phase in ("retour", "fini") and trial.outcome == "echec"
    assert "caméra" in trial.reason and loop._details(trial)["camera"] == "pièce restée à sa place"


def test_a_piece_gone_from_its_place_lets_the_drop_go_on(tmp_path):
    loop, _, _ = make_loop(tmp_path)
    trial = _held_trial(loop, lambda image, xy, shape, tool: False)
    _until_checked(loop)
    assert trial.outcome == "depose" and loop._details(trial)["camera"] == "pièce partie"


def test_no_camera_check_while_the_gripper_is_still_above_the_piece(tmp_path):
    loop, _, _ = make_loop(tmp_path)
    asked = []
    _held_trial(loop, lambda *args: asked.append(args) or True)
    from robot_control.target.trial import _kinematics

    near = np.array([0.0, -100, 90, 60, 20, 2.0])
    loop._pick = (tuple(float(v) for v in _kinematics().tool_point(near)[:2]), "hexagon")
    for _ in range(10):
        loop.step(frame(near), erase)
    assert not asked


def test_result_of_carries_the_reason_and_the_details():
    result = result_of("echec", 4, {"reason": "pince rouverte sans pièce", "grips": 1})
    assert result.retryable and result.note.startswith("pince rouverte") and result.details["grips"] == 1
