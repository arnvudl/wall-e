from types import SimpleNamespace

from robot_control.hardware.session import explain_motor_error, safe_disconnect


class _Bus:
    def __init__(self, failing_motors=()):
        self.motors = {name: SimpleNamespace(id=i) for i, name in enumerate(
            ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex"], start=1)}
        self._failing = set(failing_motors)
        self.torque_off = []
        self.closed = False
        self.port_handler = SimpleNamespace(closePort=self._close)

    def _close(self):
        self.closed = True

    def write(self, register, motor, value, **kwargs):
        if register == "Torque_Enable":
            if motor in self._failing:
                raise RuntimeError(f"Failed to write 'Torque_Enable' on {motor}. [RxPacketError] Overload error!")
            self.torque_off.append(motor)


def test_torque_is_cut_on_every_motor_even_when_one_refuses():
    bus = _Bus(failing_motors={"shoulder_lift"})
    arm = SimpleNamespace(bus=bus)

    failed = safe_disconnect(arm)

    assert bus.torque_off == ["shoulder_pan", "elbow_flex", "wrist_flex"]
    assert failed == ["shoulder_lift"]
    assert bus.closed is True


def test_safe_disconnect_never_raises_and_reports_nothing_when_all_is_well():
    bus = _Bus()

    assert safe_disconnect(SimpleNamespace(bus=bus)) == []
    assert bus.torque_off == ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex"]


def test_overload_error_is_explained_with_the_motor_id_and_a_power_cycle_hint():
    error = RuntimeError("Failed to write 'Goal_Position' on id_=2 with '1635' after 1 tries. [RxPacketError] Overload error!")

    message = explain_motor_error(error)

    assert "ID 2" in message
    assert "surcharge" in message
    assert "alimentation" in message


def test_unrelated_errors_are_not_explained():
    assert explain_motor_error(RuntimeError("something else")) is None
