import threading
import time

import numpy as np
import pytest

from robot_control.auto.chunker import LiveChunker


def chunk_of(value: float, n: int = 10) -> np.ndarray:
    return np.full((n, 6), value)


def test_sync_computes_inline_when_empty_and_plays_in_order():
    calls = []

    def predict(frame):
        calls.append(frame)
        return chunk_of(len(calls))

    chunker = LiveChunker(predict, "sync", chunk=10)
    orders = [chunker.act(lambda: "obs") for _ in range(12)]
    assert [o[0] for o in orders[:10]] == [1.0] * 10      # first chunk, played to the end
    assert orders[10][0] == 2.0 and len(calls) == 2       # empty queue: a second chunk, asked inline


def test_async_returns_none_until_the_chunk_arrives_then_blends():
    gate = threading.Event()

    def predict(frame):
        gate.wait(2)
        return chunk_of(5.0)

    chunker = LiveChunker(predict, "async", chunk=10, threshold=0.7)
    assert chunker.act(lambda: "obs") is None             # asked, still computing
    gate.set()
    for _ in range(100):
        order = chunker.act(lambda: "obs")
        if order is not None:
            break
        time.sleep(0.01)
    assert order is not None and order[0] == 5.0


def test_async_asks_for_the_next_chunk_before_the_queue_is_empty():
    asked = []

    def predict(frame):
        asked.append(frame)
        return chunk_of(1.0)

    chunker = LiveChunker(predict, "async", chunk=10, threshold=0.7)
    for _ in range(300):
        chunker.act(lambda: "obs")
        time.sleep(0.002)
    assert len(asked) >= 3


def test_reset_discards_a_result_still_being_computed():
    gate = threading.Event()

    def predict(frame):
        gate.wait(2)
        return chunk_of(9.0)

    chunker = LiveChunker(predict, "async", chunk=10)
    chunker.act(lambda: "old")
    chunker.reset()                                       # new piece
    gate.set()
    time.sleep(0.1)
    assert chunker.queue == {} and chunker._result is None


def test_an_error_in_the_thread_is_raised_in_the_control_loop():
    def predict(frame):
        raise RuntimeError("cuda out of memory")

    chunker = LiveChunker(predict, "async", chunk=10)
    chunker.act(lambda: "obs")
    time.sleep(0.1)
    with pytest.raises(RuntimeError):
        chunker.act(lambda: "obs")
