from robot_control.menu import run_menu

FOLLOWER = ["--follower-id", "mon_bras_follower", "--leader-id", "mon_bras_leader"]


def _run(answers, codes=None, counts=None):
    calls = []
    inputs = iter(answers)
    codes = dict(codes or {})

    def run_command(argv):
        calls.append(argv)
        return codes.get(argv[0], 0)

    run_menu(input_fn=lambda _prompt="": next(inputs), run_command=run_command, count=lambda name: (counts or {}).get(name, 0))
    return calls


def test_each_command_runs_in_its_own_process_so_ports_are_always_released():
    import sys

    from robot_control.menu import run_in_subprocess

    seen = []
    code = run_in_subprocess(["check", "--id", "x"], call=lambda command: seen.append(command) or 3)
    assert code == 3
    assert seen == [[sys.executable, "-m", "robot_control.cli", "check", "--id", "x"]]


def test_quit_immediately():
    assert _run(["q"]) == []


def test_help_and_unknown_choices_run_nothing():
    assert _run(["h", "zzz", "q"]) == []


def test_prepare_session_chains_motors_check_and_cameras():
    assert _run(["1", "q"]) == [
        ["motors", "--id", "mon_bras_follower"],
        ["motors", "--id", "mon_bras_leader", "--leader"],
        ["check", "--id", "mon_bras_follower"],
        ["cameras", "--align"],
    ]


def test_prepare_session_stops_at_the_first_failure():
    assert _run(["1", "q"], codes={"check": 1}) == [
        ["motors", "--id", "mon_bras_follower"],
        ["motors", "--id", "mon_bras_leader", "--leader"],
        ["check", "--id", "mon_bras_follower"],
    ]


def test_recording_a_plan_step_uses_its_name_and_instruction():
    calls = _run(["2", "1", "", "q"])
    assert calls == [["rec", *FOLLOWER, "--name", "HEX_V2",
                      "--task", "Pick the yellow hexagon", "--no-display"]]


def test_recording_a_trash_step():
    calls = _run(["2", "5", "", "q"])
    assert calls[0][calls[0].index("--name") + 1] == "POUBELLE_V2"
    assert calls[0][calls[0].index("--task") + 1] == "Trash the defective piece"


def test_failed_episodes_are_taken_out_of_a_recording():
    assert _run(["2", "x", "POUBELLE_V2", "4 10", "q"]) == [["retirer", "POUBELLE_V2", "4", "10"]]
    assert _run(["2", "x", "POUBELLE_V2", "", "q"]) == []


def test_recording_another_name_cleans_it_and_keeps_a_typed_instruction():
    calls = _run(["2", "a", "HEX/2", "Pick the yellow hexagon", "o", "q"])
    assert calls == [["rec", *FOLLOWER, "--name", "HEX-2", "--task", "Pick the yellow hexagon"]]


def test_model_testing_and_results():
    assert _run(["3", "1", "q"]) == [["test-model", *FOLLOWER]]
    assert _run(["3", "2", "q"]) == [["results"]]


def test_a_kept_trial_opens_in_rerun_the_latest_by_default():
    assert _run(["3", "3", "", "q"]) == [["rerun", "ouvrir"]]
    assert _run(["3", "3", '"C:/essais/a.rrd"', "q"]) == [["rerun", "ouvrir", "C:/essais/a.rrd"]]


def test_an_episode_opens_in_rerun_alone_or_next_to_the_twin():
    assert _run(["4", "1", "STAR_V2", "3", "q"]) == [["rerun", "episode", "STAR_V2", "3"]]
    assert _run(["4", "2", "HEX_V2", "", "q"]) == [["rerun", "episode", "HEX_V2", "0", "--jumeau"]]


def test_the_quality_check_can_open_the_catalog():
    assert _run(["4", "3", "", "q"]) == [["rerun", "qualite"]]
    assert _run(["4", "3", "o", "q"]) == [["rerun", "qualite", "--catalogue"]]


def test_data_and_training_entries():
    assert _run(["4", "4", "q"]) == [["prepare"]]
    assert _run(["4", "7", "q"]) == [["push"]]
    assert _run(["4", "8", "q"]) == [["train-commands"]]


def test_the_v2_target_data_is_built_from_a_prepared_dataset():
    assert _run(["4", "5", "formes_v2", "q"]) == [["cible", "formes_v2"]]
    assert _run(["4", "5", "", "q"]) == [["cible", "formes_v2"]]


def test_drop_paths_come_from_the_demonstrations():
    assert _run(["4", "6", "q"]) == [["depose"]]


def test_more_menu():
    assert _run(["5", "1", "q"]) == [["manual", *FOLLOWER]]
    assert _run(["5", "2", "1", "q"]) == [["cameras", "--auto"]]
    assert _run(["5", "2", "3", "q"]) == [["photo"]]
    assert _run(["5", "2", "4", "q"]) == [["cameras", "--capture-references"]]
    assert _run(["5", "3", "1", "q"]) == [["photo", "--state", "bon"]]
    assert _run(["5", "3", "3", "q"]) == [["annotate"]]
    assert _run(["5", "4", "q"]) == [["install"]]
    assert _run(["5", "5", "1", "q"]) == [["motors", "--id", "mon_bras_follower"]]
    assert _run(["5", "5", "3", "q"]) == [["check", "--id", "mon_bras_follower"]]


def test_advanced_settings():
    assert _run(["5", "6", "1", "q"]) == [["ports", *FOLLOWER]]
    assert _run(["5", "6", "4", "q"]) == [["calibrate", "--id", "mon_bras_follower"]]
    assert _run(["5", "6", "7", "q"]) == [["cameras", "--setup"]]
    assert _run(["5", "6", "8", "q"]) == [["update"]]


def test_the_empty_cell_is_photographed_before_v2_trials():
    assert _run(["3", "4", "q"]) == [["vide"]]
