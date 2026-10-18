"""LeRobot glue for the `rec` mode: connects both arms and the cameras once, keeps
the follower mirroring the leader while the menu waits, and records one episode
at a time into a LeRobotDataset.

LeRobot is imported lazily. The recording loop is LeRobot's own `record_loop`
(same as `lerobot-record`), so the dataset has the same format.
"""

from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path

from robot_control import config
from robot_control.hardware.session import connect_or_explain, safe_disconnect
from robot_control.modes.rec import EpisodeResult, use_fast_encoding


def _quiet_libraries() -> None:
    """Keep the terminal readable: no torchcodec warning wall, no progress bars,
    no per-frame encoder statistics, no Rerun info logs. Real errors still show."""
    import logging

    os.environ.setdefault("HF_DATASETS_DISABLE_PROGRESS_BARS", "1")
    import warnings

    warnings.filterwarnings("ignore", message="Cannot enable progress bars")
    os.environ.setdefault("RUST_LOG", "error")
    logging.getLogger("lerobot").setLevel(logging.ERROR)
    try:
        import av.logging

        av.logging.set_level(av.logging.ERROR)
        # LeRobot hands logging back to libav after each video, so also lower libav's own level.
        av.logging.set_libav_level(av.logging.ERROR)
    except Exception:
        pass
    try:
        from datasets.utils.logging import disable_progress_bar

        disable_progress_bar()
    except Exception:
        pass

DATASET_ORG = "helmo-ia"
KEY_STOP = "2"
KEY_DISCARD = "d"
# Camera preview rate in Rerun while waiting between episodes (the dataset is not affected).
PREVIEW_FPS = 30


class _KeyPoller:
    """Reads single key presses while an episode runs: 2 stops and saves,
    d discards. Also prints a running timer."""

    def __init__(self, events: dict, episode_number: int):
        self._events = events
        self._episode_number = episode_number
        self._running = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._start = 0.0

    def start(self) -> None:
        self._start = time.perf_counter()
        self._flush()
        self._running.set()
        self._thread.start()

    def stop(self) -> None:
        self._running.clear()
        self._thread.join(timeout=1.0)
        print()

    @staticmethod
    def _flush() -> None:
        if sys.platform == "win32":
            import msvcrt

            while msvcrt.kbhit():
                msvcrt.getwch()

    def _read_key(self) -> str | None:
        if sys.platform != "win32":
            return None
        import msvcrt

        return msvcrt.getwch() if msvcrt.kbhit() else None

    def _run(self) -> None:
        last_shown = -1
        while self._running.is_set():
            key = self._read_key()
            if key == KEY_STOP:
                self._events["exit_early"] = True
                return
            if key is not None and key.lower() == KEY_DISCARD:
                self._events["rerecord_episode"] = True
                self._events["exit_early"] = True
                return
            elapsed = int(time.perf_counter() - self._start)
            if elapsed != last_shown:
                print(
                    f"\r  ● ÉPISODE n°{self._episode_number} — {elapsed:>3} s   (2 = stopper et sauvegarder, d = annuler)  ",
                    end="", flush=True,
                )
                last_shown = elapsed
            time.sleep(0.05)


