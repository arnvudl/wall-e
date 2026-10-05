from robot_control.hardware.calibration_sync import install_calibrations


def _repo(tmp_path):
    repo = tmp_path / "repo"
    (repo / "robots" / "so_follower").mkdir(parents=True)
    (repo / "robots" / "so_follower" / "arm.json").write_text('{"a": 1}')
    return repo


def test_installs_missing_files(tmp_path):
    cache = tmp_path / "cache"
    result = install_calibrations(_repo(tmp_path), cache)
    assert result == [("robots/so_follower/arm.json", "installé")]
    assert (cache / "robots" / "so_follower" / "arm.json").read_text() == '{"a": 1}'


def test_identical_file_is_left_alone(tmp_path):
    cache = tmp_path / "cache"
    repo = _repo(tmp_path)
    install_calibrations(repo, cache)
    assert install_calibrations(repo, cache) == [("robots/so_follower/arm.json", "identique")]


def test_different_file_is_kept_unless_forced(tmp_path):
    cache = tmp_path / "cache"
    target = cache / "robots" / "so_follower" / "arm.json"
    target.parent.mkdir(parents=True)
    target.write_text('{"a": 2}')
    repo = _repo(tmp_path)
    assert install_calibrations(repo, cache) == [("robots/so_follower/arm.json", "différent, conservé")]
    assert target.read_text() == '{"a": 2}'
    assert install_calibrations(repo, cache, force=True) == [("robots/so_follower/arm.json", "remplacé")]
    assert target.read_text() == '{"a": 1}'
    assert target.with_suffix(".json.bak").read_text() == '{"a": 2}'


def test_only_arm_calibrations_are_installed(tmp_path):
    repo = _repo(tmp_path)
    (repo / "known_ports.json").write_text("{}")
    (repo / "cameras").mkdir()
    (repo / "cameras" / "references.json").write_text("{}")
    result = install_calibrations(repo, tmp_path / "cache")
    assert [name for name, _ in result] == ["robots/so_follower/arm.json"]
