import json
from pathlib import Path

import pandas as pd

from robot_control.modes.prepare import needs_camera_swap, swap_camera_keys

PC = "observation.images.pc"
PAYSAGE = "observation.images.paysage"


def make_dataset(root: Path) -> None:
    (root / "meta" / "episodes" / "chunk-000").mkdir(parents=True)
    features = {PC: {"dtype": "video", "shape": [1]}, PAYSAGE: {"dtype": "video", "shape": [2]}, "action": {"dtype": "float32"}}
    (root / "meta" / "info.json").write_text(json.dumps({"features": features}), encoding="utf-8")
    (root / "meta" / "stats.json").write_text(json.dumps({PC: {"mean": [1]}, PAYSAGE: {"mean": [2]}}), encoding="utf-8")
    pd.DataFrame(
        {
            "episode_index": [0],
            f"videos/{PC}/file_index": [7],
            f"videos/{PAYSAGE}/file_index": [9],
            f"stats/{PC}/mean": [1.0],
            f"stats/{PAYSAGE}/mean": [2.0],
        }
    ).to_parquet(root / "meta" / "episodes" / "chunk-000" / "file-000.parquet")
    for key, content in ((PC, "pc-video"), (PAYSAGE, "paysage-video")):
        folder = root / "videos" / key / "chunk-000"
        folder.mkdir(parents=True)
        (folder / "file-000.mp4").write_text(content, encoding="utf-8")


def test_swapping_exchanges_the_two_camera_names_everywhere(tmp_path):
    make_dataset(tmp_path)

    swap_camera_keys(tmp_path, "pc", "paysage")

    info = json.loads((tmp_path / "meta" / "info.json").read_text(encoding="utf-8"))
    assert info["features"][PC]["shape"] == [2]
    assert info["features"][PAYSAGE]["shape"] == [1]
    stats = json.loads((tmp_path / "meta" / "stats.json").read_text(encoding="utf-8"))
    assert stats[PC] == {"mean": [2]} and stats[PAYSAGE] == {"mean": [1]}
    episodes = pd.read_parquet(tmp_path / "meta" / "episodes" / "chunk-000" / "file-000.parquet")
    assert episodes[f"videos/{PC}/file_index"][0] == 9
    assert episodes[f"videos/{PAYSAGE}/file_index"][0] == 7
    assert episodes[f"stats/{PC}/mean"][0] == 2.0
    assert (tmp_path / "videos" / PC / "chunk-000" / "file-000.mp4").read_text(encoding="utf-8") == "paysage-video"
    assert (tmp_path / "videos" / PAYSAGE / "chunk-000" / "file-000.mp4").read_text(encoding="utf-8") == "pc-video"


def test_swapping_twice_gives_back_the_original(tmp_path):
    make_dataset(tmp_path)

    swap_camera_keys(tmp_path, "pc", "paysage")
    swap_camera_keys(tmp_path, "pc", "paysage")

    info = json.loads((tmp_path / "meta" / "info.json").read_text(encoding="utf-8"))
    assert info["features"][PC]["shape"] == [1]
    assert (tmp_path / "videos" / PC / "chunk-000" / "file-000.mp4").read_text(encoding="utf-8") == "pc-video"


def test_only_the_recordings_of_19_october_have_their_cameras_swapped():
    # Recorded when the camera next to the PC was stored under the name "paysage" and the low view under "pc".
    assert needs_camera_swap("HEX_V2") and needs_camera_swap("CERCLE_V2")
    assert needs_camera_swap("STAR_V2") and needs_camera_swap("TRIANGLE_V2")
    assert not needs_camera_swap("POUBELLE_V2")
    assert not needs_camera_swap("HEX_1")
