import json
from pathlib import Path

"""The automatic mode without any camera or arm: the queue, the loop with a fake robot, the files the page reads."""

import numpy as np
import pytest

from robot_control.auto.controller import AutoController, RunResult
from robot_control.auto.queue import Attempts, is_done, next_piece, waiting_pieces
from robot_control.auto.state import AutoState, annotate, read_json
from robot_control.target.conformity import PieceInfo

SCENE = {"zones": {"exchange": {"x": [0.4375, 0.5375], "y": [-0.1885, -0.0885]}},
         "box": {"x": [0.205, 0.325], "y": [-0.39, -0.306]}}
BASE = (0.27, 0.035)


def piece(number, xy, conform=True, shape="hexagon", colour="jaune"):
    outline = np.array([[0, 0], [10, 0], [10, 10], [0, 10]], float) + [number * 30, 50]
    info = PieceInfo(number, xy, outline, 450.0, shape, colour, conform, [] if conform else ["taille"])
    info.tag = number                                   # the page renumbers pieces by queue rank: the tag keeps who is who
    return info


def test_delivered_and_trashed_pieces_leave_the_queue_and_the_nearest_goes_first():
    pieces = [piece(1, (0.05, -0.20)), piece(2, (0.15, -0.10)), piece(3, (0.48, -0.14)), piece(4, (0.26, -0.35))]
    assert is_done((0.48, -0.14), SCENE) and is_done((0.26, -0.35), SCENE)
    queue = waiting_pieces(pieces, SCENE, BASE)
    assert [p.number for p in queue] == [2, 1]          # the nearest to the arm's foot first


def test_a_piece_failed_twice_is_set_aside():
    attempts = Attempts()
    queue = [piece(1, (0.10, -0.10)), piece(2, (0.15, -0.20))]
    attempts.failed((0.10, -0.10))
    assert next_piece(queue, attempts).number == 1
    attempts.failed((0.11, -0.11))                      # the same piece, seen 1.4 cm away
    assert next_piece(queue, attempts).number == 2
    attempts.failed((0.15, -0.20)); attempts.failed((0.15, -0.20))
    assert next_piece(queue, attempts) is None


def test_retry_relocalizes_the_same_piece_and_keeps_the_attempt_limit(tmp_path, monkeypatch):
    world = [piece(1, (.10, -.10))]
    loop, runner, state = controller(tmp_path, monkeypatch, world)
    seen = []

    def miss(target, case):
        seen.append(target.centre_m)
        world[:] = [piece(1, (target.centre_m[0] + .04, -.10))]
        return RunResult(False, "prise vide", retryable=True)

    runner.run = miss
    state.set_run(True)
    loop.turn()
    loop.turn()
    loop.turn()
    assert seen == [(.10, -.10), (.14, -.10)]
    assert not state.wants_to_run()


def test_retry_stops_if_the_piece_is_missing_or_ambiguous(tmp_path, monkeypatch):
    for candidates in ([], [piece(2, (.11, -.10)), piece(3, (.12, -.10))]):
        world = [piece(1, (.10, -.10))]
        loop, runner, state = controller(tmp_path, monkeypatch, world)
        def miss(target, case):
            world[:] = candidates
            return RunResult(False, "prise vide", retryable=True)
        runner.run = miss
        state.set_run(True)
        loop.turn()
        assert loop.turn() == "stopped"
        assert not state.wants_to_run()


class FakeSource:
    base_xy, tip_xy = BASE, (0.26, -0.1)
    top_camera, empty = None, None

    def __init__(self, world):
        self.world = world                              # list of PieceInfo the "camera" sees now

    def snapshot(self):
        return np.zeros((120, 400, 3), np.uint8)


class FakeRunner:
    def __init__(self, world, fail=()):
        self.world, self.fail, self.calls = world, set(fail), []

    def run(self, piece, case):
        self.calls.append((piece.tag, case))
        if piece.tag in self.fail:
            return RunResult(False, "pas de prise")
        self.world.remove(piece)                        # the piece leaves the feed zone
        return RunResult(True, seconds=12.0)


def controller(tmp_path, monkeypatch, world, fail=()):
    import robot_control.auto.controller as module

    monkeypatch.setattr(module, "analyse", lambda *a, **k: list(world))
    state = AutoState(tmp_path)
    runner = FakeRunner(world, fail)
    return AutoController(FakeSource(world), runner, SCENE, state, ["case_1_1", "case_1_2"], sleep=lambda s: None), runner, state


