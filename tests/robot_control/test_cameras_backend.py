from robot_control.hardware import cameras


def test_windows_uses_directshow(monkeypatch):
    monkeypatch.setattr(cameras.sys, "platform", "win32")
    assert cameras.lerobot_backend_name() == "DSHOW"


def test_other_platforms_keep_default_backend(monkeypatch):
    monkeypatch.setattr(cameras.sys, "platform", "linux")
    assert cameras.lerobot_backend_name() is None
