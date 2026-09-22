from datetime import datetime, timedelta

from robot_control.safety.preflight import is_check_still_valid, record_check_passed


def test_is_check_still_valid_is_false_when_no_state_file_exists(tmp_path):
    state_path = tmp_path / "preflight.json"

    assert is_check_still_valid(state_path, now=datetime(2026, 9, 22, 10, 0), max_age=timedelta(hours=1)) is False


def test_is_check_still_valid_is_true_right_after_recording_a_pass(tmp_path):
    state_path = tmp_path / "preflight.json"
    now = datetime(2026, 9, 22, 10, 0)

    record_check_passed(state_path, now=now)

    assert is_check_still_valid(state_path, now=now, max_age=timedelta(hours=1)) is True


def test_is_check_still_valid_is_false_once_max_age_has_elapsed(tmp_path):
    state_path = tmp_path / "preflight.json"
    passed_at = datetime(2026, 9, 22, 10, 0)

    record_check_passed(state_path, now=passed_at)

    later = passed_at + timedelta(hours=2)
    assert is_check_still_valid(state_path, now=later, max_age=timedelta(hours=1)) is False
