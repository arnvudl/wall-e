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


def test_the_next_chunk_is_asked_late_enough_to_overlap_but_early_enough_not_to_run_dry():
    command = client_command("m", "COM7", "f", {"dessus": 1}, None, "cuda", "Pick the piece", 8080)
    threshold = float(next(a for a in command if a.startswith("--chunk_size_threshold=")).split("=")[1])
    # Offline replay (inference 0.45 s = 14 steps of a 50-action chunk): 0.5 runs dry at 25 actions, 0.7 does not.
    assert 0.6 <= threshold < 1.0


def test_the_client_that_is_launched_exists_and_installs_the_ramp_blend():
    from robot_control.modes.async_inference import CLIENT_SCRIPT

    assert CLIENT_SCRIPT.is_file()
    assert "install_ramp_blend" in CLIENT_SCRIPT.read_text(encoding="utf-8")


def test_the_new_chunk_takes_over_gradually_on_the_overlap():
    from robot_control.modes.async_inference import ramp_merge

    old = {t: 0.0 for t in range(10, 20)}               # still queued
    new = {t: 100.0 for t in range(8, 30)}              # the chunk that just arrived
    merged = ramp_merge(old, new, latest=9)
    overlap = [merged[t] for t in range(10, 20)]
    assert overlap == sorted(overlap)                    # the weight of the new chunk only grows
    assert 0 < overlap[0] < 20 and 80 < overlap[-1] < 100  # starts near the old actions, ends near the new ones
    assert all(merged[t] == 100.0 for t in range(20, 30))


def test_actions_already_played_are_dropped_and_missing_ones_are_added():
    from robot_control.modes.async_inference import ramp_merge

    merged = ramp_merge({5: 1.0}, {3: 9.0, 4: 9.0, 5: 9.0, 6: 9.0}, latest=4)
    assert set(merged) == {5, 6} and merged[6] == 9.0 and merged[5] != 1.0


def test_the_ramp_replaces_the_blend_of_a_lerobot_client():
    from queue import Queue
    from threading import Lock

    from lerobot.async_inference.helpers import TimedAction

    from robot_control.modes.async_inference import install_ramp_blend

    class Client:
        def __init__(self):
            self.action_queue = Queue()
            self.action_queue_lock = Lock()
            self.latest_action_lock = Lock()
            self.latest_action = 9

        def _aggregate_action_queues(self, incoming, aggregate_fn=None):
            raise AssertionError("the original blend must not run")

    install_ramp_blend(Client)
    client = Client()
    for t in range(10, 15):
        client.action_queue.put(TimedAction(timestamp=0.0, timestep=t, action=0.0))
    client._aggregate_action_queues([TimedAction(timestamp=1.0, timestep=t, action=100.0) for t in range(9, 20)])

    got = {a.get_timestep(): a.get_action() for a in list(client.action_queue.queue)}
    assert sorted(got) == list(range(10, 20))
    assert 0 < got[10] < got[14] < 100 and got[15] == 100.0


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
