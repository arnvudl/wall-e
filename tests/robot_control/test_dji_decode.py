"""A broken USB video packet must not become an image or kill a healthy stream."""
from types import SimpleNamespace

import av
import pytest

from robot_control.hardware.dji import decoded_frames


def packet(value):
    def decode():
        if isinstance(value,Exception):raise value
        return [value]
    return SimpleNamespace(decode=decode)


def bad():return av.error.InvalidDataError(1094995529,'invalid packet')


def test_corrupt_packets_are_skipped_and_good_frames_reset_budget():
    notices=[]
    capture=SimpleNamespace(demux=lambda **k:iter(map(packet,[bad(),bad(),'frame1',bad(),'frame2'])))
    assert list(decoded_frames(capture,on_invalid=notices.append,max_invalid=3))==['frame1','frame2']
    assert notices==[1,2,1]


def test_persistent_corruption_still_refuses_capture():
    capture=SimpleNamespace(demux=lambda **k:iter(map(packet,[bad(),bad(),bad(),'unreachable'])))
    with pytest.raises(RuntimeError,match='3 paquets'):
        list(decoded_frames(capture,max_invalid=3))


def test_device_io_failure_is_not_swallowed():
    capture=SimpleNamespace(demux=lambda **k:iter([packet(OSError('device gone'))]))
    with pytest.raises(OSError,match='device gone'):list(decoded_frames(capture))
