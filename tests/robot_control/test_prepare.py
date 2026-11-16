from pathlib import Path

from robot_control.modes.prepare import (
    SourceDataset,
    episode_tasks_after_merge,
    needs_reencoding,
    proposed_instruction,
    suggest_instruction,
    held_out_episodes_after_merge,
    train_test_split,
)


def test_instruction_suggested_from_dataset_name():
    assert "hexagon" in suggest_instruction("HEX_1")
    assert "star" in suggest_instruction("STAR_2")
    assert "triangle" in suggest_instruction("TRIANGLE_1")
    assert "circle" in suggest_instruction("cercle_v1")
    assert suggest_instruction("mystere") == "Pick the piece"


def _source(name: str, tasks: list[str]) -> SourceDataset:
    return SourceDataset(name=name, root=Path(name), episodes=1, frames=1, video_info={}, tasks=tasks)


def test_known_shapes_get_the_shape_instruction_with_its_colour():
    # CERCLE_1 was recorded without the colour and with a typo ("exchangezone").
    recorded = "Pick the circle and place it in the exchangezone"
    assert proposed_instruction(_source("CERCLE_1", [recorded])) == "Pick the orange circle"


def test_unknown_names_keep_the_english_instruction_typed_when_recording():
    typed = "Pick the blue square and place it in the exchange zone"
    assert proposed_instruction(_source("PIECE_1", [typed])) == typed
    assert proposed_instruction(_source("PIECE_1", ["Prendre la piece"])) == suggest_instruction("PIECE_1")


def test_preparation_replaces_the_old_french_default_by_the_shape_instruction():
    old = "Prendre le triangle et le poser dans la zone d'échange"
    assert proposed_instruction(_source("HEX_1", [old])) == suggest_instruction("HEX_1")
    assert proposed_instruction(_source("STAR_2", ["Pick a", "Pick b"])) == suggest_instruction("STAR_2")


def test_each_merged_episode_gets_its_source_instruction():
    mapping = episode_tasks_after_merge([2, 3], ["hex", "star"])
    assert mapping == {0: "hex", 1: "hex", 2: "star", 3: "star", 4: "star"}


def test_held_out_set_takes_every_tenth_episode_of_each_source():
    test = held_out_episodes_after_merge([103, 100, 95])
    assert test[:3] == [5, 15, 25]
    assert len([i for i in test if i < 103]) == 10
    assert len([i for i in test if 103 <= i < 203]) == 10
    assert len([i for i in test if i >= 203]) == 9


def test_split_keeps_every_episode_exactly_once():
    split = train_test_split(12, [5, 11])
    assert split["test"] == [5, 11]
    assert sorted(split["train"] + split["test"]) == list(range(12))


def test_reencoding_needed_when_any_video_setting_differs():
    target = {"video.codec": "h264", "video.preset": "ultrafast"}
    assert needs_reencoding({"video.codec": "av1", "video.preset": 12}, target)
    assert not needs_reencoding({"video.codec": "h264", "video.preset": "ultrafast", "video.g": 2}, target)


def test_trash_recordings_get_the_trash_instruction_without_colour():
    # A defect can be the colour itself, so the trash instruction names the shape only.
    assert suggest_instruction("POUBELLE_HEX_1") == "Trash the defective hexagon"
    assert suggest_instruction("poubelle_cercle") == "Trash the defective circle"
    assert suggest_instruction("TRASH_STAR_1") == "Trash the defective star"
    recorded = "Pick the hexagon and place it in the exchange zone"
    assert proposed_instruction(_source("POUBELLE_HEX_1", [recorded])) == "Trash the defective hexagon"


def test_instructions_follow_the_smolvla_style_short_and_starting_with_a_verb():
    # SmolVLA's own training labels were rewritten to under 30 characters starting with an action verb.
    for name in ("HEX_V2", "STAR_V2", "TRIANGLE_V2", "CERCLE_V2", "POUBELLE_V2", "POUBELLE_HEX_1", "mystere"):
        instruction = suggest_instruction(name)
        assert len(instruction) < 30, instruction
        assert instruction.split()[0] in ("Pick", "Trash")


def test_episodes_point_at_the_metadata_file_they_are_really_in(tmp_path):
    import pandas as pd

    from robot_control.modes.prepare import fix_episode_file_columns

    folder = tmp_path / "meta" / "episodes" / "chunk-000"
    folder.mkdir(parents=True)
    pd.DataFrame({"episode_index": [0, 1, 2], "meta/episodes/chunk_index": [0, 0, 0],
                  "meta/episodes/file_index": [0, 1, 1]}).to_parquet(folder / "file-000.parquet")
    assert fix_episode_file_columns(tmp_path) == 2
    assert pd.read_parquet(folder / "file-000.parquet")["meta/episodes/file_index"].tolist() == [0, 0, 0]
    assert fix_episode_file_columns(tmp_path) == 0
