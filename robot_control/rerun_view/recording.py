"""An episode as a Rerun recording (.rrd): the arm in 3D in the calibrated cell, the three pictures in place, orders
against measures for every joint, the gripper tip path, the moments of the grasp, and the quality checks as properties.

With `twin=True` the recorded orders are also played in the MuJoCo twin (twin/rollout.py) and the simulated arm, its
tip path, its pictures and the gap to the real arm are added to the same recording: real and twin side by side.

Read-only on the recordings: the dataset folder is only read.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from robot_control.rerun_view import cell
from robot_control.rerun_view.episode import EpisodeData, decode_frames
from robot_control.rerun_view.kinematics import ArmKinematics
from robot_control.rerun_view.quality import episode_report, flags
from robot_control.twin.arm import JOINTS

PROJECT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = PROJECT / "robot_control_data" / "rerun"
APPLICATION = "so101"
JOINT_LABELS = {"shoulder_pan": "épaule (rotation)", "shoulder_lift": "épaule (levée)", "elbow_flex": "coude",
                "wrist_flex": "poignet (flexion)", "wrist_roll": "poignet (rotation)", "gripper": "pince"}
# Readable on the light and on the dark theme of the viewer.
ORDER_COLOUR, MEASURE_COLOUR, TWIN_COLOUR, PLAN_COLOUR = (60, 130, 245), (40, 170, 90), (255, 150, 30), (220, 60, 190)
JPEG_QUALITY = 75


def recording_id(dataset: str, episode: int, kind: str = "") -> str:
    return f"{dataset}_ep{episode:03d}{('_' + kind) if kind else ''}"


def series_styles(rec, with_twin: bool = False, with_plan: bool = False) -> None:
    import rerun as rr

    for name in JOINTS:
        rec.log(f"courbes/{name}/ordre", rr.SeriesLines(colors=[ORDER_COLOUR], names=["ordre (leader)"]), static=True)
        rec.log(f"courbes/{name}/mesure", rr.SeriesLines(colors=[MEASURE_COLOUR], names=["mesure (follower)"]), static=True)
        if with_twin:
            rec.log(f"courbes/{name}/jumeau", rr.SeriesLines(colors=[TWIN_COLOUR], names=["jumeau"]), static=True)
        if with_plan:
            rec.log(f"courbes/{name}/prevu", rr.SeriesLines(colors=[PLAN_COLOUR], names=["prévu par le modèle"]), static=True)


def send_series(rec, entity: str, values, indexes) -> None:
    import rerun as rr

    rec.send_columns(entity, indexes=indexes, columns=rr.Scalars.columns(scalars=np.asarray(values, float)))


def log_tool_path(rec, entity: str, points: np.ndarray, colour, frames, timestamps) -> None:
    """The whole path of the gripper tip (static) and the tip itself, moment by moment."""
    import rerun as rr

    rec.log(f"{entity}/trajet", rr.LineStrips3D([points], colors=[colour], radii=0.0012), static=True)
    rec.send_columns(f"{entity}/pointe", indexes=cell.time_indexes(frames, timestamps),
                     columns=rr.Points3D.columns(positions=points).partition([1] * len(points)))
    rec.log(f"{entity}/pointe", rr.Points3D.from_fields(colors=[colour], radii=0.006), static=True)


def log_pictures(rec, episode: EpisodeData, cameras: dict, every: int) -> dict[str, np.ndarray]:
    """The camera frames, compressed; under the camera's pinhole when it is calibrated. Returns the first frame of each."""
    import rerun as rr

    first = {}
    for name, span in episode.videos.items():
        entity = f"{cell.camera_entity(name)}/image" if name in cameras else f"cameras/{name}"
        for local, rgb in decode_frames(span, every):
            if local >= len(episode.timestamps):
                break
            if name not in first:
                first[name] = rgb
            rec.set_time(cell.FRAME_TIMELINE, sequence=local)
            rec.set_time(cell.TIME_TIMELINE, duration=float(episode.timestamps[local]))
            rec.log(entity, rr.Image(rgb).compress(jpeg_quality=JPEG_QUALITY))
    return first


def log_events(rec, report: dict, fps: float) -> None:
    import rerun as rr

    for key, text in (("prise_s", "la pince tient la pièce"), ("depot_s", "la pince lâche la pièce")):
        if report.get(key) is not None:
            seconds = float(report[key])
            rec.set_time(cell.FRAME_TIMELINE, sequence=round(seconds * fps))
            rec.set_time(cell.TIME_TIMELINE, duration=seconds)
            rec.log("evenements", rr.TextLog(text, level=rr.TextLogLevel.INFO))


def quality_properties(report: dict, problems: list[str]) -> dict:
    values = {k: (-1.0 if v is None else v) for k, v in report.items()}
    values["problemes"] = ", ".join(problems) or "aucun"
    values["nb_problemes"] = len(problems)
    return values