def test_the_loop_takes_every_piece_then_waits(tmp_path, monkeypatch):
    world = [piece(1, (0.10, -0.10)), piece(2, (0.15, -0.20), conform=False), piece(3, (0.05, -0.15))]
    loop, runner, state = controller(tmp_path, monkeypatch, world)
    state.set_run(True)
    loop.run(stop_when_empty=True)
    assert sorted(n for n, _ in runner.calls) == [1, 2, 3]
    assert (loop.delivered, loop.trashed, loop.failed) == (2, 1, 0)
    assert [case for n, case in runner.calls if n != 2] == ["case_1_1", "case_1_2"]      # the cells are filled in turn
    saved = read_json(state.state_file, {})
    assert saved["status"] == "en attente" and saved["delivered"] == 2 and saved["trashed"] == 1


def test_nothing_moves_while_the_page_says_stop(tmp_path, monkeypatch):
    world = [piece(1, (0.10, -0.10))]
    loop, runner, state = controller(tmp_path, monkeypatch, world)
    state.set_run(False)
    assert loop.turn() == "stopped" and runner.calls == []
    assert read_json(state.state_file, {})["queue"][0]["etat"] == "attend"
    state.set_run(True)
    assert loop.turn() == "ran" and runner.calls == [(1, "case_1_1")]


def test_a_stubborn_piece_does_not_block_the_others(tmp_path, monkeypatch):
    world = [piece(1, (0.10, -0.10)), piece(2, (0.20, -0.10))]
    loop, runner, state = controller(tmp_path, monkeypatch, world, fail={1})
    state.set_run(True)
    loop.run(stop_when_empty=True)
    assert [n for n, _ in runner.calls] == [2, 1, 1]    # the nearest first, then twice the stubborn one, then it is given up
    assert loop.failed == 2 and loop.delivered == 1
    assert "abandonnée" in read_json(state.state_file, {})["message"]


def test_a_requested_shape_is_taken_alone_then_the_loop_stops(tmp_path, monkeypatch):
    world = [piece(1, (0.10, -0.10), shape="circle"), piece(2, (0.20, -0.10), shape="hexagon"),
             piece(3, (0.05, -0.15), shape="hexagon", conform=False)]
    loop, runner, state = controller(tmp_path, monkeypatch, world)
    state.request("hexagon")
    assert state.wants_to_run() and state.wanted() == "hexagon"
    assert loop.turn() == "ran"
    assert runner.calls == [(2, "case_1_1")]            # the conform hexagon, not the nearer circle or the bad hexagon
    assert not state.wants_to_run() and state.wanted() is None


def test_a_requested_shape_that_is_not_on_the_mat_is_reported(tmp_path, monkeypatch):
    loop, runner, state = controller(tmp_path, monkeypatch, [piece(1, (0.10, -0.10), shape="circle")])
    state.request("triangle")
    assert loop.turn() == "idle" and runner.calls == []
    assert not state.wants_to_run()
    assert "triangle" in read_json(state.state_file, {})["message"]


def test_the_page_sends_a_request_for_one_shape(tmp_path):
    import urllib.error
    import urllib.request

    from robot_control.auto.web import start_in_thread

    server = start_in_thread(tmp_path, 0)
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        urllib.request.urlopen(urllib.request.Request(base + "/request", data=b'{"shape": "circle"}', method="POST"))
        assert AutoState(tmp_path).wanted() == "circle"
        with pytest.raises(urllib.error.HTTPError):
            urllib.request.urlopen(urllib.request.Request(base + "/request", data=b'{"shape": "cube"}', method="POST"))
    finally:
        server.shutdown()


def test_the_picture_marks_conform_green_and_the_others_red(tmp_path):
    image = np.zeros((120, 400, 3), np.uint8)
    out = annotate(image, [piece(1, (0.1, -0.1)), piece(2, (0.2, -0.1), conform=False)])
    assert (out != image).any() and out.shape == image.shape
    green = ((out[..., 1] > 150) & (out[..., 0] < 100)).sum()
    red = ((out[..., 0] > 200) & (out[..., 1] < 100)).sum()
    assert green > 0 and red > 0


