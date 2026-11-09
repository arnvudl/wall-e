"""Turn the recorded datasets (one per shape) into what training needs:

1. one dataset with all shapes, each episode labelled with the right
   instruction (the menu-6 default said "triangle" for every recording);
2. a held-out test set (every 10th episode of each shape, spread over the
   session), never used for training nor for choosing a checkpoint;
3. a single video format: LeRobot refuses to merge datasets whose videos were
   encoded differently, so older AV1 recordings are re-encoded to the H.264
   settings used by the fast recording mode.

Source datasets are never modified: anything that needs changing is copied first.
The pure helpers are unit-tested; `prepare_for_training` is the LeRobot glue.
"""

from __future__ import annotations

import gc
import json
import shutil
from dataclasses import dataclass
from pathlib import Path

from robot_control.modes.record import DATASET_ORG

# Instructions in English: the language models inside SmolVLA / pi0.5 were
# pretrained mostly on English text, so short English instructions are the
# safest. SmolVLA's pretraining labels were rewritten to under 30 characters starting with an action verb
# (blog "Improving task annotations"): we follow that style. One instruction per shape; the colour helps
# tell pieces apart. The exchange zone is the default destination, so it is not repeated.
SHAPE_INSTRUCTIONS = {
    "hex": "Pick the yellow hexagon",
    "star": "Pick the green star",
    "etoile": "Pick the green star",
    "tri": "Pick the red triangle",
    "circle": "Pick the orange circle",
    "cercle": "Pick the orange circle",
    "rond": "Pick the orange circle",
}
# Recordings of defective pieces going to the trash. A defect can be the colour itself, so these
# instructions name the shape only; the orchestrator writes the same words.
TRASH_KEYS = ("poubelle", "trash")
SHAPE_NAMES = {"hex": "hexagon", "star": "star", "etoile": "star", "tri": "triangle",
               "circle": "circle", "cercle": "circle", "rond": "circle"}
TEST_EVERY = 10
# The 19 October recordings stored the camera next to the PC under "paysage" and the low fixed view under
# "pc" (the PC camera is the one moved on purpose). Preparation swaps the two names on a copy; recordings
# made after the setup was corrected already carry the right names.
SWAPPED_CAMERA_DATASETS = ("CERCLE_V2", "HEX_V2", "STAR_V2", "TRIANGLE_V2")
SWAPPED_CAMERAS = ("pc", "paysage")


@dataclass
class SourceDataset:
    name: str
    root: Path
    episodes: int
    frames: int
    video_info: dict
    tasks: list[str]


def suggest_instruction(dataset_name: str) -> str:
    lowered = dataset_name.lower()
    if any(key in lowered for key in TRASH_KEYS):
        shape = next((name for key, name in SHAPE_NAMES.items() if key in lowered), "piece")
        return f"Trash the defective {shape}"
    for key, instruction in SHAPE_INSTRUCTIONS.items():
        if key in lowered:
            return instruction
    return "Pick the piece"


def proposed_instruction(source: SourceDataset) -> str:
    """The instruction of the shape when the name gives it, so every shape is worded the same way
    with its colour (the old menu recorded a French "triangle" default everywhere, CERCLE_1 has no
    colour and a typo). Otherwise the instruction typed when recording, if it is a single English one."""
    lowered = source.name.lower()
    if any(key in lowered for key in SHAPE_INSTRUCTIONS):
        return suggest_instruction(source.name)
    if len(source.tasks) == 1 and source.tasks[0].lower().startswith("pick"):
        return source.tasks[0]
    return suggest_instruction(source.name)


def needs_camera_swap(dataset_name: str) -> bool:
    return dataset_name.removeprefix("so101_") in SWAPPED_CAMERA_DATASETS


def swap_camera_keys(root: Path, first: str, second: str) -> None:
    """Exchange the names of two cameras in a dataset folder (a copy: never call it on a recording).
    Touches the feature list, the statistics, the per-episode columns and the video folders."""
    import pandas as pd

    root = Path(root)
    a, b = f"observation.images.{first}", f"observation.images.{second}"

    def swapped(key: str) -> str:
        return b if key == a else a if key == b else key

    for name in ("info.json", "stats.json"):
        path = root / "meta" / name
        data = json.loads(path.read_text(encoding="utf-8"))
        target = data["features"] if name == "info.json" else data
        renamed = {swapped(key): value for key, value in target.items()}
        if name == "info.json":
            data["features"] = renamed
        else:
            data = renamed
        path.write_text(json.dumps(data, indent=4), encoding="utf-8")

    def swap_in_column(column: str) -> str:
        return column.replace(a, "@@swap@@").replace(b, a).replace("@@swap@@", b)

    for path in (root / "meta" / "episodes").rglob("*.parquet"):
        frame = pd.read_parquet(path)
        frame.columns = [swap_in_column(c) for c in frame.columns]
        frame.to_parquet(path)

    videos = root / "videos"
    (videos / a).rename(videos / "_swap_tmp")
    (videos / b).rename(videos / a)
    (videos / "_swap_tmp").rename(videos / b)


