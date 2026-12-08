"""What the automatic mode shows and what it is told: two small JSON files and one picture, in robot_control_data/auto/.

state.json    written by the controller (status, queue, counters, last lines), read by the page;
control.json  written by the page (run or stop), read by the controller;
view.jpg      the top camera with every piece outlined (green: conform, red: not conform, yellow: next).
"""

from __future__ import annotations

import copy
import json
import os
import time
import threading
import uuid
from pathlib import Path

import cv2
import numpy as np

AUTO_DIR = Path(__file__).resolve().parents[2] / "robot_control_data" / "auto"
GREEN, RED, YELLOW, GREY = (60, 200, 90), (230, 60, 60), (255, 220, 40), (150, 150, 150)


WRITE_ATTEMPTS = 16


class Journal:
    """The arm's journal, append-only and numbered, kept in memory (no disk write): the page reads what it has not seen
    with `since(n)`. A new `session` (start, or « Effacer ») tells every page to start again from nothing."""

    MAX = 500

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._lines: list[tuple[int, str]] = []
        self._next = 0
        self.session = uuid.uuid4().hex[:8]

    def append(self, text: str) -> int:
        with self._lock:
            number = self._next
            self._next += 1
            self._lines.append((number, text))
            del self._lines[:-self.MAX]
            return number

    def reset(self) -> None:
        with self._lock:
            self._lines, self._next, self.session = [], 0, uuid.uuid4().hex[:8]

    def since(self, number: int = 0) -> dict:
        with self._lock:
            return {"session": self.session, "next": self._next, "lines": [{"n": n, "text": t} for n, t in self._lines if n >= number]}


def write_json(path: Path, data: dict) -> None:
    write_json_text(path, json.dumps(data, ensure_ascii=False))


def write_json_text(path: Path, text: str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f'.{path.name}.{uuid.uuid4().hex}.tmp')
    temporary.write_text(text, encoding="utf-8")
    # Windows can deny replacement while the page, the antivirus or the indexer reads the destination:
    # retry for about half a second (backoff 2 ms, 4 ms ... capped at 50 ms), then give up cleanly.
    for attempt in range(WRITE_ATTEMPTS):
        try:
            os.replace(temporary, path)
            return
        except PermissionError:
            if attempt == WRITE_ATTEMPTS - 1:
                try:
                    temporary.unlink()
                except OSError:
                    pass
                raise
            time.sleep(min(.05, .002 * 2 ** attempt))


def read_json(path: Path, default: dict) -> dict:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return dict(default)


def annotate(image_rgb: np.ndarray, pieces: list, current=None, abandoned=()) -> np.ndarray:
    """The picture with each piece outlined and numbered."""
    out = image_rgb.copy()
    for piece in pieces:
        points = np.round(piece.outline_px).astype(np.int32)
        colour = GREY if piece.number in abandoned else (GREEN if piece.conform else RED)
        thickness = 1
        if current is not None and piece.number == current:
            colour, thickness = YELLOW, 2
        cv2.polylines(out, [points], True, colour, thickness)
        x, y = points[:, 0].max() + 3, points[:, 1].min()
        cv2.putText(out, str(piece.number), (int(x), int(y) + 8), cv2.FONT_HERSHEY_SIMPLEX, 0.5, colour, 1, cv2.LINE_AA)
    return out