def test_the_page_reads_the_state_and_writes_the_control(tmp_path):
    import json
    import urllib.request

    from robot_control.auto.web import start_in_thread

    state = AutoState(tmp_path)
    state.set(status="marche", message="Pièce 1 : en route")
    state.save_view(np.zeros((12, 20, 3), np.uint8))
    server = start_in_thread(tmp_path, port=0)
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        assert "SO-101 · WALL-E" in urllib.request.urlopen(base + "/").read().decode("utf-8")
        assert json.loads(urllib.request.urlopen(base + "/state.json").read())["status"] == "marche"
        assert urllib.request.urlopen(base + "/view.jpg").read()[:2] == b"\xff\xd8"
        urllib.request.urlopen(urllib.request.Request(base + "/control", data=b'{"run": true}', method="POST"))
        assert state.wants_to_run()
        urllib.request.urlopen(urllib.request.Request(base + "/control", data=b'{"run": false}', method="POST"))
        assert not state.wants_to_run()
    finally:
        server.shutdown()


def test_the_camera_source_gives_the_median_of_a_few_frames_as_rgb():
    from robot_control.auto.real import CameraSource

    class Camera:
        def __init__(self):
            self.calls, self.released = 0, False

        def read(self):
            self.calls += 1
            image = np.full((4, 6, 3), (10, 20, 30), np.uint8)     # BGR
            if self.calls == 7:
                image[:] = 255                                      # one flash: the median ignores it
            return True, image

        def release(self):
            self.released = True

    camera = Camera()
    source = CameraSource(1, np.zeros((4, 6, 3), np.uint8), None, (0.27, 0.035), open_camera=lambda index: camera)
    image = source.snapshot()
    assert image.shape == (4, 6, 3) and image[0, 0].tolist() == [30, 20, 10]     # turned to RGB
    assert camera.released


def test_the_arm_runner_runs_the_v2_loop_for_one_piece_and_reads_the_result(tmp_path):
    import json

    from robot_control.auto.real import ArmRunner

    seen = []

    def call(argv):
        seen.append(argv)
        Path(argv[argv.index("--result") + 1]).write_text(json.dumps({"outcome": "depose"}), encoding="utf-8")
        return 0

    runner = ArmRunner("COM7", "mon_bras_follower", {"dessus": 1, "pc": 0, "paysage": 2}, "DSHOW", "Wall-E-Romo/m", call=call)
    result = runner.run(piece(1, (0.1234, -0.1567), shape="star", colour="vert"), "case_2_1")
    assert result.success
    argv = seen[0]
    assert argv[argv.index("--case") + 1] == "case_2_1"
    assert argv[argv.index("--target-xy") + 1:argv.index("--target-xy") + 3] == ["0.1234", "-0.1567"]
    assert "--task=Pick the green star" in argv and "--policy.path=Wall-E-Romo/m" in argv and "--timeout" in argv

    runner.call = lambda argv: 0                                  # the run ended without a result file
    assert not runner.run(piece(1, (0.1, -0.1)), "case_1_1").success

    def failed(argv):
        Path(argv[argv.index("--result") + 1]).write_text(json.dumps({"outcome": "echec"}), encoding="utf-8")
        return 0

    runner.call = failed
    assert "pas de prise" in runner.run(piece(1, (0.1, -0.1)), "case_1_1").note


def test_a_non_conform_piece_is_taken_with_the_trash_instruction():
    bad = piece(2, (0.15, -0.20), conform=False)
    assert bad.task == "Trash the defective piece"
    assert piece(1, (0.1, -0.1), shape="circle", colour="orange").task == "Pick the orange circle"


def test_twin_pieces_are_read_from_a_text():
    from robot_control.modes.auto_mode import parse_pieces

    assert parse_pieces("circle:0.12:-0.15 star:0.06:-0.22") == {"circle": (0.12, -0.15), "star": (0.06, -0.22)}
    import pytest

    with pytest.raises(ValueError):
        parse_pieces("cube:0.1:0.1")


def test_the_page_numbers_the_queue_in_the_order_pieces_will_be_taken(tmp_path, monkeypatch):
    world = [piece(1, (0.05, -0.15)), piece(2, (0.20, -0.10)), piece(3, (0.15, -0.25))]
    loop, runner, state = controller(tmp_path, monkeypatch, world)
    state.set_run(False)
    loop.turn()
    queue = read_json(state.state_file, {})["queue"]
    assert [row["n"] for row in queue] == [1, 2, 3]
    assert [row["x_mm"] for row in queue] == [200, 50, 150]          # the nearest to the arm foot is number 1


