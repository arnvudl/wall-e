import json

from robot_control.modes.plan import PLAN_V2, count_episodes, format_plan, plan_total


def test_plan_has_60_per_shape_and_320_in_all():
    singles = [step for step in PLAN_V2 if step.name in ("HEX_V2", "STAR_V2", "TRIANGLE_V2", "CERCLE_V2")]
    assert [step.target for step in singles] == [60, 60, 60, 60]
    assert plan_total() == 320


def test_every_plan_name_gives_a_known_instruction():
    from robot_control.modes.prepare import suggest_instruction

    for step in PLAN_V2:
        assert suggest_instruction(step.name).startswith("Pick the ")
    # One trash dataset for every defective piece, so the operator never switches dataset between episodes.
    assert suggest_instruction("POUBELLE_V2") == "Pick the defective piece and place it in the trash"
    assert [step.target for step in PLAN_V2 if step.name.startswith("POUBELLE")] == [40]


def test_count_episodes_reads_the_dataset_info(tmp_path):
    meta = tmp_path / "helmo-ia" / "so101_HEX_V2" / "meta"
    meta.mkdir(parents=True)
    (meta / "info.json").write_text(json.dumps({"total_episodes": 23}))
    assert count_episodes("HEX_V2", tmp_path) == 23
    assert count_episodes("STAR_V2", tmp_path) == 0


def test_format_plan_shows_counts_and_overall_progress():
    text = format_plan({"HEX_V2": 23, "STAR_V2": 95})
    assert "HEX_V2" in text and "23/60" in text
    assert "95/60" in text
    assert "83/320" in text  # extra STAR episodes do not count for the other datasets
