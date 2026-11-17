import json

import numpy as np

from robot_control.auto.recorder import Recorder


def obs(value):
    return {"observation.state": np.full(6, value, np.float32),
            "observation.images.dessus": np.full((8, 8, 3), value, np.uint8),
            "observation.images.pc": np.full((8, 8, 3), value, np.uint8)}


def test_a_recording_waits_in_pending_with_states_orders_and_pictures_every_other_tick(tmp_path):
    recorder = Recorder(tmp_path, every=2)
    identifier = recorder.start({"model": "m"})
    for tick in range(5):
        recorder.add(obs(tick), np.full(6, tick + 0.5), phase="modele", task="Pick the yellow hexagon")
    info = recorder.stop()
    folder = tmp_path / "_pending" / identifier
    episode = json.loads((folder / "episode.json").read_text(encoding="utf-8"))
    assert info["ticks"] == 5 and info["images"] == 3 and info["dropped"] == 0
    assert [row["image"] for row in episode["rows"]] == [0, None, 1, None, 2]
    assert episode["rows"][4]["state"] == [4.0] * 6 and episode["rows"][4]["action"] == [4.5] * 6
    assert episode["meta"]["model"] == "m" and episode["rows"][0]["task"] == "Pick the yellow hexagon"
    assert sorted(p.name for p in (folder / "images" / "pc").iterdir()) == ["000000.jpg", "000001.jpg", "000002.jpg"]
    assert (folder / "images" / "dessus" / "000000.jpg").is_file()


def test_nothing_is_recorded_when_not_started(tmp_path):
    recorder = Recorder(tmp_path)
    recorder.add(obs(1), np.zeros(6))
    assert not recorder.active and not (tmp_path / "_pending").exists()


def test_keep_moves_the_recording_and_delete_goes_to_the_recycle_bin(tmp_path):
    recycled = []
    recorder = Recorder(tmp_path, recycle=recycled.append)
    first = recorder.start()
    recorder.add(obs(1), np.zeros(6))
    recorder.stop()
    kept = recorder.keep(first)
    assert kept == tmp_path / first and (kept / "episode.json").is_file() and not (tmp_path / "_pending" / first).exists()
    import time

    time.sleep(1.1)                                               # identifiers are timestamps to the second
    second = recorder.start()
    recorder.add(obs(2), np.zeros(6))
    recorder.stop()
    recorder.delete(second)
    assert recycled == [tmp_path / "_pending" / second]            # never an outright deletion


def test_events_are_kept_with_their_tick_and_nothing_is_noted_when_not_recording(tmp_path):
    recorder = Recorder(tmp_path, every=1)
    recorder.note({"event": "piece"})                               # not started: nothing
    identifier = recorder.start()
    recorder.add(obs(1), np.zeros(6))
    recorder.add(obs(2), np.zeros(6))
    recorder.note({"event": "piece", "shape": "hexagon", "centre_mm": [110.0, -170.0]})
    recorder.add(obs(3), np.zeros(6))
    recorder.stop()
    episode = json.loads((tmp_path / "_pending" / identifier / "episode.json").read_text(encoding="utf-8"))
    assert episode["events"] == [{"tick": 2, "event": "piece", "shape": "hexagon", "centre_mm": [110.0, -170.0]}]