class LeRobotRecorder:
    def __init__(
        self,
        follower_port: str,
        follower_id: str,
        leader_port: str,
        leader_id: str,
        cameras: dict[str, int],
        dataset_name: str,
        task: str,
        fps: int = 30,
        max_episode_s: int = 120,
        display: bool = True,
        camera_backend: str | None = None,
        root: Path | None = None,
    ):
        self.follower_port, self.follower_id = follower_port, follower_id
        self.leader_port, self.leader_id = leader_port, leader_id
        self.cameras = cameras
        self.task = task
        self.fps = fps
        self.max_episode_s = max_episode_s
        self.display = display
        self.camera_backend = camera_backend
        self.root = root
        self.repo_id = f"{DATASET_ORG}/so101_{dataset_name}"
        self.dataset_label = dataset_name
        self.robot = None
        self.teleop = None
        self.dataset = None
        self.resumed = False
        self.fast_encoding = True
        self.follow_error: Exception | None = None
        self._follow_stop = threading.Event()
        self._follow_thread: threading.Thread | None = None
        self._encoding_manager = None
        self._display_on = False

    @property
    def episode_count(self) -> int:
        return self.dataset.num_episodes if self.dataset is not None else 0

    # ---- setup -------------------------------------------------------------

    def _build_devices(self) -> None:
        from lerobot.cameras.configs import Cv2Backends
        from lerobot.cameras.opencv import OpenCVCameraConfig
        from lerobot.robots.so_follower import SO101Follower, SO101FollowerConfig
        from lerobot.teleoperators.so_leader import SO101Leader, SO101LeaderConfig

        extra = {}
        if self.camera_backend:
            extra = {"backend": Cv2Backends[self.camera_backend], "fourcc": "MJPG"}
        cameras = {
            name: OpenCVCameraConfig(index_or_path=index, width=config.CAMERA_WIDTH, height=config.CAMERA_HEIGHT, fps=self.fps, **extra)
            for name, index in self.cameras.items()
        }
        self.robot = SO101Follower(
            SO101FollowerConfig(port=self.follower_port, id=self.follower_id, cameras=cameras)
        )
        self.teleop = SO101Leader(SO101LeaderConfig(port=self.leader_port, id=self.leader_id))

    def _open_dataset(self) -> None:
        from lerobot.common.control_utils import sanity_check_dataset_robot_compatibility
        from lerobot.configs.dataset import DatasetRecordConfig
        from lerobot.datasets import (
            LeRobotDataset,
            VideoEncodingManager,
            aggregate_pipeline_dataset_features,
            create_initial_features,
        )
        from lerobot.processor import make_default_processors
        from lerobot.utils.constants import HF_LEROBOT_HOME
        from lerobot.utils.feature_utils import combine_feature_dicts

        teleop_proc, robot_proc, obs_proc = make_default_processors()
        self._processors = (teleop_proc, robot_proc, obs_proc)
        features = combine_feature_dicts(
            aggregate_pipeline_dataset_features(
                pipeline=teleop_proc,
                initial_features=create_initial_features(action=self.robot.action_features),
                use_videos=True,
            ),
            aggregate_pipeline_dataset_features(
                pipeline=obs_proc,
                initial_features=create_initial_features(observation=self.robot.observation_features),
                use_videos=True,
            ),
        )
        cfg = DatasetRecordConfig(repo_id=self.repo_id, single_task=self.task, fps=self.fps, push_to_hub=False)
        num_cameras = len(self.robot.cameras)
        base = Path(self.root) if self.root else Path(HF_LEROBOT_HOME)
        info_path = base / self.repo_id / "meta" / "info.json"
        existing = info_path.exists()
        codecs = None
        if existing:
            import json

            info = json.loads(info_path.read_text(encoding="utf-8"))
            codecs = {
                feature.get("info", {}).get("video.codec")
                for feature in info.get("features", {}).values()
                if feature.get("dtype") == "video"
            }
        self.fast_encoding = use_fast_encoding(codecs)
        if self.fast_encoding:
            cfg.streaming_encoding = True
            cfg.rgb_encoder.vcodec = "h264"
            cfg.rgb_encoder.preset = "ultrafast"
        common = dict(
            root=(base / self.repo_id),
            batch_encoding_size=cfg.video_encoding_batch_size,
            rgb_encoder=cfg.rgb_encoder,
            depth_encoder=cfg.depth_encoder,
            encoder_threads=cfg.encoder_threads,
            streaming_encoding=cfg.streaming_encoding,
            encoder_queue_maxsize=cfg.encoder_queue_maxsize,
        )
        if existing:
            self.dataset = LeRobotDataset.resume(
                self.repo_id,
                image_writer_processes=cfg.num_image_writer_processes if num_cameras > 0 else 0,
                image_writer_threads=cfg.num_image_writer_threads_per_camera * num_cameras,
                **common,
            )
            sanity_check_dataset_robot_compatibility(self.dataset, self.robot, self.fps, features)
            self.resumed = True
        else:
            self.dataset = LeRobotDataset.create(
                self.repo_id,
                self.fps,
                robot_type=self.robot.name,
                features=features,
                use_videos=True,
                image_writer_processes=cfg.num_image_writer_processes,
                image_writer_threads=cfg.num_image_writer_threads_per_camera * num_cameras,
                **common,
            )
        self._encoding_manager = VideoEncodingManager(self.dataset)
        self._encoding_manager.__enter__()

    def _start_display(self) -> None:
        if not self.display:
            return
        # rerun's viewer is an executable next to python; make it findable without activating the venv.
        os.environ["PATH"] = str(Path(sys.executable).parent) + os.pathsep + os.environ.get("PATH", "")
        try:
            from lerobot.utils.visualization_utils import init_visualization

            init_visualization("rerun", session_name="recording")
            self._display_on = True
        except Exception as error:
            print(f"Affichage des caméras indisponible ({error}). L'enregistrement continue sans.")

    def open(self) -> None:
        _quiet_libraries()
        self._build_devices()
        self._open_dataset()
        self._start_display()
        # Connect the leader first, as lerobot-record does, so the follower is not left idle.
        connect_or_explain(self.teleop, self.leader_port)
        connect_or_explain(self.robot, self.follower_port)
        self._start_following()

    # ---- follower mirrors the leader while the menu waits --------------------

    def _follow_loop(self) -> None:
        # Between episodes: the follower keeps copying the leader and the camera
        # views stay live in Rerun (nothing is written to the dataset).
        log = None
        if self._display_on:
            from lerobot.utils.visualization_utils import log_visualization_data

            log = log_visualization_data
        period = 1.0 / self.fps
        preview_every = max(1, self.fps // PREVIEW_FPS)
        tick = 0
        while not self._follow_stop.is_set():
            started = time.perf_counter()
            try:
                action = self.teleop.get_action()
                self.robot.send_action(action)
                if log is not None and tick % preview_every == 0:
                    log("rerun", observation=self.robot.get_observation(), action=action, compress_images=True)
                tick += 1
            except Exception as error:
                self.follow_error = error
                return
            time.sleep(max(0.0, period - (time.perf_counter() - started)))

    def _start_following(self) -> None:
        self._follow_stop.clear()
        self._follow_thread = threading.Thread(target=self._follow_loop, daemon=True)
        self._follow_thread.start()

    def _stop_following(self) -> None:
        self._follow_stop.set()
        if self._follow_thread is not None:
            self._follow_thread.join(timeout=2.0)
            self._follow_thread = None

    # ---- one episode ---------------------------------------------------------

    def record_episode(self) -> EpisodeResult:
        from lerobot.scripts.lerobot_record import record_loop

        if self.follow_error is not None:
            raise RuntimeError(f"Le bras ne répond plus : {self.follow_error}")

        self._stop_following()
        events = {"exit_early": False, "rerecord_episode": False, "stop_recording": False}
        poller = _KeyPoller(events, self.episode_count + 1)
        teleop_proc, robot_proc, obs_proc = self._processors
        started = time.perf_counter()
        print(f"\n▶ ÉPISODE n°{self.episode_count + 1} : faites le geste avec le leader. 2 = stopper et sauvegarder.")
        poller.start()
        try:
            record_loop(
                robot=self.robot,
                events=events,
                fps=self.fps,
                teleop_action_processor=teleop_proc,
                robot_action_processor=robot_proc,
                robot_observation_processor=obs_proc,
                teleop=self.teleop,
                dataset=self.dataset,
                control_time_s=self.max_episode_s,
                single_task=self.task,
                display_data=self._display_on,
                display_mode="rerun",
                display_compressed_images=True,
            )
        finally:
            poller.stop()
            self._start_following()

        seconds = time.perf_counter() - started
        if events["rerecord_episode"] or seconds < 0.5:
            self.dataset.clear_episode_buffer()
            return EpisodeResult("discarded", seconds)

        if not self.fast_encoding:
            print("Sauvegarde de l'épisode (encodage vidéo), une quinzaine de secondes...")
        self.dataset.save_episode()
        return EpisodeResult("saved", seconds)

    # ---- shutdown --------------------------------------------------------------

    def close(self) -> None:
        self._stop_following()
        try:
            if self.dataset is not None:
                self.dataset.finalize()
        finally:
            if self._encoding_manager is not None:
                try:
                    self._encoding_manager.__exit__(None, None, None)
                except Exception:
                    pass
            if self.robot is not None:
                for camera in getattr(self.robot, "cameras", {}).values():
                    try:
                        camera.disconnect()
                    except Exception:
                        pass
                safe_disconnect(self.robot)
            if self.teleop is not None:
                safe_disconnect(self.teleop)
            if self._display_on:
                try:
                    from lerobot.utils.visualization_utils import shutdown_visualization

                    shutdown_visualization("rerun")
                except Exception:
                    pass
