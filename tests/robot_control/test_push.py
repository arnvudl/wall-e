from robot_control.modes.push import compare_upload, default_repo_id, repo_id_from_answer, list_local_datasets, local_file_sizes, run_push


def _make_dataset(home, name, episodes=3):
    root = home / "helmo-ia" / f"so101_{name}"
    (root / "meta").mkdir(parents=True)
    (root / "meta" / "info.json").write_text(f'{{"total_episodes": {episodes}, "total_frames": 90, "fps": 30}}')
    (root / "data").mkdir()
    (root / "data" / "file-000.parquet").write_bytes(b"x" * 10)
    return root


def test_lists_only_recorded_datasets(tmp_path):
    _make_dataset(tmp_path, "hexagone", episodes=70)
    (tmp_path / "helmo-ia" / "so101_empty").mkdir()
    found = list_local_datasets(tmp_path)
    assert [(d.name, d.episodes) for d in found] == [("hexagone", 70)]


def test_no_dataset_folder_gives_empty_list(tmp_path):
    assert list_local_datasets(tmp_path) == []


def test_default_repo_id_uses_org_and_lowercase_name():
    assert default_repo_id("TEST_HEXAGONE", "Wall-E-Romo") == "Wall-E-Romo/so101_test_hexagone"


def test_local_sizes_skip_temporary_images(tmp_path):
    root = _make_dataset(tmp_path, "x")
    (root / "images").mkdir()
    (root / "images" / "frame.png").write_bytes(b"y")
    assert local_file_sizes(root) == {"meta/info.json": (root / "meta" / "info.json").stat().st_size,
                                      "data/file-000.parquet": 10}


def test_compare_upload_reports_missing_and_different_files():
    local = {"a": 1, "b": 2, "c": 3}
    remote = {"a": 1, "b": 99, "README.md": 5}
    assert compare_upload(local, remote) == (["c"], ["b"])


class _FakeHub:
    def __init__(self, remote=None):
        self.pushed = []
        self.trashed = []
        self._remote = remote

    def push(self, root, repo_id):
        self.pushed.append((root, repo_id))

    def remote_sizes(self, repo_id):
        return self._remote if self._remote is not None else local_file_sizes(self.pushed[-1][0])

    def trash(self, path):
        self.trashed.append(path)


def _run(tmp_path, answers, hub):
    inputs = iter(answers)
    return run_push(tmp_path, "Wall-E-Romo", hub, input_fn=lambda _p="": next(inputs))


def test_push_verifies_then_keeps_local_copy_by_default(tmp_path):
    root = _make_dataset(tmp_path, "hexagone")
    hub = _FakeHub()
    assert _run(tmp_path, ["1", "", "o", ""], hub) == 0
    assert hub.pushed == [(root, "Wall-E-Romo/so101_hexagone")]
    assert hub.trashed == []


def test_push_can_send_local_copy_to_recycle_bin_after_verification(tmp_path):
    root = _make_dataset(tmp_path, "hexagone")
    hub = _FakeHub()
    assert _run(tmp_path, ["1", "", "o", "o"], hub) == 0
    assert hub.trashed == [root]


def test_local_copy_is_kept_when_upload_is_incomplete(tmp_path):
    _make_dataset(tmp_path, "hexagone")
    hub = _FakeHub(remote={})
    assert _run(tmp_path, ["1", "", "o", "o"], hub) == 1
    assert hub.trashed == []


def test_cancel_before_upload(tmp_path):
    _make_dataset(tmp_path, "hexagone")
    hub = _FakeHub()
    assert _run(tmp_path, ["1", "", "n"], hub) == 1
    assert hub.pushed == []


def test_repo_answer_accepts_a_url_or_just_the_organisation():
    suggested = "Wall-E-Romo/so101_cercle_1"
    assert repo_id_from_answer("", suggested) == suggested
    assert repo_id_from_answer("https://huggingface.co/Wall-E-Romo", suggested) == suggested
    assert repo_id_from_answer("Wall-E-Romo", suggested) == suggested
    assert repo_id_from_answer("https://huggingface.co/datasets/Wall-E-Romo/autre/", suggested) == "Wall-E-Romo/autre"
    assert repo_id_from_answer("Wall-E-Romo/autre", suggested) == "Wall-E-Romo/autre"
