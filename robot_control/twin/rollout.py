"""Try a policy in the twin: it looks at the three simulated cameras and the joint values, sends orders, the simulated arm
follows them like the real one (servo.py), takes the piece if it closes on it, and the run is scored.

The policy is anything with `act(observation) -> order or None` (None: no order yet, the arm holds still). A model that
predicts chunks of orders is wrapped by `ChunkScheduler`, which reproduces the timeline of the real runs: the model takes
some time to answer (`latency_ticks`), either the arm waits for it (synchronous) or the next chunk is asked early and
faded in (asynchronous, the client of robot_control/modes/async_inference.py).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import cv2
import numpy as np

from robot_control.modes.async_inference import ramp_merge
from robot_control.twin.dynamics import GraspTracker, Servo, in_zone
from robot_control.twin.export import build_meta, frame_name, piece_info
from robot_control.twin.sim import CAMERA_NAMES

FPS = 30


class ChunkScheduler:
    """Turns a model that predicts chunks of orders into one order per tick, with the model's latency."""

    def __init__(self, predict: Callable, mode: str = "async", chunk: int = 50, latency_ticks: int = 14, threshold: float = 0.7):
        if mode not in ("sync", "async"):
            raise ValueError(f"Mode inconnu : {mode} (sync ou async).")
        self.predict, self.mode, self.chunk = predict, mode, chunk
        self.latency_ticks, self.threshold = latency_ticks, threshold
        self.reset()

    def reset(self) -> None:
        self.queue: dict[int, np.ndarray] = {}
        self.executed = 0                      # step number of the next order to play
        self.pending = None                    # (tick of arrival, step of the first order, chunk)
        self.tick = -1

    def act(self, observation):
        self.tick += 1
        if self.pending is not None and self.tick >= self.pending[0]:
            _, first_step, orders = self.pending
            self.pending = None
            incoming = {first_step + i: orders[i] for i in range(len(orders))}
            self.queue = incoming if self.mode == "sync" else ramp_merge(self.queue, incoming, self.executed - 1)
        if self.pending is None:
            ready = not self.queue if self.mode == "sync" else len(self.queue) / self.chunk <= self.threshold
            if ready:
                orders = np.asarray(self.predict(observation), float)[: self.chunk]
                self.pending = (self.tick + self.latency_ticks, self.executed, orders)
                if self.latency_ticks == 0:
                    return self.act_arrived()
        if not self.queue:
            return None
        step = min(self.queue)
        order = self.queue.pop(step)
        self.executed = step + 1
        return order

    def act_arrived(self):
        _, first_step, orders = self.pending
        self.pending = None
        self.queue = {first_step + i: orders[i] for i in range(len(orders))}
        step = min(self.queue)
        self.executed = step + 1
        return self.queue.pop(step)


class ReplayPolicy:
    """Plays back the orders of a recorded episode, one per tick (a way to check the simulator against what really happened)."""

    def __init__(self, orders):
        self.orders = np.asarray(orders, float)
        self.index = 0

    def reset(self) -> None:
        self.index = 0

    def act(self, observation):
        order = self.orders[min(self.index, len(self.orders) - 1)]
        self.index += 1
        return order


@dataclass
class Observation:
    """What a policy sees at one tick. The images are drawn only if asked for (a render costs about 0.2 s)."""

    state: np.ndarray
    task: str
    _render: Callable[[], dict[str, np.ndarray]]
    _images: dict | None = field(default=None, repr=False)

    @property
    def images(self) -> dict[str, np.ndarray]:
        if self._images is None:
            self._images = self._render()
        return self._images


@dataclass
class RolloutResult:
    success: bool
    piece_end: tuple[float, float]
    ticks: int
    pick_tick: int | None
    release_tick: int | None
    states: np.ndarray
    orders: np.ndarray
    stalled_ticks: int
    folder: Path | None = None


class Rollout:
    def __init__(self, sim, fps: int = FPS):
        self.sim, self.fps = sim, fps

    def run(self, policy, shape: str, piece_xy, task: str, seconds: float, zone: dict, rest_state,
            record_to: Path | None = None, record_every: int = 3, name: str = "SIM_run") -> RolloutResult:
        sim = self.sim
        servo = Servo(rest_state)
        grasp = GraspTracker(shape)
        piece, piece_z = tuple(float(v) for v in piece_xy), 0.0
        start = piece
        sim.set_state(servo.state)
        sim.place_piece(shape, piece, piece_z)
        last_order = np.asarray(rest_state, float)
        states, orders, written = [], [], []
        pick_tick = release_tick = None
        stalled = 0
        held_before = False
        if record_to is not None:
            record_to = Path(record_to)
            record_to.mkdir(parents=True, exist_ok=True)
        if hasattr(policy, "reset"):
            policy.reset()
        for tick in range(int(seconds * self.fps)):
            if getattr(policy, "finished", False):
                break                                  # a policy that knows it is done (the v2 loop, arm back at rest)
            observation = Observation(servo.state.copy(), task, sim.render)
            order = policy.act(observation)
            if order is None:
                stalled += 1
                order = last_order
            last_order = np.asarray(order, float)
            floor = grasp.hold_opening if grasp.holding else None
            servo.step(last_order, gripper_floor=floor)
            sim.set_state(servo.state)
            held = grasp.update(sim.tool_point(), servo.state[5], last_order[5], piece)
            piece, piece_z = held.piece_xy, held.piece_z
            if held.holding and not held_before and pick_tick is None:
                pick_tick = tick
            if held_before and not held.holding:
                release_tick = tick
            held_before = held.holding
            sim.place_piece(shape, piece, piece_z)
            states.append(servo.state.copy())
            orders.append(last_order.copy())
            if record_to is not None and tick % record_every == 0:
                for camera, image in sim.render().items():           # drawn after the move: what the cameras show now
                    cv2.imwrite(str(record_to / frame_name(camera, len(written))), image, [cv2.IMWRITE_JPEG_QUALITY, 88])
                written.append(tick)
        success = in_zone(piece, zone) and not grasp.holding
        if record_to is not None:
            info = piece_info(shape, start, piece, pick_tick, release_tick, record_every)
            meta = build_meta("SIM", 0, self.fps, record_every, np.array(states), np.array(orders), sorted(CAMERA_NAMES), info)
            meta["task"] = task
            meta["success"] = bool(success)
            (record_to / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
        return RolloutResult(success, piece, len(states), pick_tick, release_tick, np.array(states), np.array(orders), stalled, record_to)
