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


def test_pick_and_place_starts_without_display_by_default():
    assert _run(["6", "", "", "q"]) == [["rec", "--follower-id", "mon_bras_follower", "--leader-id", "mon_bras_leader",
                                         "--name", "triangle_good", "--no-display"]]


def test_pick_and_place_cleans_the_name_and_can_show_cameras():
    assert _run(["6", "HEX_YELLOW_10/5/2026", "o", "q"]) == [["rec", "--follower-id", "mon_bras_follower",
                                                              "--leader-id", "mon_bras_leader", "--name", "HEX_YELLOW_10-5-2026"]]


def test_annotate_entry():
    assert _run(["5", "q"]) == [["annotate"]]


def test_hugging_face_entry():
    assert _run(["8", "q"]) == [["push"]]


def test_install_calibrations_in_configuration():
    assert _run(["3", "7", "q"]) == [["calibrations"]]


def test_camera_setup_in_configuration():
    assert _run(["3", "6", "q"]) == [["cameras", "--setup"]]


def test_replay_entry():
    assert _run(["7", "hexagone", "3", "q"]) == [["visualize", "--name", "hexagone", "--episode", "3"]]


def test_removed_entries_do_nothing():
    assert _run(["9", "q"]) == []
