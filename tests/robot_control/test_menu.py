from robot_control.menu import run_menu


def _run(answers):
    calls = []
    inputs = iter(answers)
    run_menu(input_fn=lambda _prompt="": next(inputs), run_command=lambda argv: calls.append(argv) or 0)
    return calls


def test_quit_immediately():
    assert _run(["q"]) == []


def test_help_and_unknown_choices_run_nothing():
    assert _run(["h", "zzz", "q"]) == []


def test_install_this_pc():
    assert _run(["1", "q"]) == [["install"]]


def test_motor_tests_then_safety_check():
    assert _run(["2", "1", "q"]) == [["motors", "--id", "mon_bras_follower"]]
    assert _run(["2", "2", "q"]) == [["motors", "--id", "mon_bras_leader", "--leader"]]
    assert _run(["2", "3", "q"]) == [["check", "--id", "mon_bras_follower"]]


def test_cameras_identify_align_and_references():
    assert _run(["3", "1", "q"]) == [["cameras", "--auto"]]
    assert _run(["3", "2", "q"]) == [["cameras", "--align"]]
    assert _run(["3", "3", "q"]) == [["photo"]]
    assert _run(["3", "4", "TRIANGLE_1", "q"]) == [["cameras", "--references-from", "TRIANGLE_1"]]
    assert _run(["3", "5", "q"]) == [["cameras", "--capture-references"]]


def test_teleoperation():
    assert _run(["4", "q"]) == [["manual", "--follower-id", "mon_bras_follower", "--leader-id", "mon_bras_leader"]]


def test_recording_asks_name_and_instruction_and_defaults_to_no_display():
    calls = _run(["5", "CERCLE_1", "", "", "q"])
    assert calls == [["rec", "--follower-id", "mon_bras_follower", "--leader-id", "mon_bras_leader",
                      "--name", "CERCLE_1", "--task", "Pick the orange circle and place it in the exchange zone", "--no-display"]]


def test_recording_cleans_the_name_and_keeps_a_typed_instruction():
    calls = _run(["5", "HEX/2", "Pick the yellow hexagon", "o", "q"])
    assert calls == [["rec", "--follower-id", "mon_bras_follower", "--leader-id", "mon_bras_leader",
                      "--name", "HEX-2", "--task", "Pick the yellow hexagon"]]


def test_model_testing_and_results():
    assert _run(["6", "1", "q"]) == [["test-model", "--follower-id", "mon_bras_follower", "--leader-id", "mon_bras_leader"]]
    assert _run(["6", "2", "q"]) == [["results"]]


def test_data_and_training_entries():
    assert _run(["7", "1", "STAR_2", "3", "q"]) == [["visualize", "--name", "STAR_2", "--episode", "3"]]
    assert _run(["7", "2", "q"]) == [["prepare"]]
    assert _run(["7", "3", "q"]) == [["push"]]
    assert _run(["7", "4", "q"]) == [["train-commands"]]


def test_vision_photos_and_annotation():
    assert _run(["8", "1", "q"]) == [["photo", "--state", "bon"]]
    assert _run(["8", "2", "q"]) == [["photo", "--state", "defaut_couleur"]]
    assert _run(["8", "3", "q"]) == [["annotate"]]


def test_advanced_entries():
    assert _run(["9", "1", "q"]) == [["ports", "--follower-id", "mon_bras_follower", "--leader-id", "mon_bras_leader"]]
    assert _run(["9", "4", "q"]) == [["calibrate", "--id", "mon_bras_follower"]]
    assert _run(["9", "7", "q"]) == [["cameras", "--setup"]]
    assert _run(["9", "8", "q"]) == [["update"]]
