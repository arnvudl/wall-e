from robot_control.hardware.port_finder import PortInfo
from robot_control.hardware.port_registry import (
    load_known_ports,
    resolve_port,
    save_known_port,
)


def test_save_then_load_round_trips_the_hwid(tmp_path):
    registry_path = tmp_path / "known_ports.json"

    save_known_port(registry_path, id="mon_bras_follower", hwid="USB VID:PID=1A86:7523 SER=A5")

    known = load_known_ports(registry_path)
    assert known["mon_bras_follower"] == "USB VID:PID=1A86:7523 SER=A5"


def test_save_is_idempotent_for_the_same_id(tmp_path):
    registry_path = tmp_path / "known_ports.json"

    save_known_port(registry_path, id="leader", hwid="AAA")
    save_known_port(registry_path, id="leader", hwid="BBB")

    known = load_known_ports(registry_path)
    assert known["leader"] == "BBB"


def test_resolve_port_finds_the_current_device_matching_a_known_hwid():
    available = [
        PortInfo(device="COM5", hwid="USB VID:PID=1A86:7523 SER=A5", description="USB-SERIAL"),
        PortInfo(device="COM6", hwid="USB VID:PID=1A86:7523 SER=B6", description="USB-SERIAL"),
    ]

    assert resolve_port("USB VID:PID=1A86:7523 SER=A5", available) == "COM5"


def test_resolve_port_returns_none_when_the_hwid_is_not_currently_connected():
    available = [PortInfo(device="COM6", hwid="SER=B6", description="USB-SERIAL")]

    assert resolve_port("SER=A5", available) is None


def test_resolve_port_ignores_the_usb_socket_so_a_replug_elsewhere_is_still_recognised():
    remembered = "USB VID:PID=1A86:55D3 SER=5B3D047953 LOCATION=1-4"
    available = [
        PortInfo(device="COM8", hwid="USB VID:PID=1A86:55D3 SER=5B3D047953 LOCATION=1-2", description="CH343"),
    ]

    assert resolve_port(remembered, available) == "COM8"
