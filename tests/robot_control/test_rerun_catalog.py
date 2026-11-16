"""The quality check of all episodes and the Rerun catalog over them (on a tiny fake dataset, read-only)."""

import os
import time

import pytest

from robot_control.rerun_view import catalog, episode as episode_module
from robot_control.rerun_view.kinematics import URDF_FILE
from tests.robot_control.test_rerun_episode import _fake_dataset


@pytest.fixture
def datasets(tmp_path, monkeypatch):
    monkeypatch.setattr(episode_module, "DATASETS_ROOT", tmp_path / "helmo-ia")
    _fake_dataset(tmp_path / "helmo-ia" / "so101_CERCLE_V2", lengths=(30, 30, 90))
    return tmp_path


def test_every_episode_gets_a_report_and_the_odd_ones_are_named(datasets):
    rows = catalog.dataset_reports("CERCLE_V2")
    assert [r["episode"] for r in rows] == [0, 1, 2]
    assert all("pas de prise" in r["problemes"] for r in rows)       # the fake arm never holds anything
    assert "trop long" in rows[2]["problemes"] and "trop long" not in rows[0]["problemes"]
    text = catalog.format_report(rows)
    assert "CERCLE_V2 : 3 épisodes" in text and "3 à revoir" in text and "trop long" in text


def test_the_report_is_written_for_a_spreadsheet(datasets):
    path = catalog.write_report(catalog.dataset_reports("CERCLE_V2"), datasets / "q.csv")
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    assert lines[0].startswith("jeu;episode;duree_s")
    assert len(lines) == 4 and "pas de prise" in lines[1]


def test_a_file_is_outdated_when_the_dataset_changed_after_it(tmp_path):
    root = _fake_dataset(tmp_path / "so101_X")
    path = tmp_path / "ep.rrd"
    assert not catalog.is_up_to_date(path, root)
    path.write_bytes(b"x")
    later = time.time() + 5
    os.utime(path, (later, later))
    assert catalog.is_up_to_date(path, root)
    os.utime(root / "meta" / "info.json", (later + 5, later + 5))
    assert not catalog.is_up_to_date(path, root)


@pytest.mark.skipif(not URDF_FILE.is_file(), reason="modèle du SO-101 absent")
def test_the_catalog_finds_the_episodes_to_review(datasets):
    folder = datasets / "catalogue"
    paths = catalog.build_files("CERCLE_V2", folder=folder, progress=lambda _: None)
    assert [p.name for p in paths] == ["CERCLE_V2_ep000.rrd", "CERCLE_V2_ep001.rrd", "CERCLE_V2_ep002.rrd"]
    assert all(p.is_file() for p in paths)
    with catalog.start_server(["CERCLE_V2"], folder=folder, port=None) as server:
        table = catalog.flagged_from_catalog(server, ["CERCLE_V2"])
    assert sorted(table["episode"].tolist()) == [0, 1, 2]
    assert any("trop long" in str(p) for p in table["problemes"])


@pytest.mark.skipif(not URDF_FILE.is_file(), reason="modèle du SO-101 absent")
def test_the_catalog_files_stay_small(datasets):
    folder = datasets / "catalogue"
    paths = catalog.build_files("CERCLE_V2", folder=folder, progress=lambda _: None)
    assert max(p.stat().st_size for p in paths) < 1_000_000   # no arm meshes, no mat picture
