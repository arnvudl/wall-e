from robot_control.hardware.port_finder import find_disconnected_port


def test_returns_the_device_present_before_but_missing_after():
    before = ["COM3", "COM4"]
    after = ["COM4"]

    assert find_disconnected_port(before, after) == "COM3"


def test_returns_none_when_nothing_disappeared():
    before = ["COM3", "COM4"]
    after = ["COM3", "COM4"]

    assert find_disconnected_port(before, after) is None


def test_returns_none_when_more_than_one_device_disappeared():
    before = ["COM3", "COM4", "COM5"]
    after = ["COM5"]

    assert find_disconnected_port(before, after) is None
