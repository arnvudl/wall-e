from robot_control.hardware import cameras


def test_windows_uses_directshow(monkeypatch):
    monkeypatch.setattr(cameras.sys, "platform", "win32")
    assert cameras.lerobot_backend_name() == "DSHOW"


def test_other_platforms_keep_default_backend(monkeypatch):
    monkeypatch.setattr(cameras.sys, "platform", "linux")
    assert cameras.lerobot_backend_name() is None


def test_mjpg_is_asked_after_the_picture_size(monkeypatch):
    """DirectShow can silently drop the pixel format when the size changes: MJPG must be the last setting (as LeRobot does)."""
    import cv2

    calls = []

    class FakeCapture:
        def __init__(self, index, backend):
            pass

        def set(self, prop, value):
            calls.append(prop)
            return True

    monkeypatch.setattr(cv2, "VideoCapture", FakeCapture)
    cameras.open_camera(0, 640, 360)
    assert calls.index(cv2.CAP_PROP_FOURCC) > calls.index(cv2.CAP_PROP_FRAME_WIDTH)
    assert calls.index(cv2.CAP_PROP_FOURCC) > calls.index(cv2.CAP_PROP_FRAME_HEIGHT)
