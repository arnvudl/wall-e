"""The edited copy of a dataset must load in LeRobot: cut episodes, left-out ones, the target posture in the state."""

import json

import numpy as np
import pytest

from robot_control.target.dataset_edit import write_edited_copy

NAMES = ["shoulder_pan.pos", "shoulder_lift.pos", "elbow_flex.pos", "wrist_flex.pos", "wrist_roll.pos", "gripper.pos"]


@pytest.fixture
def source(tmp_path):
    from lerobot.datasets import LeRobotDataset

    features = {"observation.state": {"dtype": "float32", "shape": (6,), "names": NAMES},
                "action": {"dtype": "float32", "shape": (6,), "names": NAMES}}
    dataset = LeRobotDataset.create("helmo-ia/so101_test", fps=30, features=features, root=tmp_path / "source", use_videos=False)
    for episode, task in enumerate(["Pick the red triangle", "Pick the green star", "Pick the red triangle"]):
        for k in range(20):
            value = np.full(6, 100 * episode + k, np.float32)
            dataset.add_frame({"observation.state": value, "action": value + 0.5, "task": task})
        dataset.save_episode()
    dataset.finalize()
    return tmp_path / "source"


def test_episodes_are_cut_left_out_and_get_the_target(source, tmp_path):
    from lerobot.datasets import LeRobotDataset

    plans = {0: (8, np.array([1, 2, 3, 4])), 2: (12, np.array([5, 6, 7, 8]))}
    out = write_edited_copy(source, tmp_path / "out", plans, add_target=True)
    dataset = LeRobotDataset("helmo-ia/so101_out", root=out)
    assert dataset.meta.total_episodes == 2 and dataset.num_frames == 20
    first, last = dataset[0], dataset[19]
    assert first["observation.state"].shape == (10,)
    assert first["observation.state"][6:].tolist() == [1, 2, 3, 4]
    assert last["observation.state"][0].item() == 211 and last["observation.state"][6:].tolist() == [5, 6, 7, 8]
    assert last["episode_index"].item() == 1 and last["task"] == "Pick the red triangle"
    assert [int(e["length"]) for e in dataset.meta.episodes] == [8, 12]
    stats = dataset.meta.stats["observation.state"]
    assert np.asarray(stats["mean"]).shape == (10,) and np.asarray(stats["max"])[0] == 211
    names = json.loads((out / "meta" / "info.json").read_text(encoding="utf-8"))["features"]["observation.state"]["names"]
    assert names[6:] == ["target_shoulder_pan.pos", "target_shoulder_lift.pos", "target_elbow_flex.pos", "target_wrist_flex.pos"]


def test_without_target_the_state_keeps_its_six_values(source, tmp_path):
    from lerobot.datasets import LeRobotDataset

    out = write_edited_copy(source, tmp_path / "out", {0: (5, None), 1: (20, None)}, add_target=False)
    dataset = LeRobotDataset("helmo-ia/so101_out", root=out)
    assert dataset.num_frames == 25 and dataset[0]["observation.state"].shape == (6,)
    assert np.asarray(dataset.meta.stats["observation.state"]["max"])[0] == 119


def test_the_source_is_never_touched_and_an_existing_copy_is_refused(source, tmp_path):
    before = sorted((p.name, p.stat().st_size) for p in source.rglob("*") if p.is_file())
    write_edited_copy(source, tmp_path / "out", {0: (5, None)}, add_target=False)
    assert sorted((p.name, p.stat().st_size) for p in source.rglob("*") if p.is_file()) == before
    with pytest.raises(FileExistsError):
        write_edited_copy(source, tmp_path / "out", {0: (5, None)}, add_target=False)


def test_recording_can_go_on_in_a_cleaned_dataset(source, tmp_path):
    from lerobot.datasets import LeRobotDataset

    out = write_edited_copy(source, tmp_path / "out", {0: (20, None), 2: (20, None)}, add_target=False)
    dataset = LeRobotDataset.resume("helmo-ia/so101_out", root=out)      # what `so101 rec` does on an existing name
    for k in range(7):
        value = np.full(6, 900 + k, np.float32)
        dataset.add_frame({"observation.state": value, "action": value, "task": "Pick the green star"})
    dataset.save_episode()
    dataset.finalize()
    again = LeRobotDataset("helmo-ia/so101_out", root=out)
    assert again.meta.total_episodes == 3 and again.num_frames == 47
    assert again[46]["observation.state"][0].item() == 906 and again[46]["episode_index"].item() == 2


def test_removing_episodes_keeps_the_others_whole(source, tmp_path):
    from lerobot.datasets import LeRobotDataset

    from robot_control.target.dataset_edit import remove_episodes

    kept = remove_episodes(source, [1], recycle=lambda path: path.rename(tmp_path / "trash_bin"))
    assert kept == 2 and (tmp_path / "trash_bin").is_dir()
    dataset = LeRobotDataset("helmo-ia/so101_test", root=source)
    assert dataset.meta.total_episodes == 2 and dataset.num_frames == 40
    assert dataset[20]["observation.state"][0].item() == 200


def test_removing_the_episodes_recorded_after_a_resume(source, tmp_path):
    from lerobot.datasets import LeRobotDataset

    from robot_control.target.dataset_edit import remove_episodes

    dataset = LeRobotDataset.resume("helmo-ia/so101_test", root=source)      # a second session on the same name
    for episode in range(2):
        for k in range(5):
            value = np.full(6, 500 + 10 * episode + k, np.float32)
            dataset.add_frame({"observation.state": value, "action": value, "task": "Pick the green star"})
        dataset.save_episode()
    dataset.finalize()
    kept = remove_episodes(source, [3, 4], recycle=lambda path: path.rename(tmp_path / "bin"))
    again = LeRobotDataset("helmo-ia/so101_test", root=source)
    assert kept == 3 and again.meta.total_episodes == 3 and again.num_frames == 60
