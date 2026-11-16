"""One order per tick from a model that predicts chunks of orders, on the real arm.

sync : the chunk is computed inline when the queue is empty (the arm waits).
async: the chunk is computed in a thread while the arm plays the current one; the next one is asked when the queue is down to
       `threshold` of a chunk, and the two are blended with `ramp_merge` (same logic as the twin's ChunkScheduler).
"""

from __future__ import annotations

import threading
import time
from typing import Callable

import numpy as np

from robot_control.modes.async_inference import ramp_merge


class LiveChunker:
    def __init__(self, predict: Callable, mode: str = "async", chunk: int = 50, threshold: float = 0.7):
        if mode not in ("sync", "async"):
            raise ValueError(f"Mode inconnu : {mode} (sync ou async).")
        self.predict, self.mode, self.chunk, self.threshold = predict, mode, chunk, threshold
        self.span = chunk                     # length of the last chunk received (it may be cut short or stretched live)
        self._lock = threading.Lock()
        self.generation = 0
        self.reset()

    def reset(self) -> None:
        """Forget everything (new piece): a result still being computed for the old one is thrown away."""
        with self._lock:
            self.generation += 1
            self.queue: dict[int, np.ndarray] = {}
            self.executed = 0
            self._result = None
            self._busy = False
            self.error: BaseException | None = None
            self.calculation_ms = None
            self.preparation_ms = 0.0
            self.chunks_calculated = 0
            self.wait_ticks = 0

    def _compute(self, generation: int, frame, first_step: int) -> None:
        started = time.perf_counter()
        try:
            orders = np.asarray(self.predict(frame), float)
            result, error = (first_step, orders), None
        except BaseException as exc:                 # reported on the next tick, in the control loop
            result, error = None, exc
        with self._lock:
            if generation == self.generation:
                self._result, self._busy = result, False
                self.error = error
                self.calculation_ms = (time.perf_counter() - started) * 1000
                self.chunks_calculated += 1

    def act(self, make_frame: Callable):
        """The next order, or None if no chunk has arrived yet. `make_frame()` builds the model's input; it is called only
        when a chunk is asked for."""
        if self.error is not None:
            raise self.error
        with self._lock:
            result, self._result = self._result, None
        if result is not None:
            first_step, orders = result
            self.span = max(1, len(orders))
            incoming = {first_step + i: orders[i] for i in range(len(orders))}
            # Late async chunks must drop expired steps even after the queue ran dry.
            self.queue = incoming if self.mode == "sync" else ramp_merge(self.queue, incoming, self.executed - 1)
        if not self._busy:
            ready = not self.queue if self.mode == "sync" else len(self.queue) / self.span <= self.threshold
            if ready:
                started = time.perf_counter()
                frame = make_frame()
                self.preparation_ms = (time.perf_counter() - started) * 1000
                with self._lock:
                    self._busy = True
                    generation = self.generation
                if self.mode == "sync":
                    self._compute(generation, frame, self.executed)
                    return self.act(lambda: frame) if self._result is not None else None
                threading.Thread(target=self._compute, args=(generation, frame, self.executed), daemon=True).start()
        if not self.queue:
            self.wait_ticks += 1
            return None
        step = min(self.queue)
        order = self.queue.pop(step)
        self.executed = step + 1
        return order

    def telemetry(self):
        with self._lock:
            return {'calculation_ms': self.calculation_ms, 'preparation_ms': self.preparation_ms,
                    'queue_actions': len(self.queue), 'queue_seconds': len(self.queue) / 30,
                    'chunks_calculated': self.chunks_calculated, 'wait_ticks': self.wait_ticks}