def build_episode(rec, episode: EpisodeData, every: int = 1, pictures: bool = True, typical_duration: float | None = None,
                  arm_file: Path | None = None, light: bool = False) -> dict:
    """Log the whole episode into `rec`. Returns the quality report. `light`: without the arm's meshes and the mat's
    picture (about 20 MB per file), for the catalog of all episodes: the tip paths, curves and checks remain."""
    import rerun as rr

    frames = np.arange(len(episode.timestamps))
    times = episode.timestamps - episode.timestamps[0]
    indexes = cell.time_indexes(frames, times)
    rec.send_property("episode", rr.AnyValues(jeu=episode.dataset, episode=episode.episode, consigne=episode.task))

    cell.log_world(rec)
    scene = cell.load_scene()
    cameras = cell.load_cameras(episode.dataset, episode.episode)
    cameras = {name: camera for name, camera in cameras.items() if name in episode.videos}
    if scene is not None:
        if not light:
            cell.log_mat(rec)
        cell.log_scene_objects(rec, scene)
    for name, camera in cameras.items():
        cell.log_camera(rec, name, camera)

    arm = cell.ArmModel.from_file(rec, path=arm_file) if arm_file else cell.ArmModel.from_file(rec)
    if not light:
        arm.log_model()
        arm.send_motion(episode.states, indexes)
    kinematics = ArmKinematics(arm.base)
    log_tool_path(rec, f"{cell.WORLD}/pince", kinematics.tool_points(episode.states), MEASURE_COLOUR, frames, times)
    log_tool_path(rec, f"{cell.WORLD}/pince_ordre", kinematics.tool_points(episode.actions), ORDER_COLOUR, frames, times)

    series_styles(rec)
    for k, name in enumerate(JOINTS):
        send_series(rec, f"courbes/{name}/ordre", episode.actions[:, k], indexes)
        send_series(rec, f"courbes/{name}/mesure", episode.states[:, k], indexes)
        send_series(rec, f"ecart/{name}", episode.actions[:, k] - episode.states[:, k], indexes)

    report = episode_report(episode.states, episode.actions, episode.timestamps, episode.fps)
    problems = flags(report, typical_duration or report["duree_s"])
    rec.send_property("qualite", rr.AnyValues(**quality_properties(report, problems)))
    log_events(rec, report, episode.fps)
    if pictures:
        log_pictures(rec, episode, cameras, every)
    return {**report, "problemes": problems}


def add_twin_replay(rec, episode: EpisodeData, pictures_every: int = 0) -> dict:
    """Play the recorded orders in the MuJoCo twin and add the simulated arm next to the real one. With `pictures_every`
    the twin also draws its three pictures every N frames (about 1 s per drawing: 6 gives 5 pictures a second)."""
    import tempfile

    import cv2
    import rerun as rr

    from robot_control.twin.grasps import DATASET_PIECES, PIECE_CENTRE_Z, piece_position
    from robot_control.twin.rollout import ReplayPolicy, Rollout
    from robot_control.twin.scene import load_scene
    from robot_control.twin.sim import TwinSim

    sim, scene = TwinSim(), load_scene()
    if "pc" in episode.videos:
        sim.set_camera("pc", cell.load_cameras(episode.dataset, episode.episode)["pc"])
    shape, colour = DATASET_PIECES.get(episode.dataset, ("circle", None))
    start = None
    if colour is not None and "dessus" in episode.videos:
        _, rgb = next(decode_frames(episode.videos["dessus"]))
        start = piece_position(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), sim.cameras["dessus"], colour, PIECE_CENTRE_Z)
    piece = (5.0, 5.0) if start is None else start   # no piece found: park it out of the cell
    with tempfile.TemporaryDirectory(prefix="jumeau_") as folder:
        result = Rollout(sim).run(ReplayPolicy(episode.actions), shape, piece, episode.task, len(episode.actions) / episode.fps,
                                  scene["zones"]["exchange"], episode.states[0], record_to=Path(folder) if pictures_every else None,
                                  record_every=max(1, pictures_every))
        meta = json.loads((Path(folder) / "meta.json").read_text(encoding="utf-8")) if pictures_every else {"frames": 0}
        for position in range(meta["frames"]):
            local = position * pictures_every
            if local >= len(episode.timestamps):
                break
            rec.set_time(cell.FRAME_TIMELINE, sequence=local)
            rec.set_time(cell.TIME_TIMELINE, duration=float(episode.timestamps[local] - episode.timestamps[0]))
            for name in meta["cameras"]:
                image = cv2.imread(str(Path(folder) / meta["files"][name][position]))
                rec.log(f"jumeau/cameras/{name}", rr.Image(cv2.cvtColor(image, cv2.COLOR_BGR2RGB)).compress(jpeg_quality=JPEG_QUALITY))

    count = len(result.states)
    frames = np.arange(count)
    times = episode.timestamps[:count] - episode.timestamps[0]
    indexes = cell.time_indexes(frames, times)
    twin = cell.ArmModel.from_file(rec, prefix="jumeau")
    twin.log_model()
    twin.send_motion(result.states, indexes)
    log_tool_path(rec, f"{cell.WORLD}/pince_jumeau", ArmKinematics(twin.base).tool_points(result.states), TWIN_COLOUR, frames, times)
    series_styles(rec, with_twin=True)
    gap = np.abs(result.states - episode.states[:count])
    for k, name in enumerate(JOINTS):
        send_series(rec, f"courbes/{name}/jumeau", result.states[:, k], indexes)
        send_series(rec, f"jumeau_ecart/{name}", result.states[:, k] - episode.states[:count, k], indexes)
    summary = {"jumeau_reussi": bool(result.success), "jumeau_ecart_moyen_deg": round(float(gap[:, :5].mean()), 2),
               "jumeau_ecart_max_deg": round(float(gap[:, :5].max()), 2),
               "jumeau_prise_s": -1.0 if result.pick_tick is None else result.pick_tick / episode.fps}
    rec.send_property("jumeau", rr.AnyValues(**summary))
    return {**summary, "visuels_jumeau": twin.visual_paths()}


