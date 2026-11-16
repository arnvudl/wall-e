"""Reading one episode of a LeRobot v3 dataset folder (read-only), as the Rerun views need it."""

import json

import cv2
import numpy as np
import pandas as pd
import pytest

from robot_control.rerun_view.episode import camera_name, decode_frames, list_episodes, read_episode


def _fake_dataset(root, lengths=(4, 3)):
    (root / "meta" / "episodes" / "chunk-000").mkdir(parents=True)
    (root / "data" / "chunk-000").mkdir(parents=True)
    info = {
        "fps": 30,
        "data_path": "data/chunk-{chunk_index:03d}/file-{file_index:03d}.parquet",
        "video_path": "videos/{video_key}/chunk-{chunk_index:03d}/file-{file_index:03d}.mp4",
        "features": {"observation.images.dessus": {"dtype": "video"}, "observation.images.pc": {"dtype": "video"},
                     "observation.state": {"dtype": "float32"}},
    }
    (root / "meta" / "info.json").write_text(json.dumps(info), encoding="utf-8")
    rows, episodes, start = [], [], 0
    for episode, length in enumerate(lengths):
        for k in range(length):
            rows.append({"action": np.full(6, 10.0 * episode + k, np.float32), "observation.state": np.full(6, k, np.float32),
                         "timestamp": k / 30, "frame_index": k, "episode_index": episode, "index": start + k, "task_index": 0})
        entry = {"episode_index": episode, "tasks": ["Pick the circle"], "length": length,
                 "data/chunk_index": 0, "data/file_index": 0, "dataset_from_index": start, "dataset_to_index": start + length}
        for camera in ("dessus", "pc"):
            entry[f"videos/observation.images.{camera}/chunk_index"] = 0
            entry[f"videos/observation.images.{camera}/file_index"] = 0
            entry[f"videos/observation.images.{camera}/from_timestamp"] = start / 30
            entry[f"videos/observation.images.{camera}/to_timestamp"] = (start + length) / 30
        episodes.append(entry)
        start += length
    pd.DataFrame(rows).to_parquet(root / "data" / "chunk-000" / "file-000.parquet")
    pd.DataFrame(episodes).to_parquet(root / "meta" / "episodes" / "chunk-000" / "file-000.parquet")
    return root


def test_an_episode_brings_its_rows_its_task_and_where_its_videos_are(tmp_path):
    root = _fake_dataset(tmp_path / "so101_CERCLE_V2")
    episode = read_episode(root, 1)
    assert episode.dataset == "CERCLE_V2" and episode.episode == 1 and episode.fps == 30
    assert episode.task == "Pick the circle"
    assert episode.actions.shape == (3, 6) and episode.actions[2, 0] == 12.0
    assert np.allclose(episode.timestamps, [0, 1 / 30, 2 / 30])
    span = episode.videos["dessus"]
    assert span.path == root / "videos" / "observation.images.dessus" / "chunk-000" / "file-000.mp4"
    assert span.start == pytest.approx(4 / 30) and span.end == pytest.approx(7 / 30)


def test_the_episodes_of_a_dataset_are_listed(tmp_path):
    assert list_episodes(_fake_dataset(tmp_path / "so101_X", lengths=(2, 2, 2))) == [0, 1, 2]


def test_a_missing_episode_says_so(tmp_path):
    with pytest.raises(KeyError):
        read_episode(_fake_dataset(tmp_path / "so101_X"), 9)


def test_the_cameras_swapped_on_19_october_get_their_final_names():
    assert camera_name("dessus", swapped=True) == "dessus"
    assert camera_name("pc", swapped=True) == "paysage" and camera_name("paysage", swapped=True) == "pc"
    assert camera_name("pc", swapped=False) == "pc"


def test_the_frames_of_an_episode_are_decoded_from_its_span(tmp_path):
    path = tmp_path / "video.mp4"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 30, (64, 48))
    for k in range(20):
        writer.write(np.full((48, 64, 3), k * 10, np.uint8))
    writer.release()
    from robot_control.rerun_view.episode import VideoSpan

    frames = list(decode_frames(VideoSpan(path, 5 / 30, 12 / 30), every=2))
    assert [index for index, _ in frames] == [0, 2, 4, 6]
    assert frames[0][1].shape == (48, 64, 3)
    assert abs(int(frames[0][1].mean()) - 50) < 6   # the 6th frame written (value 50)
