from robot_control.modes.record import build_record_command, cameras_option


def test_cameras_option_names_and_indexes():
    option = cameras_option({"trepied": 1, "statif": 2})
    assert "trepied: {type: opencv, index_or_path: 1, width: 640, height: 480, fps: 30}" in option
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