def episode_blueprint(cameras: list[str], calibrated: set[str], twin: bool = False, twin_visuals: list[str] | None = None,
                      plan: bool = False, twin_pictures: bool = False):
    """Layout: the 3D cell on the left, the pictures on the right, the curves of every joint below."""
    import rerun as rr
    import rerun.blueprint as rrb

    overrides = {path: rr.Asset3D.from_fields(albedo_factor=[255, 150, 30, 140]) for path in (twin_visuals or [])}
    hidden_in_3d = ["- /jumeau/**"] if twin else []
    scene = rrb.Spatial3DView(origin=cell.WORLD, name="cellule en 3D", contents=["/**", *hidden_in_3d], overrides=overrides)
    pictures = []
    for name in cameras:
        if name in calibrated:
            pictures.append(rrb.Spatial2DView(origin=cell.camera_entity(name), name=name,
                                              contents=[f"{cell.camera_entity(name)}/**", f"{cell.WORLD}/pince/**",
                                                        f"{cell.WORLD}/zones/**"]))
        else:
            pictures.append(rrb.Spatial2DView(origin=f"cameras/{name}", name=name))
        if twin_pictures:
            pictures.append(rrb.Spatial2DView(origin=f"jumeau/cameras/{name}", name=f"{name} (jumeau)"))
    curves = [rrb.TimeSeriesView(origin=f"courbes/{name}", name=JOINT_LABELS[name]) for name in JOINTS]
    curves.append(rrb.TimeSeriesView(origin="ecart", name="ordre − mesure"))
    if twin:
        curves.append(rrb.TimeSeriesView(origin="jumeau_ecart", name="jumeau − réel"))
    if plan:
        curves.append(rrb.TimeSeriesView(origin="modele", name="modèle (temps de calcul)"))
    return rrb.Blueprint(
        rrb.Vertical(
            rrb.Horizontal(scene, rrb.Grid(*pictures), column_shares=[3, 2]),
            rrb.Horizontal(rrb.Tabs(*curves), rrb.TextLogView(origin="evenements", name="événements"), column_shares=[4, 1]),
            row_shares=[3, 2],
        ),
        rrb.TimePanel(timeline=cell.FRAME_TIMELINE),
        collapse_panels=False,
    )


def save_episode(episode: EpisodeData, path: Path, every: int = 1, twin: bool = False, typical_duration: float | None = None,
                 pictures: bool = True, spawn: bool = False, twin_pictures_every: int = 0, light: bool = False) -> dict:
    """Write the episode to an .rrd file (and show it in the viewer if `spawn`)."""
    import rerun as rr

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    rec = rr.RecordingStream(APPLICATION, recording_id=recording_id(episode.dataset, episode.episode, "jumeau" if twin else ""))
    rec.save(str(path))
    report = build_episode(rec, episode, every, pictures, typical_duration, light=light)
    visuals = None
    if twin:
        extra = add_twin_replay(rec, episode, twin_pictures_every)
        visuals = extra.pop("visuels_jumeau")
        report.update(extra)
    calibrated = set(cell.load_cameras(episode.dataset, episode.episode)) & set(episode.videos)
    rec.send_blueprint(episode_blueprint(sorted(episode.videos), calibrated, twin, visuals, twin_pictures=bool(twin and twin_pictures_every)))
    rec.flush()
    rec.disconnect()
    if spawn:
        open_in_viewer(path)
    return report


def open_in_viewer(path: Path) -> None:
    """Open an .rrd file in the Rerun viewer (the executable next to python in the venv)."""
    import subprocess
    import sys

    viewer = Path(sys.executable).parent / ("rerun.exe" if sys.platform == "win32" else "rerun")
    command = [str(viewer)] if viewer.exists() else [sys.executable, "-m", "rerun"]
    subprocess.Popen([*command, str(path)])
