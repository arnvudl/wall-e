from robot_control.modes.rec import EpisodeResult, run_rec_menu


class _FakeRecorder:
    def __init__(self, results=None, error=None):
        self.episode_count = 0
        self.dataset_label = "test_prof"
        self.calls = 0
        self._results = list(results or [])
        self._error = error

    def record_episode(self):
        self.calls += 1
        if self._error:
            raise self._error
        result = self._results.pop(0) if self._results else EpisodeResult("saved", 12.0)
        if result.status == "saved":
            self.episode_count += 1
        return result


def _run(answers, recorder):
    inputs = iter(answers)
    run_rec_menu(recorder, input_fn=lambda _prompt="": next(inputs))
    return recorder


def test_quit_does_not_record():
    assert _run(["3"], _FakeRecorder()).calls == 0


def test_one_starts_an_episode_and_counts_it():
    recorder = _run(["1", "3"], _FakeRecorder())
    assert recorder.calls == 1
    assert recorder.episode_count == 1


def test_several_episodes_in_a_row():
    recorder = _run(["1", "1", "1", "3"], _FakeRecorder())
    assert recorder.episode_count == 3


def test_discarded_episode_is_not_counted():
    recorder = _run(["1", "3"], _FakeRecorder([EpisodeResult("discarded", 5.0)]))
    assert recorder.calls == 1
    assert recorder.episode_count == 0


def test_two_outside_an_episode_only_explains(capsys):
    recorder = _run(["2", "3"], _FakeRecorder())
    assert recorder.calls == 0
    assert "aucun épisode" in capsys.readouterr().out.lower()


def test_unknown_choice_is_ignored():
    assert _run(["zzz", "3"], _FakeRecorder()).calls == 0


def test_error_during_an_episode_ends_the_session_cleanly(capsys):
    recorder = _FakeRecorder(error=RuntimeError("moteur en surcharge"))
    _run(["1"], recorder)
    assert recorder.calls == 1
    assert "moteur en surcharge" in capsys.readouterr().out


def test_clean_dataset_name_replaces_characters_that_break_paths():
    from robot_control.modes.rec import clean_dataset_name

    assert clean_dataset_name("HEX_YELLOW_10/5/2026") == "HEX_YELLOW_10-5-2026"
    assert clean_dataset_name(" hexagone jaune ") == "hexagone_jaune"
    assert clean_dataset_name("ok_name-2") == "ok_name-2"
    assert clean_dataset_name("///") == ""


def test_fast_encoding_for_new_or_h264_datasets_only():
    from robot_control.modes.rec import use_fast_encoding

    assert use_fast_encoding(None) is True
    assert use_fast_encoding({"h264"}) is True
    assert use_fast_encoding({"av1"}) is False
    assert use_fast_encoding({"h264", "av1"}) is False
    # A dataset created by an interrupted session has no video yet: its codec is still free.
    assert use_fast_encoding({None}) is True
    assert use_fast_encoding({None, "h264"}) is True


def test_banner_shows_the_number_of_the_next_episode(capsys):
    recorder = _FakeRecorder()
    recorder.episode_count = 12
    _run(["3"], recorder)
    assert "prochain : n°13" in capsys.readouterr().out
