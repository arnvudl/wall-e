from robot_control.hardware.camera_store import load_cameras, save_cameras


def test_missing_file_gives_empty(tmp_path):
    assert load_cameras(tmp_path / "cameras.json") == {}


def test_round_trip(tmp_path):
    path = tmp_path / "sub" / "cameras.json"
    save_cameras(path, {"trepied": 1, "statif": 2})
    assert load_cameras(path) == {"trepied": 1, "statif": 2}