def test_pressing_arreter_is_not_a_failure_and_holds_the_next_piece(tmp_path, monkeypatch):
    world = [piece(1, (0.10, -0.10)), piece(2, (0.20, -0.10))]
    loop, runner, state = controller(tmp_path, monkeypatch, world)
    runner.run = lambda target, case: (state.set_run(False), RunResult(False, "arrêté", stopped=True))[1]
    state.set_run(True)
    assert loop.turn() == "ran"
    assert loop.failed == 0 and not state.wants_to_run()
    assert loop.turn() == "stopped"                                  # nothing moves until Marche is pressed again


def test_the_arm_runner_hands_the_control_file_to_the_loop_so_arreter_reaches_it(tmp_path):
    import json

    from robot_control.auto.real import ArmRunner

    seen = []

    def call(argv):
        seen.append(argv)
        Path(argv[argv.index("--result") + 1]).write_text(json.dumps({"outcome": "arret"}), encoding="utf-8")
        return 0

    runner = ArmRunner("COM7", "mon_bras_follower", {"dessus": 1}, None, "m", call=call, control_file=tmp_path / "control.json")
    result = runner.run(piece(1, (0.1, -0.1)), "case_1_1")
    assert seen[0][seen[0].index("--control") + 1] == str(tmp_path / "control.json")
    assert result.stopped and not result.success


def test_each_shape_goes_to_its_own_fixed_cell(tmp_path, monkeypatch):
    from robot_control.auto.real import SHAPE_CASES

    world = [piece(1, (0.10, -0.10), shape="triangle"), piece(2, (0.15, -0.20), shape="star"), piece(3, (0.05, -0.15), shape="triangle")]
    loop, runner, state = controller(tmp_path, monkeypatch, world)
    loop.shape_cases = SHAPE_CASES
    state.set_run(True)
    loop.run(stop_when_empty=True)
    assert dict(runner.calls) == {1: SHAPE_CASES["triangle"], 2: SHAPE_CASES["star"], 3: SHAPE_CASES["triangle"]}
    assert SHAPE_CASES["star"] != SHAPE_CASES["triangle"] and len(set(SHAPE_CASES.values())) == 4


def test_the_requested_piece_is_number_one_in_the_queue(tmp_path, monkeypatch):
    world = [piece(1, (0.10, -0.10), shape="circle"), piece(2, (0.20, -0.10), shape="hexagon")]
    loop, runner, state = controller(tmp_path, monkeypatch, world)
    state.request("circle")                                    # the circle is the farther one from the arm
    assert [(p.number, p.shape) for p in loop.queue_of(world)] == [(1, "circle"), (2, "hexagon")]
    state.request("hexagon")
    assert [(p.number, p.shape) for p in loop.queue_of(world)] == [(1, "hexagon"), (2, "circle")]


def test_the_page_sends_rec_stop_and_the_decision(tmp_path):
    import urllib.error
    import urllib.request

    from robot_control.auto.web import start_in_thread

    server = start_in_thread(tmp_path, 0)
    base = f"http://127.0.0.1:{server.server_address[1]}"

    def post(action):
        urllib.request.urlopen(urllib.request.Request(base + "/record", data=json.dumps({"action": action}).encode(), method="POST"))
        return read_json(tmp_path / "record.json", {})

    try:
        assert post("start") == {"want": True, "decision": None}
        assert post("stop") == {"want": False, "decision": None}
        assert post("keep") == {"want": False, "decision": "keep"}
        assert post("start") == {"want": True, "decision": None}          # a new recording cancels a stale decision
        with pytest.raises(urllib.error.HTTPError):
            post("erase-everything")
    finally:
        server.shutdown()