def fix_episode_file_columns(root: Path) -> int:
    """LeRobot 0.6.1's merge writes the episodes' metadata of a source recorded in several sessions into one file, but
    keeps each episode's "meta/episodes/file_index" from its source: the split then looks for a file that does not
    exist. Point every episode at the file it is really in. Returns how many rows were wrong."""
    import pandas as pd

    fixed = 0
    for path in sorted((Path(root) / "meta" / "episodes").glob("chunk-*/file-*.parquet")):
        chunk, file = int(path.parent.name.split("-")[1]), int(path.stem.split("-")[1])
        table = pd.read_parquet(path)
        wrong = (table["meta/episodes/chunk_index"] != chunk) | (table["meta/episodes/file_index"] != file)
        if wrong.any():
            fixed += int(wrong.sum())
            table["meta/episodes/chunk_index"] = chunk
            table["meta/episodes/file_index"] = file
            table.to_parquet(path, index=False)
    return fixed


def episode_tasks_after_merge(episode_counts: list[int], instructions: list[str]) -> dict[int, str]:
    """Merged episodes keep the source order: dataset 0's episodes first, then dataset 1's..."""
    mapping, start = {}, 0
    for count, instruction in zip(episode_counts, instructions, strict=True):
        for offset in range(count):
            mapping[start + offset] = instruction
        start += count
    return mapping


def held_out_episodes_after_merge(episode_counts: list[int], every: int = TEST_EVERY) -> list[int]:
    """Every `every`-th episode of each source (starting at the 5th), so each
    shape is represented and the test episodes are spread over the session."""
    chosen, start = [], 0
    first = every // 2
    for count in episode_counts:
        chosen += [start + i for i in range(first, count, every)]
        start += count
    return chosen


def train_test_split(total: int, test: list[int]) -> dict[str, list[int]]:
    held_out = set(test)
    return {"train": [i for i in range(total) if i not in held_out], "test": sorted(held_out)}


def needs_reencoding(video_info: dict, target: dict) -> bool:
    return any(video_info.get(key) != value for key, value in target.items())


def read_source(root: Path) -> SourceDataset:
    import pandas as pd

    info = json.loads((Path(root) / "meta" / "info.json").read_text(encoding="utf-8"))
    video = next(f["info"] for f in info["features"].values() if f.get("dtype") == "video")
    tasks = list(pd.read_parquet(Path(root) / "meta" / "tasks.parquet").index)
    return SourceDataset(
        name=Path(root).name.removeprefix("so101_"),
        root=Path(root),
        episodes=info["total_episodes"],
        frames=info["total_frames"],
        video_info={k: v for k, v in video.items() if k.startswith("video.")},
        tasks=tasks,
    )


def fast_encoder():
    from lerobot.configs.video import rgb_encoder_defaults

    encoder = rgb_encoder_defaults()
    encoder.vcodec = "h264"
    encoder.preset = "ultrafast"
    return encoder


def prepare_for_training(
    sources: list[SourceDataset],
    instructions: list[str],
    output_name: str,
    home: Path,
    log=print,
) -> dict[str, Path]:
    """Writes so101_<output>_train and so101_<output>_test under `home`/helmo-ia and
    returns their folders. Temporary copies and the intermediate merge are removed."""
    from lerobot.datasets import LeRobotDataset
    from lerobot.datasets.dataset_tools import merge_datasets, modify_tasks, reencode_dataset, split_dataset

    org_dir = Path(home) / DATASET_ORG
    work = org_dir / f"_prep_{output_name}"
    merged_repo = f"{DATASET_ORG}/so101_{output_name}"
    merged_dir = org_dir / f"so101_{output_name}"
    outputs = {split: org_dir / f"so101_{output_name}_{split}" for split in ("train", "test")}
    for path in [merged_dir, *outputs.values()]:
        if path.exists():
            raise FileExistsError(f"{path} existe déjà : choisissez un autre nom ou supprimez-le.")

    reference = next((s.video_info for s in sources if s.video_info.get("video.codec") == "h264"), None)
    target = reference or {"video.codec": "h264", "video.preset": "ultrafast"}
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    try:
        datasets = []
        for source in sources:
            root = source.root
            swap = needs_camera_swap(source.name)
            reencode = needs_reencoding(source.video_info, target)
            if swap or reencode:
                root = work / source.root.name
                shutil.copytree(source.root, root)
            if swap:
                log(f"  {source.name} : caméras pc et paysage échangées (sur la copie)...")
                swap_camera_keys(root, *SWAPPED_CAMERAS)
            if reencode:
                log(f"  {source.name} : réencodage en H.264 (quelques minutes)...")
                reencode_dataset(LeRobotDataset(f"{DATASET_ORG}/{source.root.name}", root=root), rgb_encoder=fast_encoder())
            datasets.append(LeRobotDataset(f"{DATASET_ORG}/{source.root.name}", root=root))

        log("  Fusion des jeux de données...")
        merged = merge_datasets(datasets, output_repo_id=merged_repo, output_dir=merged_dir)

        log("  Consignes par forme...")
        counts = [s.episodes for s in sources]
        modify_tasks(merged, episode_tasks=episode_tasks_after_merge(counts, instructions))

        log("  Mise de côté du jeu de test...")
        del merged
        gc.collect()
        fixed = fix_episode_file_columns(merged_dir)
        if fixed:
            log(f"  ({fixed} épisodes pointaient vers un fichier de métadonnées inexistant : corrigé)")
        merged = LeRobotDataset(merged_repo, root=merged_dir)
        splits = train_test_split(merged.meta.total_episodes, held_out_episodes_after_merge(counts))
        split_dataset(merged, splits=splits, output_dir=work / "split")
        # Let go of every dataset object (open files) before moving folders on Windows.
        del datasets, merged
        gc.collect()
        for split, destination in outputs.items():
            shutil.move(str(work / "split" / split), destination)
    finally:
        shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(merged_dir, ignore_errors=True)
    return outputs
