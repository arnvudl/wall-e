from types import SimpleNamespace

import pytest


@pytest.fixture(autouse=True)
def _no_real_sleep(monkeypatch):
    monkeypatch.setattr("robot_control.hardware.session.time.sleep", lambda _seconds: None)

from robot_control.hardware.session import ArmConnectionError, connect_or_explain


class _FakeBus:
    def __init__(self, answering_ids):
        self._answering = answering_ids
        self.motors = {
            "shoulder_pan": SimpleNamespace(id=1, model="sts3215"),
            "shoulder_lift": SimpleNamespace(id=2, model="sts3215"),
            "gripper": SimpleNamespace(id=6, model="sts3215"),
        }
        self.model_number_table = {"sts3215": 777}
        self.closed = False
        self.port_handler = SimpleNamespace(closePort=self._close)

    def _close(self):
        self.closed = True

    def ping(self, motor_id):
        return 777 if motor_id in self._answering else None


class _FakeRobot:
    def __init__(self, bus, error):
        self.bus = bus
        self._error = error
        self.connected_with = None

    def connect(self, calibrate=False):
        self.connected_with = calibrate
        if self._error is not None:
            raise self._error


def test_connect_or_explain_returns_the_robot_when_connection_succeeds():
    robot = _FakeRobot(_FakeBus({1, 2, 6}), error=None)

    assert connect_or_explain(robot, "COM7", calibrate=False) is robot
    assert robot.connected_with is False


def test_missing_motors_produce_a_clear_french_message_and_close_the_port():
    bus = _FakeBus({1, 6})
    robot = _FakeRobot(bus, error=RuntimeError("motor check failed"))

    with pytest.raises(ArmConnectionError) as excinfo:
        connect_or_explain(robot, "COM7", calibrate=False)

    message = str(excinfo.value)
    assert "COM7" in message
    assert "shoulder_lift" in message
    assert "so101 motors" in message
    assert bus.closed is True


def test_port_that_cannot_be_opened_mentions_the_port_and_how_to_find_it():
    robot = _FakeRobot(_FakeBus(set()), error=ConnectionError("cannot open"))

    with pytest.raises(ArmConnectionError) as excinfo:
        connect_or_explain(robot, "COM9", calibrate=False)

    message = str(excinfo.value)
    assert "COM9" in message
    assert "so101 ports" in message


class _FlakyRobot:
    """Fails with the given errors one after another, then connects."""

    def __init__(self, bus, errors):
        self.bus = bus
        self._errors = list(errors)
        self.connect_calls = 0

    def connect(self, calibrate=False):
        self.connect_calls += 1
        if self._errors:
            raise self._errors.pop(0)


def test_transient_failure_is_retried_and_succeeds():
    robot = _FlakyRobot(_FakeBus({1, 2, 6}), [RuntimeError("no answer")])

    assert connect_or_explain(robot, "COM7", sleep=lambda s: None) is robot
    assert robot.connect_calls == 2


def test_persistent_failure_raises_after_all_attempts():
    bus = _FakeBus(set())
    robot = _FlakyRobot(bus, [RuntimeError("no answer")] * 5)

    with pytest.raises(ArmConnectionError):
        connect_or_explain(robot, "COM7", attempts=3, sleep=lambda s: None)
    assert robot.connect_calls == 3
    assert bus.closed


def test_port_error_is_not_retried():
    robot = _FlakyRobot(_FakeBus(set()), [ConnectionError("port busy")])

    with pytest.raises(ArmConnectionError):
        connect_or_explain(robot, "COM7", sleep=lambda s: None)
    assert robot.connect_calls == 1
