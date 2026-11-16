"""A copy of a recording with the pieces other than the target erased from the three views (report, eq. 20), so that
the model is trained on the pictures it will see at run time. The recording is only read; the copy is a new dataset
(so101_<NAME>_EFFACE) with re-encoded videos and the same joint values, orders and instruction.

Per episode:
- the empty cell of each camera: median of the first and last frames of all the episodes filmed with that camera at
  the same place (any dataset of the session);
- the side cameras' pose for that episode: fitted on the ArUco markers and the mat as the twin calibration does
  (twin/calibration.py), the calibrated pose being the fallback;
- the pieces seen from above, the target (the piece gone at the end), the pieces that may be erased (far and still);
- every frame of every view erased with the same regions; a contact sheet is written for checking by eye.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

from robot_control.rerun_view.episode import EpisodeData, dataset_root, decode_frames, list_episodes, read_episode
from robot_control.target.masking import (
    away_from_arm, camera_shift, empty_cell, erasable, erase, gone_at_the_end, piece_region, pieces_in_top_view, protect,
    refine_region)

VIEWS = ("dessus", "pc", "paysage")
SIDE_VIEWS = ("pc", "paysage")
PROJECT = Path(__file__).resolve().parents[2]
SHEETS_DIR = PROJECT / "robot_control_data" / "masquage"
SUFFIX = "_EFFACE"


@dataclass
class EpisodeErasing:
    episode: int
    pieces: int = 0
    erased: int = 0
    target_found: bool = False
    side_fits: dict = field(default_factory=dict)   # view -> median error (px) of the pose fit, None if the fallback was used


class SessionBackgrounds:
    """Empty cells per camera, from the first and last frames of every episode of the given datasets."""

    def __init__(self, datasets: list[str], progress=None):
        self.frames: dict[str, list[tuple[np.ndarray, np.ndarray]]] = {v: [] for v in VIEWS}
        for name in datasets:
            root = dataset_root(name)
            for episode in list_episodes(root):
                data = read_episode(root, episode)
                for view in VIEWS:
                    if view in data.videos:
                        first, last = first_and_last(data, view)
                        self.frames[view].append((first, last))
            if progress:
                progress(f"    cellule vide : {name} lu")

    def empty(self, view: str, first_frame: np.ndarray, shift: float = 1.5) -> np.ndarray:
        same = [pair for pair in self.frames[view] if camera_shift(first_frame, pair[0]) < shift]
        return empty_cell([image for pair in same for image in pair])


def first_and_last(data: EpisodeData, view: str) -> tuple[np.ndarray, np.ndarray]:
    first = last = None
    for _, image in decode_frames(data.videos[view]):
        if first is None:
            first = image
        last = image
    return first, last


def fit_side_camera(image_rgb: np.ndarray, fallback, layout: dict, top_view_bgr: np.ndarray):
    """The pose of a side camera in this picture, fitted on the markers and the mat with its calibrated focal length.
    Returns (camera, median error px) or (fallback, None) when the fit is poor."""
    from robot_control.twin.calibration import MatExtent, detect_markers, pose_from_markers, refine_side_camera

    image = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR)
    observed = {m: corners for m, corners in detect_markers(image).items() if m in layout}   # a stray id (17) is not a marker of ours
    try:
        start = pose_from_markers(observed, layout, f=fallback.f) if observed else fallback
        fit = refine_side_camera(image, top_view_bgr, MatExtent(), start, markers=(layout, observed) if observed else None,
                                 fix_focal=True)
    except (ValueError, cv2.error):
        return fallback, None
    if fit.median_px < 2.0 and fit.inliers >= 30:
        return fit.camera, fit.median_px
    return fallback, None


def regions_for(views, firsts: dict, empties: dict, cameras: dict, erase_these, keep) -> dict:
    """The pixels to erase in each view: the pieces `erase_these`, never around the pieces `keep` (the target). Used the
    same way for the training copies and during a trial on the arm."""
    top = cameras["dessus"]
    regions = {}
    for view in views:
        shape = firsts[view].shape[:2]
        region = np.zeros(shape, bool)
        guard = np.zeros(shape, bool)
        if view == "dessus":
            for piece in erase_these:
                mask = np.zeros(shape, np.uint8)
                cv2.fillPoly(mask, [np.round(piece.outline_px).astype(np.int32)], 1)
                region |= cv2.dilate(mask, np.ones((7, 7), np.uint8)).astype(bool)
            for piece in keep:
                mask = np.zeros(shape, np.uint8)
                cv2.fillPoly(mask, [np.round(piece.outline_px).astype(np.int32)], 1)
                guard |= mask.astype(bool)
        else:
            for piece in erase_these:
                region |= refine_region(piece_region(piece, top, cameras[view], shape), firsts[view], empties[view])
            for piece in keep:
                guard |= refine_region(piece_region(piece, top, cameras[view], shape), firsts[view], empties[view], reach=10)
        regions[view] = protect(region, guard)
    return regions


def plan_episode(data: EpisodeData, firsts: dict, lasts: dict, empties: dict, cameras: dict, base_xy, tip_xy) -> tuple[dict, EpisodeErasing]:
    """The region to erase in each view, and what was decided."""
    report = EpisodeErasing(data.episode)
    top = cameras["dessus"]
    pieces = away_from_arm(pieces_in_top_view(firsts["dessus"], empties["dessus"], top), base_xy, tip_xy)
    taken = gone_at_the_end(pieces, lasts["dessus"], empties["dessus"])
    erase_these = erasable(pieces, taken, lasts["dessus"], empties["dessus"])
    report.pieces, report.erased, report.target_found = len(pieces), len(erase_these), bool(taken)
    regions = regions_for(list(data.videos), firsts, empties, cameras, erase_these, taken)
    return regions, report


def contact_sheet(firsts: dict, erased_firsts: dict, path: Path) -> None:
    rows = [np.hstack([firsts[v], erased_firsts[v]]) for v in VIEWS if v in firsts]
    sheet = np.vstack(rows)
    sheet = cv2.resize(sheet, (sheet.shape[1] // 2, sheet.shape[0] // 2), interpolation=cv2.INTER_AREA)
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), cv2.cvtColor(sheet, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 85])


def write_masked_dataset(name: str, backgrounds: SessionBackgrounds, home: Path, progress=print) -> tuple[Path, list[EpisodeErasing]]:
    from lerobot.datasets import LeRobotDataset

    from robot_control.modes.prepare import fast_encoder
    from robot_control.modes.record import DATASET_ORG
    from robot_control.rerun_view.cell import load_cameras
    from robot_control.rerun_view.kinematics import ArmKinematics
    from robot_control.twin.store import load_twin_cameras

    source = dataset_root(name)
    target_name = f"{name}{SUFFIX}"
    destination = Path(home) / DATASET_ORG / f"so101_{target_name}"
    if destination.exists():
        raise FileExistsError(f"{destination} existe déjà.")
    info = json.loads((source / "meta" / "info.json").read_text(encoding="utf-8"))
    skip = {"timestamp", "frame_index", "episode_index", "index", "task_index"}
    features = {k: {kk: vv for kk, vv in v.items() if kk != "info"} for k, v in info["features"].items() if k not in skip}
    dataset = LeRobotDataset.create(f"{DATASET_ORG}/so101_{target_name}", fps=int(info["fps"]), features=features,
                                    root=destination, robot_type=info.get("robot_type"), use_videos=True, rgb_encoder=fast_encoder())
    stored = load_twin_cameras(PROJECT / "calibration" / "twin" / "cameras.json")
    top_view = cv2.imread(str(PROJECT / "calibration" / "twin" / "mat_top_view.png"))
    kinematics = ArmKinematics.from_file()
    base_xy = [kinematics.base["x_m"], kinematics.base["y_m"]]
    reports = []
    for episode in list_episodes(source):
        data = read_episode(source, episode)
        frames = {v: [image for _, image in decode_frames(data.videos[v])] for v in data.videos}
        count = min(len(data.timestamps), *(len(f) for f in frames.values()))
        firsts = {v: frames[v][0] for v in frames}
        lasts = {v: frames[v][count - 1] for v in frames}
        empties = {v: backgrounds.empty(v, firsts[v]) for v in frames}
        cameras = dict(load_cameras(name, episode))
        fits = {}
        for view in SIDE_VIEWS:
            if view in firsts:
                cameras[view], fits[view] = fit_side_camera(firsts[view], cameras[view], stored.layout, top_view)
        regions, report = plan_episode(data, firsts, lasts, empties, cameras, base_xy, kinematics.tool_point(data.states[0]))
        report.side_fits = fits
        erased_firsts = {}
        for k in range(count):
            frame = {"observation.state": data.states[k].astype(np.float32), "action": data.actions[k].astype(np.float32),
                     "task": data.task}
            for view in frames:
                image = erase(frames[view][k], regions[view], firsts[view], empties[view]) if regions[view].any() else frames[view][k]
                if k == 0:
                    erased_firsts[view] = image
                frame[f"observation.images.{view}"] = image
            dataset.add_frame(frame)
        dataset.save_episode()
        contact_sheet(firsts, erased_firsts, SHEETS_DIR / target_name / f"ep{episode:03d}.jpg")
        reports.append(report)
        progress(f"    {name} {episode} : {report.pieces} pièces, {report.erased} effacées"
                 + ("" if report.target_found else " (cible non trouvée : rien d'effacé)")
                 + "".join(f", {v} {'recalée' if e is not None else 'pose de référence'}" for v, e in fits.items()))
    dataset.finalize()
    return destination, reports