class AutoState:
    """The controller's side: keeps the counters and the last lines, writes state.json and view.jpg, reads control.json."""

    def __init__(self, folder: Path = AUTO_DIR, keep_lines: int = 12, background: bool = False):
        self._lock = threading.RLock()
        # background: state.json is written by a thread of its own, never by the caller. The arm's session asks for it:
        # its control loop logs and publishes through this object, and a Windows lock on state.json (the page, the
        # antivirus) made it wait up to half a second (seen in review, 25/11). Only the newest content is written.
        self._background = background
        self._pending: str | None = None
        self._wake = threading.Event()
        self._idle = threading.Event()
        self._idle.set()
        self._writer: threading.Thread | None = None
        self.save_errors = 0                 # state.json writes refused by Windows (skipped, never fatal)
        self._stats_reset_seen = None
        self._comparison = None
        self.folder = Path(folder)
        self.keep_lines = keep_lines
        self.journal = Journal()
        self.data = {"status": "arrêté", "message": "En attente.", "queue": [], "current": None,
                     "delivered": 0, "trashed": 0, "failed": 0, "unconfirmed": 0, "log": [], "updated": 0.0, "mode": ""}

    @property
    def state_file(self) -> Path:
        return self.folder / "state.json"

    @property
    def control_file(self) -> Path:
        return self.folder / "control.json"

    @property
    def view_file(self) -> Path:
        return self.folder / "view.jpg"

    @property
    def clear_file(self) -> Path:
        return self.folder / "clear.json"

    def request_stats_reset(self) -> None:
        write_json(self.folder / 'stats-reset.json', {'request': str(time.time_ns())})

    def take_stats_reset(self) -> bool:
        token = read_json(self.folder / 'stats-reset.json', {}).get('request')
        if token is None or token == self._stats_reset_seen:
            return False
        self._stats_reset_seen = token
        return True

    def request_clear(self) -> None:
        """The page's « Effacer le journal »: the controller wipes the log and forgets the pieces it had set aside."""
        write_json(self.clear_file, {"asked": time.time()})

    def take_clear(self) -> bool:
        """True once per request (the file is removed when read)."""
        try:
            self.clear_file.unlink()
            return True
        except FileNotFoundError:
            return False

    def clear_log(self) -> None:
        with self._lock:
            self.data["log"], self.data["message"] = [], ""
            self.journal.reset()
            self.save()

    def wants_to_run(self) -> bool:
        return bool(read_json(self.control_file, {"run": False}).get("run"))

    def set_run(self, run: bool) -> None:
        """Marche (automatic: the queue decides) or Arrêter. Either one cancels a pending request for a shape."""
        write_json(self.control_file, {"run": bool(run)})

    def request(self, shape: str) -> None:
        """Take one conform piece of this shape, then stop: the human chooses the piece."""
        write_json(self.control_file, {"run": True, "want": shape})

    def request_demo(self, seconds: int) -> None:
        if type(seconds) is not int or seconds not in (0, 120, 300):
            raise ValueError('Démo : choisissez 2 minutes, 5 minutes ou en continu.')
        write_json(self.control_file, {'run': True, 'demo': {'id': uuid.uuid4().hex, 'seconds': seconds}})

    def demo_request(self):
        control = read_json(self.control_file, {})
        return control.get('demo') if control.get('run') else None

    def wanted(self) -> str | None:
        control = read_json(self.control_file, {"run": False})
        return control.get("want") if control.get("run") else None

    def log(self, line: str) -> None:
        with self._lock:
            stamped = f"{time.strftime('%H:%M:%S')}  {line}"
            self.journal.append(stamped)
            self.data["log"] = (self.data["log"] + [stamped])[-self.keep_lines:]
            self.data["message"] = line
            self.save()

    def set(self, **fields) -> None:
        with self._lock:
            self.data.update(fields)
            if 'runtime' in fields:
                self.data['settings'] = {**self.data.get('settings', {}), **fields['runtime']['active']}
            self.save()

    def save(self) -> None:
        """state.json is only what the page shows: a write refused by Windows is skipped (the next save retries),
        it must never stop the motor loop. In background mode the content is handed to the writer thread: the caller
        never waits for the disk."""
        with self._lock:
            self.data["updated"] = time.time()
            if self._background:
                self._pending = json.dumps(self.data, ensure_ascii=False)
                self._idle.clear()
                if self._writer is None:
                    self._writer = threading.Thread(target=self._write_loop, name="state-writer", daemon=True)
                    self._writer.start()
                self._wake.set()
                return
            try:
                write_json(self.state_file, self.data)
            except OSError:
                self.save_errors += 1

    def _write_loop(self) -> None:
        while True:
            self._wake.wait()
            self._wake.clear()
            with self._lock:
                text, self._pending = self._pending, None
            if text is not None:
                try:
                    write_json_text(self.state_file, text)
                except OSError:
                    self.save_errors += 1
            with self._lock:
                if self._pending is None:
                    self._idle.set()

    def flush(self, timeout: float = 2.0) -> bool:
        """Wait until the last content asked for is on disk (end of session, tests). True when it is."""
        return self._idle.wait(timeout)

    def record_attempt(self, event: dict) -> None:
        """One line per try (ADR-002) in essais.jsonl, kept across sessions: shape, distance, outcome, reason."""
        with self._lock:
            self.folder.mkdir(parents=True, exist_ok=True)
            with (self.folder / "essais.jsonl").open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(event, ensure_ascii=False, allow_nan=False) + "\n")

    def record_delivery(self, event: dict) -> None:
        """Keep an append-only coordinate history outside the 12-line UI journal."""
        with self._lock:
            self.folder.mkdir(parents=True, exist_ok=True)
            with (self.folder / "deliveries.jsonl").open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(event, ensure_ascii=False, allow_nan=False) + "\n")
            self.data["last_delivery"] = event
            self.save()

    def comparison_snapshot(self):
        """A raw JPEG and its detections from the same observation; never read a newer live frame."""
        with self._lock:
            return copy.deepcopy(self._comparison)

    def save_view(self, image_rgb: np.ndarray, raw_rgb: np.ndarray | None = None, pieces=None) -> None:
        """The annotated picture for the page and, when given, the raw one (raw.jpg) to study a wrong detection afterwards."""
        self.folder.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(self.view_file), cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 85])
        if raw_rgb is not None:
            ok, data = cv2.imencode('.jpg', cv2.cvtColor(raw_rgb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])
            if ok:
                jpeg = data.tobytes()
                (self.folder / 'raw.jpg').write_bytes(jpeg)
                local = []
                for piece in (() if pieces is None else pieces):
                    outline = np.asarray(piece.outline_px, np.float32).reshape(-1, 1, 2)
                    moments = cv2.moments(outline)
                    if piece.shape is None or moments['m00'] <= 0:
                        continue
                    local.append({'shape': piece.shape, 'center_xy': [moments['m10']/moments['m00'], moments['m01']/moments['m00']]})
                with self._lock:
                    self._comparison = {'image_id': uuid.uuid4().hex, 'captured_at': time.time(), 'jpeg': jpeg,
                                        'width': raw_rgb.shape[1], 'height': raw_rgb.shape[0], 'local': local}
