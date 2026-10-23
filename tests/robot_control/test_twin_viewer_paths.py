from pathlib import Path

from robot_control.twin.viewer import resolve


def make_roots(tmp_path):
    web, model, calibration, data = (tmp_path / n for n in ("web", "model", "calibration", "data"))
    for folder in (web, model, calibration, data):
        folder.mkdir()
    (web / "index.html").write_text("page")
    (model / "so101.urdf").write_text("urdf")
    (calibration / "cameras.json").write_text("{}")
    (data / "ep").mkdir()
    (data / "ep" / "meta.json").write_text("{}")
    (tmp_path / "secret.txt").write_text("no")
    return {"web": web, "model": model, "calibration": calibration, "data": data}


def test_each_url_prefix_is_served_from_its_folder(tmp_path):
    roots = make_roots(tmp_path)
    assert resolve("/", roots) == roots["web"] / "index.html"
    assert resolve("/model/so101.urdf", roots) == roots["model"] / "so101.urdf"
    assert resolve("/calibration/cameras.json", roots) == roots["calibration"] / "cameras.json"
    assert resolve("/data/ep/meta.json", roots) == roots["data"] / "ep" / "meta.json"


def test_a_file_that_does_not_exist_is_not_found(tmp_path):
    assert resolve("/data/nothing.json", make_roots(tmp_path)) is None


def test_the_server_never_leaves_its_folders(tmp_path):
    roots = make_roots(tmp_path)
    assert resolve("/data/../secret.txt", roots) is None
    assert resolve("/data/%2e%2e/secret.txt", roots) is None
    assert resolve("/model/..%5csecret.txt", roots) is None


def test_the_query_string_is_ignored(tmp_path):
    roots = make_roots(tmp_path)
    assert resolve("/model/so101.urdf?v=3", roots) == roots["model"] / "so101.urdf"
    assert isinstance(resolve("/model/so101.urdf", roots), Path)


def test_the_exported_episodes_are_listed_by_name(tmp_path):
    from robot_control.twin.viewer import list_episodes

    roots = make_roots(tmp_path)
    (roots["data"] / "empty").mkdir()           # no meta.json: not an episode
    assert list_episodes(roots["data"]) == ["ep"]
    assert list_episodes(tmp_path / "missing") == []