def test_a_piece_the_side_camera_does_not_see_is_dropped_unless_it_sees_none(tmp_path, monkeypatch):
    import robot_control.auto.controller as module

    world = [piece(1, (0.10, -0.10)), piece(2, (0.20, -0.10)), piece(3, (0.15, -0.20), shape="star", colour="vert")]
    loop, runner, state = controller(tmp_path, monkeypatch, world)
    loop.source.side = lambda: (None, None, None)
    monkeypatch.setattr(module, "confirm", lambda pieces, *a: [True, False, None][:len(pieces)])
    _, kept = loop.look()
    assert [p.tag for p in kept] == [1, 3]                       # the ghost goes, the green one (None) stays
    assert "écartée" in read_json(state.state_file, {})["message"]
    monkeypatch.setattr(module, "confirm", lambda pieces, *a: [False, False, None][:len(pieces)])
    _, kept = loop.look()
    assert [p.tag for p in kept] == [1, 2, 3]                    # sees none of them: the camera moved, the check is skipped
    assert "ignoré" in read_json(state.state_file, {})["message"]
    loop.crosscheck = False
    monkeypatch.setattr(module, "confirm", lambda *a: (_ for _ in ()).throw(AssertionError("must not be called")))
    assert len(loop.look()[1]) == 3


def test_a_triangle_can_be_aimed_towards_its_tip_and_other_shapes_never(tmp_path, monkeypatch):
    triangle = piece(1, (0.10, -0.15), shape="triangle", colour="rouge")
    triangle.tip_xy = (0.14, -0.15)
    hexagon = piece(2, (0.20, -0.15), shape="hexagon")
    hexagon.tip_xy = (0.30, -0.15)
    world = [triangle, hexagon]
    loop, runner, state = controller(tmp_path, monkeypatch, world)
    loop.crosscheck = False
    seen = []
    runner.run = lambda target, case: (seen.append((target.shape, target.grasp_xy)), world.remove(target), RunResult(True))[2]
    state.set_run(True)
    loop.triangle_aim = 0.5
    loop.turn(); loop.turn()
    assert dict(seen)["triangle"] == (0.12, -0.15) or np.allclose(dict(seen)["triangle"], (0.12, -0.15))     # halfway to the tip
    assert dict(seen)["hexagon"] is None
    seen.clear()
    loop.triangle_aim = 0.0
    world.append(triangle)
    loop.turn()
    assert seen[0][1] is None                                      # 0 = the model aims at the centre, as before


def test_trash_mode_takes_only_the_defective_pieces_one_after_the_other_then_stops(tmp_path, monkeypatch):
    world = [piece(1, (0.10, -0.10)), piece(2, (0.20, -0.10), conform=False), piece(3, (0.15, -0.20), conform=False)]
    loop, runner, state = controller(tmp_path, monkeypatch, world)
    loop.crosscheck = False
    state.request("trash")
    assert [p.conform for p in loop.queue_of(world)][:2] == [False, False]          # the defective ones come first in the queue
    assert loop.turn() == "ran" and state.wants_to_run()                              # a first one, and the mode goes on
    assert loop.turn() == "ran"
    assert loop.turn() == "idle" and not state.wants_to_run()                         # none left: stops
    assert sorted(n for n, _ in runner.calls) == [2, 3]                               # the conform piece was never touched
    assert "non conforme" in read_json(state.state_file, {})["message"]


def test_the_page_sends_the_trash_request_and_off(tmp_path):
    import urllib.request

    from robot_control.auto.web import start_in_thread

    server = start_in_thread(tmp_path, 0)
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        urllib.request.urlopen(urllib.request.Request(base + "/request", data=b'{"shape": "trash"}', method="POST"))
        assert AutoState(tmp_path).wanted() == "trash"
        urllib.request.urlopen(urllib.request.Request(base + "/off", data=b"{}", method="POST"))
        assert read_json(tmp_path / "control.json", {}) == {"run": False, "release": True}
    finally:
        server.shutdown()


def test_clearing_the_log_gives_the_set_aside_pieces_another_chance(tmp_path, monkeypatch):
    world = [piece(1, (0.10, -0.10), shape="triangle", colour="rouge")]
    loop, runner, state = controller(tmp_path, monkeypatch, world, fail={1})
    loop.crosscheck = False
    state.set_run(True)
    loop.run(stop_when_empty=True)
    assert [n for n, _ in runner.calls] == [1, 1]                  # two failures: the triangle is set aside
    assert loop.turn() == "idle" and "abandonnée" in read_json(state.state_file, {})["message"]
    state.set_run(True)
    state.request_clear()                                          # the page's « Effacer le journal »
    runner.fail = set()                                            # and this time the grasp works
    assert loop.turn() == "ran"
    assert [n for n, _ in runner.calls] == [1, 1, 1] and loop.delivered == 1
    saved = read_json(state.state_file, {})
    assert not any("échec" in line for line in saved["log"])       # the old log lines are gone
    assert any("Journal effacé" in line for line in saved["log"])
    assert not state.take_clear()                                  # one request, one clearing


