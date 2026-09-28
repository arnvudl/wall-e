from robot_control.menu import run_menu


def _run(answers):
    calls = []
    inputs = iter(answers)
    run_menu(input_fn=lambda _prompt="": next(inputs), run_command=lambda argv: calls.append(argv) or 0)
    return calls


def test_quit_immediately():
    assert _run(["q"]) == []


def test_motor_test_menu_runs_motors_scan_for_follower():
    calls = _run(["1", "1", "q"])
    assert calls == [["motors", "--id", "mon_bras_follower"]]


def test_teleoperation_runs_manual_with_default_ids():
    calls = _run(["2", "q"])
    assert calls == [["manual", "--follower-id", "mon_bras_follower", "--leader-id", "mon_bras_leader"]]


def test_help_does_not_run_anything():
    assert _run(["h", "q"]) == []


def test_invalid_choice_is_ignored():
    assert _run(["zzz", "q"]) == []


def test_configuration_ports():
    calls = _run(["3", "1", "q"])
    assert calls == [["ports", "--follower-id", "mon_bras_follower", "--leader-id", "mon_bras_leader"]]


def test_photo_mode_entry():
    assert _run(["4", "q"]) == [["photo"]]


def test_pick_and_place_entry_uses_defaults():
    assert _run(["6", "", "", "", "q"]) == [["pickplace", "--follower-id", "mon_bras_follower", "--leader-id", "mon_bras_leader",
                                              "--name", "triangle_good", "--positions", "5", "--episodes", "10"]]


def test_pick_and_place_small_trial():
    assert _run(["6", "mini_test", "2", "5", "q"]) == [["pickplace", "--follower-id", "mon_bras_follower", "--leader-id", "mon_bras_leader",
                                                        "--name", "mini_test", "--positions", "2", "--episodes", "5"]]


def test_annotate_entry():
    assert _run(["5", "q"]) == [["annotate"]]


def test_camera_setup_in_configuration():
    assert _run(["3", "7", "q"]) == [["cameras", "--setup"]]


def test_free_record_uses_saved_cameras():
    calls = _run(["7", "2", "", "", "", "q"])
    assert calls == [["record", "--follower-id", "mon_bras_follower", "--leader-id", "mon_bras_leader",
                      "--name", "triangle_good", "--episodes", "10"]]
