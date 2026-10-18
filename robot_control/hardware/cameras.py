"""Opening webcams the same way on every screen of the launcher.

On Windows, OpenCV's default backend (Media Foundation) can take about 30 s
per camera index and sometimes never delivers a frame from a USB webcam, which
makes camera probing look frozen. DirectShow answers in about a second, so it
is used for our own capture and passed to `lerobot-record` too, so both use the
same camera numbering. MJPG is asked from the camera because uncompressed video
from three webcams can saturate one USB controller.
"""

from __future__ import annotations

import os
import sys

from robot_control import config

os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")

FOURCC = "MJPG"


def lerobot_backend_name() -> str | None:
    """Backend name for LeRobot's camera config (None keeps its default)."""
    return "DSHOW" if sys.platform == "win32" else None


def open_camera(index: int, width: int = config.CAMERA_WIDTH, height: int = config.CAMERA_HEIGHT):
    import cv2

    try:
        cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR)
    except AttributeError:
        pass
    backend = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
    capture = cv2.VideoCapture(index, backend)
    capture.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*FOURCC))
    capture.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    capture.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    return capture