def test_the_page_sends_clear_log(tmp_path):
    import urllib.request

    from robot_control.auto.web import start_in_thread

    server = start_in_thread(tmp_path, 0)
    try:
        urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{server.server_address[1]}/clear-log", data=b"{}", method="POST"))
        assert AutoState(tmp_path).take_clear()
    finally:
        server.shutdown()


def test_handle_stars_on_the_page_decides_whether_green_stars_are_looked_for(tmp_path, monkeypatch):
    import robot_control.auto.controller as module

    seen = []
    monkeypatch.setattr(module, "analyse", lambda *a, **k: seen.append(k.get("ignore_shapes")) or [])
    state = AutoState(tmp_path)
    loop = AutoController(FakeSource([]), FakeRunner([]), SCENE, state, ["case_1_1"], sleep=lambda s: None)
    live = {"max_attempts": 2, "tolerance": 0.2, "cases": {}, "stars": False}
    loop.live_settings = lambda: live
    loop.turn()
    live["stars"] = True
    loop.turn()
    assert seen == [frozenset({"star"}), frozenset()]


def test_a_triangle_gets_a_roll_to_reach_only_when_asked_on_the_page(tmp_path, monkeypatch):
    triangle = piece(1, (0.10, -0.15), shape="triangle", colour="rouge")
    triangle.orientation_deg = 40.0
    hexagon = piece(2, (0.20, -0.15), shape="hexagon")
    hexagon.orientation_deg = 40.0
    world = [triangle, hexagon]
    loop, runner, state = controller(tmp_path, monkeypatch, world)
    loop.crosscheck = False
    seen = []
    runner.run = lambda target, case: (seen.append((target.shape, target.roll_base)), world.remove(target), RunResult(True))[2]
    state.set_run(True)
    loop.triangle_roll = True
    loop.turn(); loop.turn()
    roll = dict(seen)
    assert roll["hexagon"] is None and roll["triangle"] is not None
    seen.clear()
    loop.triangle_roll = False
    world.append(triangle)
    loop.turn()
    assert seen[0][1] is None


