from robot_control.modes.pickplace import dataset_exists, run_pickplace


def _run(answers, existing=False, tmp_path=None, code=0):
    calls = []
    inputs = iter(answers)
    result = run_pickplace(
        record_series=lambda episodes, resume: calls.append((episodes, resume)) or code,
        dataset_exists=lambda: existing,
        journal_path=tmp_path / "journal.txt",
        positions=3,
        episodes_per_position=10,
        input_fn=lambda _prompt="": next(inputs),
    )
    return calls, result


def test_first_series_starts_dataset_then_resumes(tmp_path):
    calls, _ = _run(["", "", ""], tmp_path=tmp_path)
    assert calls == [(10, False), (10, True), (10, True)]


def test_existing_dataset_resumes_from_first_series(tmp_path):
    calls, _ = _run(["", "", ""], existing=True, tmp_path=tmp_path)
    assert calls[0] == (10, True)


def test_quit_between_positions_stops(tmp_path):
    calls, _ = _run(["", "q"], tmp_path=tmp_path)
    assert calls == [(10, False)]


def test_failed_series_stops_and_is_journaled(tmp_path):
    calls, result = _run([""], tmp_path=tmp_path, code=1)
    assert len(calls) == 1 and result == 1
    assert "position 1" in (tmp_path / "journal.txt").read_text(encoding="utf-8")


def test_journal_records_each_series(tmp_path):
    _run(["", "", ""], tmp_path=tmp_path)
    lines = (tmp_path / "journal.txt").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 3 and "position 2" in lines[1]


def test_dataset_exists_checks_home(tmp_path):
    (tmp_path / "helmo-ia" / "so101_x").mkdir(parents=True)
    assert dataset_exists("x", home=tmp_path)
    assert not dataset_exists("y", home=tmp_path)
