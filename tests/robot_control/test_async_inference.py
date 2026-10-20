import types

from robot_control.modes.async_inference import client_command, scale_flow_noise, server_command


def test_the_server_command_starts_our_launcher_with_the_chosen_address(tmp_path):
    command = server_command("python.exe", "scripts/policy_server.py", host="localhost", port=8080, fps=30)
    assert command[:2] == ["python.exe", "scripts/policy_server.py"]
    assert "--host=localhost" in command and "--port=8080" in command and "--fps=30" in command


def test_the_client_command_names_the_cameras_the_way_the_model_expects():
    command = client_command(
        policy_repo="Wall-E-Romo/smolvla_v2",
        follower_port="COM7",
        follower_id="mon_bras_follower",
        cameras={"dessus": 1, "pc": 0, "paysage": 2},
        camera_backend=None,
        device="cuda",
        task="Pick the red triangle",
        port=8080,
    )
    assert "--policy_type=smolvla" in command
    assert "--pretrained_name_or_path=Wall-E-Romo/smolvla_v2" in command
    assert "--server_address=localhost:8080" in command
    assert "--task=Pick the red triangle" in command
    assert "--actions_per_chunk=50" in command
    # No rename map on this path: the cameras are given their model names (camera1..camera3) directly.
    cameras = next(a for a in command if a.startswith("--robot.cameras="))
    assert "camera1: {type: opencv, index_or_path: 1" in cameras
    assert "camera2: {type: opencv, index_or_path: 0" in cameras
    assert "camera3: {type: opencv, index_or_path: 2" in cameras
    assert "dessus" not in cameras


def test_chunks_are_fused_and_the_next_one_is_asked_before_the_queue_is_empty():
    command = client_command("m", "COM7", "f", {"dessus": 1}, None, "cuda", "Pick the piece", 8080)
    assert "--aggregate_fn_name=weighted_average" in command
    threshold = float(next(a for a in command if a.startswith("--chunk_size_threshold=")).split("=")[1])
    assert 0.0 < threshold < 1.0


def test_flow_noise_can_be_divided_without_touching_the_rest():
    calls = []

    def sample_noise(shape, device):
        calls.append((shape, device))
        return _Tensor(4.0)

    module = types.SimpleNamespace(sample_noise=sample_noise)
    scale_flow_noise(module, 0.5)
    result = module.sample_noise((1, 2), "cpu")
    assert result.value == 2.0 and calls == [((1, 2), "cpu")]


def test_a_scale_of_one_leaves_the_module_alone():
    original = lambda shape, device: None  # noqa: E731
    module = types.SimpleNamespace(sample_noise=original)
    scale_flow_noise(module, 1.0)
    assert module.sample_noise is original


class _Tensor:
    def __init__(self, value):
        self.value = value

    def __mul__(self, factor):
        return _Tensor(self.value * factor)


def test_waiting_for_the_server_returns_true_once_the_port_answers():
    import socket

    from robot_control.modes.async_inference import wait_for_port

    with socket.socket() as listener:
        listener.bind(("localhost", 0))
        listener.listen()
        assert wait_for_port("localhost", listener.getsockname()[1], timeout_s=2.0)
    assert not wait_for_port("localhost", 1, timeout_s=0.3)
