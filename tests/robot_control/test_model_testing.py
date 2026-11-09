import pytest

from robot_control.modes.evaluation import append_trial, bootstrap_interval, format_summary, summarize, wilson_interval
from robot_control.modes.test_model import camera_mismatch, rollout_command

CAMS = {"globale": 1, "gauche": 3, "droite": 2}


def test_bootstrap_interval_is_wide_with_ten_trials():
    low, high = bootstrap_interval(7, 10)
    assert 0.3 < low < 0.5 and 0.9 < high <= 1.0


def test_bootstrap_interval_narrows_with_more_trials():
    low10, high10 = bootstrap_interval(7, 10)
    low100, high100 = bootstrap_interval(70, 100)
    assert (high100 - low100) < (high10 - low10)


def test_bootstrap_collapses_at_ten_out_of_ten_but_wilson_does_not():
    assert bootstrap_interval(10, 10) == (1.0, 1.0)
    low, high = wilson_interval(10, 10)
    assert 0.70 < low < 0.75 and high == pytest.approx(1.0)


def test_wilson_interval_for_seven_out_of_ten():
    low, high = wilson_interval(7, 10)
    assert low == pytest.approx(0.397, abs=0.005) and high == pytest.approx(0.892, abs=0.005)


def test_wilson_interval_without_trials():
    assert wilson_interval(0, 0) == (0.0, 0.0)


def test_trials_are_logged_and_summarized(tmp_path):
    path = tmp_path / "eval.csv"
    for success in (True, True, False):
        append_trial(path, "act_v1", "", success)
    append_trial(path, "pi05_v1", "Pick the green star", True)
    lines = summarize(path)
    assert [(l["model"], l["successes"], l["trials"]) for l in lines] == [("act_v1", 2, 3), ("pi05_v1", 1, 1)]
    assert "2/3 réussis" in format_summary(lines)


def test_summary_shows_the_wilson_interval_and_the_bootstrap(tmp_path):
    path = tmp_path / "eval.csv"
    for success in [True] * 7 + [False] * 3:
        append_trial(path, "act_v1", "", success)
    text = format_summary(summarize(path))
    assert "7/10 réussis = 70 %" in text
    assert "intervalle 95 % : 40–89 %" in text and "bootstrap 40–100 %" in text


def test_act_rollout_on_cpu_has_no_task_nor_bfloat16():
    command = rollout_command("Wall-E-Romo/act_v1", "act", "COM7", "f", CAMS, "DSHOW", "cpu", duration_s=30)
    assert "--policy.path=Wall-E-Romo/act_v1" in command
    assert "--duration=30" in command
    assert not any(part.startswith("--task") or "dtype" in part for part in command)
    cameras = next(part for part in command if part.startswith("--robot.cameras="))
    assert cameras.count("backend: DSHOW") == 3


def test_pi05_on_gpu_runs_in_bfloat16_with_its_instruction_and_rtc():
    command = rollout_command("Wall-E-Romo/pi05_v1", "pi05", "COM7", "f", CAMS, "DSHOW", "cuda",
                              task="Pick the green star", rtc=True)
    assert "--policy.dtype=bfloat16" in command
    assert "--task=Pick the green star" in command
    assert "--inference.type=rtc" in command


def test_rename_map_is_passed_for_models_trained_with_other_camera_names():
    rename = {"observation.images.globale": "observation.images.camera1"}
    command = rollout_command("x/smolvla", "smolvla", "COM7", "f", {"globale": 1}, None, "cuda", task="t", rename_map=rename)
    assert '--rename_map={"observation.images.globale": "observation.images.camera1"}' in command


def test_dagger_records_corrections_with_the_recording_video_settings():
    command = rollout_command("x/act", "act", "COM7", "f", CAMS, None, "cpu", task="t", strategy="dagger",
                              leader_port="COM6", leader_id="l", dataset_name="corrections_v1", num_episodes=15)
    assert "--strategy.type=dagger" in command and "--teleop.port=COM6" in command
    assert "--dataset.repo_id=helmo-ia/so101_corrections_v1" in command
    assert "--dataset.rgb_encoder.vcodec=h264" in command
    assert not any(part.startswith("--duration") for part in command)


def test_dagger_without_leader_is_refused():
    with pytest.raises(ValueError):
        rollout_command("x/act", "act", "COM7", "f", CAMS, None, "cpu", strategy="dagger")


def test_camera_mismatch_lists_what_this_pc_cannot_provide():
    model = ["observation.images.trepied", "observation.images.statif"]
    assert camera_mismatch(model, None, CAMS) == sorted(model)
    assert camera_mismatch(["observation.images.globale"], None, CAMS) == []


def test_a_traced_trial_runs_lerobot_rollout_through_the_rerun_script(tmp_path):
    from robot_control.modes.test_model import TRACE_SCRIPT, traced_rollout_argv

    argv = traced_rollout_argv("python.exe", tmp_path / "essai.rrd", ["--policy.path=x", "--duration=40"])
    assert argv[:2] == ["python.exe", str(TRACE_SCRIPT)]
    assert argv[2:5] == ["--rrd", str(tmp_path / "essai.rrd"), "--"]
    assert argv[5:] == ["--policy.path=x", "--duration=40"]
    assert "--viewer" in traced_rollout_argv("python.exe", tmp_path / "e.rrd", [], viewer=True)


def test_each_trial_file_is_named_after_the_model_and_the_time_then_its_result(tmp_path):
    from datetime import datetime

    from robot_control.modes.test_model import mark_trial, trial_file

    path = trial_file(tmp_path, "smolvla_formes_v2", datetime(2026, 11, 9, 14, 3, 7))
    assert path == tmp_path / "smolvla_formes_v2_20261109-140307.rrd"
    path.write_bytes(b"x")
    marked = mark_trial(path, "r")
    assert marked.name == "smolvla_formes_v2_20261109-140307_reussi.rrd" and marked.is_file() and not path.exists()
    assert mark_trial(tmp_path / "absent.rrd", "e") is None


def test_a_v2_trial_runs_lerobot_rollout_through_the_v2_script(tmp_path):
    from robot_control.modes.test_model import V2_SCRIPT, v2_rollout_argv

    argv = v2_rollout_argv("python.exe", "case_2_1", ["--policy.path=x"], rrd=tmp_path / "e.rrd")
    assert argv == ["python.exe", str(V2_SCRIPT), "--case", "case_2_1", "--rrd", str(tmp_path / "e.rrd"), "--", "--policy.path=x"]
    assert "--rrd" not in v2_rollout_argv("python.exe", "case_1_1", [])
