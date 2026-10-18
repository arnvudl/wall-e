from robot_control.modes.record import build_record_command, cameras_option


def test_cameras_option_names_and_indexes():
    option = cameras_option({"trepied": 1, "statif": 2})
    assert "trepied: {type: opencv, index_or_path: 1, width: 640, height: 360, fps: 30}" in option
    assert "statif: {type: opencv, index_or_path: 2" in option
    assert option.startswith("{ ") and option.endswith(" }")


def test_build_record_command_contains_all_arguments():
    command = build_record_command(
        follower_port="COM7", leader_port="COM6",
        follower_id="f", leader_id="l",
        cameras={"trepied": 1}, dataset_name="triangle_good",
        task="Prendre le triangle", num_episodes=10,
    )
    assert "--robot.port=COM7" in command
    assert "--teleop.port=COM6" in command
    assert "--dataset.repo_id=helmo-ia/so101_triangle_good" in command
    assert "--dataset.num_episodes=10" in command
    assert "--dataset.push_to_hub=false" in command
    assert "--resume=true" not in command


def test_build_record_command_resume():
    command = build_record_command("COM7", "COM6", "f", "l", {"a": 0}, "x", "t", 5, resume=True)
    assert "--resume=true" in command


def test_cameras_option_can_pin_backend_and_compressed_format():
    option = cameras_option({"statif": 2}, backend="DSHOW", fourcc="MJPG")
    assert "backend: DSHOW" in option
    assert "fourcc: MJPG" in option


def test_record_command_passes_backend_to_every_camera():
    command = build_record_command(
        "COM7", "COM6", "f", "l", {"a": 1, "b": 2}, "x", "t", 1, camera_backend="DSHOW",
    )
    cameras = next(part for part in command if part.startswith("--robot.cameras="))
    assert cameras.count("backend: DSHOW") == 2


def test_camera_setup_saves_the_three_named_views(monkeypatch, tmp_path):
    import json

    from robot_control.modes import record

    monkeypatch.setattr(record, "run_cameras", lambda: 0)
    answers = iter(["2", "1", "3"])
    assert record.run_cameras_setup(tmp_path / "cameras.json", input_fn=lambda _p="": next(answers)) == 0
    assert json.loads((tmp_path / "cameras.json").read_text()) == {"globale": 2, "gauche": 1, "droite": 3}
