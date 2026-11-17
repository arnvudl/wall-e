"""Record what the arm sees and does during the automatic mode, to keep the good grasps for a later fine-tuning.

Press Rec on the page, let the arm work, press Stop, then keep or delete. Nothing is kept without the human's decision:
a recording waits in `_pending` until "Garder" (moved to the recordings folder) or "Supprimer" (sent to the Recycle Bin).

Light on the processor: the control loop only copies the pictures every `every` ticks and puts them in a queue; a thread encodes them
(JPEG, outside the Python lock) and writes them. States and orders are tiny and stay in memory until Stop. If the thread falls
behind, pictures are dropped (counted), never the control loop slowed.

Layout of one recording:  <id>/episode.json  (meta, events: one per piece started (where it was, what was aimed at), one row per tick: tick, phase, task, state, action, image index or null)
                          <id>/images/<camera>/000000.jpg ...  (the cameras' own pictures, not erased)
"""

from __future__ import annotations

import json
import queue
import shutil
import subprocess
import threading
import time
from pathlib import Path

import cv2
import numpy as np

RECORDINGS_DIR = Path(__file__).resolve().parents[2] / "robot_control_data" / "recordings"


def send_to_recycle_bin(path: Path) -> None:
    """Windows Recycle Bin (never a permanent deletion)."""
    quoted = str(path).replace("'", "''")
    script = ("Add-Type -AssemblyName Microsoft.VisualBasic; [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteDirectory("
              f"'{quoted}','OnlyErrorDialogs','SendToRecycleBin')")
    subprocess.run(["powershell", "-NoProfile", "-Command", script], check=True, capture_output=True)


class Recorder:
    def __init__(self, root: Path = RECORDINGS_DIR, every: int = 2, recycle=send_to_recycle_bin, quality: int = 90):
        self.root, self.every, self.recycle, self.quality = Path(root), every, recycle, quality
        self.active = False
        self.dropped = 0
        self._rows: list[dict] = []
        self._events: list[dict] = []
        self._ticks = 0
        self._images = 0
        self._folder: Path | None = None
        self._queue: queue.Queue = queue.Queue(maxsize=60)
        self._thread: threading.Thread | None = None
        self._started = 0.0
        self._meta: dict = {}

    @property
    def pending_dir(self) -> Path:
        return self.root / "_pending"

    def start(self, meta: dict | None = None) -> str:
        identifier = time.strftime("%Y%m%d-%H%M%S")
        self._folder = self.pending_dir / identifier
        (self._folder / "images").mkdir(parents=True, exist_ok=True)
        self._rows, self._events, self._ticks, self._images, self.dropped = [], [], 0, 0, 0
        self._started, self._meta = time.time(), dict(meta or {})
        self._queue = queue.Queue(maxsize=60)
        self._thread = threading.Thread(target=self._write_images, daemon=True)
        self.active = True
        self._thread.start()
        return identifier

    def add(self, obs_frame: dict, action, phase: str = "", task: str = "") -> None:
        """One control tick. Cheap: copies the pictures every `every` ticks, never encodes here."""
        if not self.active:
            return
        index = None
        if self._ticks % self.every == 0:
            pictures = {key.removeprefix("observation.images."): np.array(value, copy=True)
                        for key, value in obs_frame.items() if key.startswith("observation.images.")}
            try:
                self._queue.put_nowait((self._images, pictures))
                index = self._images
                self._images += 1
            except queue.Full:
                self.dropped += 1
        self._rows.append({"tick": self._ticks, "phase": phase, "task": task, "image": index,
                           "state": [round(float(v), 3) for v in np.asarray(obs_frame["observation.state"]).ravel()[:6]],
                           "action": [round(float(v), 3) for v in np.asarray(action).ravel()[:6]]})
        self._ticks += 1

    def note(self, event: dict) -> None:
        """A fact about the moment (which piece, where, what was aimed at), kept with the tick it happened at. Cheap: a dict in a list."""
        if self.active:
            self._events.append({"tick": self._ticks, **event})

    def _write_images(self) -> None:
        while True:
            item = self._queue.get()
            if item is None:
                return
            index, pictures = item
            for camera, picture in pictures.items():
                folder = self._folder / "images" / camera
                folder.mkdir(parents=True, exist_ok=True)
                cv2.imwrite(str(folder / f"{index:06d}.jpg"), cv2.cvtColor(picture, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, self.quality])

    def status(self) -> dict:
        return {"active": self.active, "seconds": round(time.time() - self._started, 1) if self.active else 0.0,
                "images": self._images, "dropped": self.dropped}

    def stop(self) -> dict:
        """Ends the recording; it waits in `_pending`. Returns {"id", "seconds", "images", "ticks", "dropped"}."""
        self.active = False
        self._queue.put(None)
        if self._thread is not None:
            self._thread.join()
        seconds = round(time.time() - self._started, 1)
        info = {"id": self._folder.name, "seconds": seconds, "images": self._images, "ticks": self._ticks, "dropped": self.dropped}
        (self._folder / "episode.json").write_text(
            json.dumps({"meta": {**self._meta, **info, "every": self.every}, "events": self._events, "rows": self._rows}, ensure_ascii=False), encoding="utf-8")
        self._rows = []
        return info

    def keep(self, identifier: str) -> Path:
        source, target = self.pending_dir / identifier, self.root / identifier
        shutil.move(str(source), str(target))
        return target

    def delete(self, identifier: str) -> None:
        self.recycle(self.pending_dir / identifier)