def test_every_try_is_written_to_the_journal_of_tries_with_its_attempt_number(tmp_path, monkeypatch):
    import json

    world = [piece(1, (.10, -.10))]
    loop, runner, state = controller(tmp_path, monkeypatch, world)
    outcomes = [RunResult(False, "pince rouverte sans pièce, le bras est rentré au repos", 6.0, retryable=True,
                          details={"reason": "pince rouverte sans pièce", "grips": 1, "camera": None}),
                RunResult(True, seconds=14.0, details={"reason": None, "grips": 1, "camera": "pièce partie"})]

    def run(target, case):
        result = outcomes.pop(0)
        if result.success:
            world.clear()
        return result

    runner.run = run
    state.set_run(True)
    loop.turn()
    loop.turn()
    lines = [json.loads(line) for line in (tmp_path / "essais.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(l["attempt"], l["outcome"]) for l in lines] == [(1, "ratee"), (2, "prise")]
    assert lines[0]["reason"] == "pince rouverte sans pièce" and lines[1]["camera"] == "pièce partie"
    assert lines[0]["distance_mm"] > 0 and lines[0]["x_mm"] == 100.0


def test_reset_stats_preserves_history_attempts_and_destination(tmp_path, monkeypatch):
    loop, runner, state = controller(tmp_path, monkeypatch, [])
    loop.delivered, loop.trashed, loop.failed, loop.case_index = 4, 2, 3, 5
    loop.unconfirmed = 2
    loop.attempts.failed((.1, -.1))
    state.log('historique conservé')
    state.request_stats_reset()
    loop.turn()
    assert (loop.delivered, loop.trashed, loop.failed, loop.unconfirmed) == (0, 0, 0, 0)
    assert loop.case_index == 5 and loop.attempts.count((.1, -.1)) == 1
    assert any('historique conservé' in line for line in state.data['log'])
    loop.delivered = 1
    loop.turn()
    assert loop.delivered == 1


def test_stats_reset_endpoint_does_not_change_control_or_clear_log(tmp_path):
    import json, threading, urllib.request
    from robot_control.auto.web import serve
    from robot_control.auto.state import AutoState
    state = AutoState(tmp_path)
    state.set_run(False)
    state.log('conservé')
    before = state.control_file.read_bytes()
    server = serve(tmp_path, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        url = f'http://127.0.0.1:{server.server_address[1]}/reset-stats'
        request = urllib.request.Request(url, data=b'{}', headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(request) as response:
            assert response.status == 200
        assert state.take_stats_reset() and not state.take_stats_reset()
        assert state.control_file.read_bytes() == before and not state.take_clear()
    finally:
        server.shutdown()
        server.server_close()


def test_manual_validation_applies_only_to_unique_nearby_piece_and_one_attempt(tmp_path, monkeypatch):
    from robot_control.auto.state import write_json
    world = [piece(1, (.10, -.10), conform=False)]
    loop, runner, state = controller(tmp_path, monkeypatch, world)
    write_json(tmp_path / 'manual-validations.json', {'requests':[{'id':'one', 'shape':'hexagon', 'colour':'jaune',
               'x_mm':100, 'y_mm':-100, 'created':__import__('time').time()}]})
    def run(target, case):
        runner.calls.append((target.tag, case))
        world.clear()
        return RunResult(True)
    runner.run = run
    state.request('hexagon')
    loop.turn()
    assert len(runner.calls) == 1 and runner.calls[0][1] != 'poubelle'
    assert world == []  # runner removed the original physical piece
    assert any('opérateur' in line for line in state.data['log'])
    world[:] = [piece(2, (.10, -.10), conform=False)]
    state.request('hexagon')
    loop.turn()
    assert len(runner.calls) == 1


def test_manual_validation_does_not_follow_moved_or_ambiguous_piece(tmp_path, monkeypatch):
    from robot_control.auto.state import write_json
    import time
    for world in ([piece(1, (.13, -.10), conform=False)],
                  [piece(1, (.10, -.10), conform=False), piece(2, (.105, -.10), conform=False)]):
        loop, runner, state = controller(tmp_path, monkeypatch, world)
        write_json(tmp_path / 'manual-validations.json', {'requests':[{'id':'one', 'shape':'hexagon','colour':'jaune',
                   'x_mm':100,'y_mm':-100,'created':time.time()}]})
        state.request('hexagon')
        loop.turn()
        assert not runner.calls


@pytest.mark.parametrize('automatic,decision', [(False,True),(True,False)])
def test_manual_validation_endpoint_saves_matching_image_without_starting_robot(tmp_path, automatic, decision):
    import json, threading, urllib.request, urllib.error, time
    from types import SimpleNamespace
    from robot_control.auto.web import serve
    from robot_control.auto.state import AutoState
    state = AutoState(tmp_path)
    state.set_run(False)
    state.set(queue=[{'n':1,'shape':'triangle','colour':'rouge','conform':automatic,'raisons':['taille'],
                     'observation_id':'frame-one','etat':'attend','x_mm':100,'y_mm':-120}])
    snapshot={'image_id':'frame-one','captured_at':time.time(),'jpeg':b'image-exacte'}
    server=serve(tmp_path,0,observation=lambda:snapshot)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    def post(observed):
        request=urllib.request.Request(f'http://127.0.0.1:{server.server_address[1]}/validate-piece',
            data=json.dumps({'n':1,'observation_id':observed,'conform':decision}).encode(),headers={'Content-Type':'application/json'})
        return urllib.request.urlopen(request)
    try:
        with post('frame-one') as response: assert response.status==200
        record=json.loads((tmp_path/'manual-validations'/'labels.jsonl').read_text(encoding='utf-8'))
        assert record['raisons']==['taille'] and record['operator_conform'] is decision
        assert record['automatic_conform'] is automatic
        assert (tmp_path/'manual-validations'/record['image']).read_bytes()==b'image-exacte'
        assert not state.wants_to_run()
        with pytest.raises(urllib.error.HTTPError) as error: post('old-frame')
        assert error.value.code==409
        with pytest.raises(urllib.error.HTTPError): post('frame-one')
        assert len((tmp_path/'manual-validations'/'labels.jsonl').read_text().splitlines())==1
    finally:
        server.shutdown();server.server_close()


def test_operator_validation_carries_to_deposit_but_not_to_another_shape():
    from robot_control.auto.delivery import delivery_measurement
    deposited=piece(1,(.46,-.11),conform=False,shape='circle')
    assert not delivery_measurement([deposited],'case_1_1','circle',SCENE)['measurement_valid']
    assert delivery_measurement([deposited],'case_1_1','circle',SCENE,operator_validated=True)['measurement_valid']
    assert not delivery_measurement([deposited],'case_1_1','triangle',SCENE,operator_validated=True)['measurement_valid']

def test_operator_can_mark_a_conform_piece_as_defective(tmp_path, monkeypatch):
    from robot_control.auto.state import write_json
    import time
    world = [piece(1, (.10, -.10), conform=True)]
    loop, runner, state = controller(tmp_path, monkeypatch, world)
    write_json(tmp_path / 'manual-validations.json', {'requests':[{'id':'reject', 'shape':'hexagon',
        'colour':'jaune','x_mm':100,'y_mm':-100,'created':time.time(),'operator_conform':False}]})
    corrected = loop._manual_conformity(world)
    assert corrected[0].conform is False
    assert corrected[0].manual_automatic_conform is True
    assert world[0].conform is True
    def run(target, case):
        runner.calls.append((target.tag, case))
        world.clear()
        return RunResult(True)
    runner.run = run
    state.request('trash')
    loop.turn()
    assert len(runner.calls) == 1 and loop.trashed == 1
    assert any('→ poubelle' in line for line in state.data['log'])
    assert any('non conforme selon l’opérateur' in line for line in state.data['log'])

def test_pending_measurement_polls_without_two_second_rounding(tmp_path, monkeypatch):
    loop, runner, state = controller(tmp_path, monkeypatch, [])
    from types import SimpleNamespace
    sleeps=[]
    loop.turn=lambda:'stopped'
    loop.sleep=sleeps.append
    loop.coordinator=SimpleNamespace(awaiting=lambda:True)
    loop.run(max_turns=1)
    assert sleeps==[.1]


def test_latest_operator_decision_replaces_previous_on_same_piece(tmp_path, monkeypatch):
    from robot_control.auto.state import write_json
    import time
    world=[piece(1,(.10,-.10),conform=False)]
    loop, runner, state=controller(tmp_path,monkeypatch,world)
    common={'shape':'hexagon','colour':'jaune','x_mm':100,'y_mm':-100,'created':time.time()}
    write_json(tmp_path/'manual-validations.json',{'requests':[
        {**common,'id':'accept','operator_conform':True},{**common,'id':'reject','operator_conform':False}]})
    assert loop._manual_conformity(world)[0].conform is False
    assert list(loop._manual_pending)==['reject']

def test_first_verdict_stays_fixed_and_manual_decision_persists(tmp_path, monkeypatch):
    from robot_control.auto.state import write_json
    import time
    world=[piece(1,(.10,-.10),conform=True)]
    loop,runner,state=controller(tmp_path,monkeypatch,world)
    first=loop._stable_conformity(world)
    world[0].conform=False
    assert loop._stable_conformity(world)[0].conform is True
    write_json(tmp_path/'manual-validations.json',{'requests':[{'id':'reject','created':time.time(),
        'shape':'hexagon','colour':'jaune','x_mm':100,'y_mm':-100,'operator_conform':False}]})
    changed=loop._manual_conformity(loop._stable_conformity(world))
    assert changed[0].conform is False
    loop._manual_pending.clear()
    world[0].conform=True
    assert loop._stable_conformity(world)[0].conform is False
    world[0].centre_m=(.104,-.101)
    assert loop._stable_conformity(world)[0].centre_m==(.104,-.101)


def test_verdict_expires_after_absence_and_is_not_shared_between_nearby_pieces(tmp_path, monkeypatch):
    world=[piece(1,(.10,-.10),conform=True),piece(2,(.14,-.10),conform=False)]
    loop,runner,state=controller(tmp_path,monkeypatch,world)
    loop._stable_conformity(world)
    world[0].conform=False;world[1].conform=True
    assert [p.conform for p in loop._stable_conformity(world)]==[True,False]
    for _ in range(3):loop._stable_conformity([])
    assert [p.conform for p in loop._stable_conformity(world)]==[False,True]
