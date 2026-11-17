from robot_control.menu import run_menu

FOLLOWER = ["--follower-id", "mon_bras_follower", "--leader-id", "mon_bras_leader"]


def _run(answers, codes=None):
    calls = []
    inputs = iter(answers)
    codes = dict(codes or {})

    def run_command(argv):
        calls.append(argv)
        return codes.get(argv[0], 0)

    run_menu(input_fn=lambda _prompt="": next(inputs), run_command=run_command)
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


def test_launch_checks_the_arm_aligns_the_cameras_photographs_the_empty_cell_then_starts():
    assert _run(["1", "", "q"]) == [
        ["motors", "--id", "mon_bras_follower"],
        ["check", "--id", "mon_bras_follower"],
        ["cameras", "--align"],
        ["vide"],
        ["auto", *FOLLOWER],
    ]


def test_launch_can_keep_the_old_empty_cell_photo_and_stops_if_the_new_one_fails():
    assert _run(["1", "s", "q"])[-2:] == [["cameras", "--align"], ["auto", *FOLLOWER]]
    calls = _run(["1", "", "q"], codes={"vide": 1})
    assert calls[-1] == ["vide"]                                   # a failed photo: the cell does not start on a stale background without being told


def test_launch_stops_at_the_first_failure_and_does_not_start():
    assert _run(["1", "", "q"], codes={"check": 1}) == [
        ["motors", "--id", "mon_bras_follower"],
        ["check", "--id", "mon_bras_follower"],
    ]


def test_camera_calibration_menu():
    assert _run(["2", "1", "q"]) == [["cameras", "--align"]]
    assert _run(["2", "2", "q"]) == [["vide"]]
    assert _run(["2", "3", "q"]) == [["photo"]]
    assert _run(["2", "4", "q"]) == [["cameras", "--auto"]]


def test_annotation_menu():
    assert _run(["3", "1", "q"]) == [["photo", "--guide", "etoile"]]
    assert _run(["3", "2", "q"]) == [["photo", "--scene"]]
    assert _run(["3", "3", "q"]) == [["annotate"]]


def test_more_menu():
    assert _run(["4", "1", "q"]) == [["manual", *FOLLOWER]]
    assert _run(["4", "2", "q"]) == [["install"]]


def test_advanced_settings():
    assert _run(["4", "3", "1", "q"]) == [["ports", *FOLLOWER]]
    assert _run(["4", "3", "2", "q"]) == [["motors", "--id", "mon_bras_follower"]]
    assert _run(["4", "3", "4", "q"]) == [["check", "--id", "mon_bras_follower"]]
    assert _run(["4", "3", "7", "q"]) == [["calibrate", "--id", "mon_bras_follower"]]
    assert _run(["4", "3", "10", "q"]) == [["cameras", "--setup"]]
    assert _run(["4", "3", "11", "q"]) == [["cameras", "--capture-references"]]
    assert _run(["4", "3", "12", "q"]) == [["update"]]


def test_the_menu_is_short_shows_no_command_line_and_has_no_training_entry(capsys):
    _run(["1", "", "q"])
    out = capsys.readouterr().out
    assert "$ so101" not in out and "so101 " not in out.replace("`so101", "")
    entries = [line for line in out.splitlines() if line.strip()[:2] in {f"{i}." for i in range(1, 10)}]
    main = entries[:4]
    assert [line.split(".", 1)[1].strip() for line in main] == ["Lancer la cellule", "Calibrer les caméras", "Annoter", "Plus"]
    assert not any(word in out for word in ("Enregistrer", "Entraîn", "Hugging Face"))
