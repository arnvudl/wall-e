"""ADR-005: pose measured in our frame -> pose in Pierre's zero, just before FORME_PRESENTE."""
import json
import math
import time

import pytest

from robot_control.link.romo_zero import DEFAULTS, settings, to_pierre


def test_triangle_tip_toward_plus_y_is_pierres_zero():
    assert to_pierre("TRIANGLE", (50, 50, 90))[2] == 0


def test_trial_of_08_12_minus_107_becomes_163():
    assert to_pierre("TRIANGLE", (58, 72, -107))[2] == 163


@pytest.mark.parametrize("theta", [-180, -91, -90, 0, 45, 89, 179])
def test_angle_always_in_protocol_range(theta):
    assert -180 <= to_pierre("TRIANGLE", (50, 50, theta))[2] <= 179


@pytest.mark.parametrize("theta,expected", [(0, (55, 50)), (90, (50, 55)), (180, (45, 50)), (-90, (50, 45))])
def test_triangle_centre_moves_4_6_mm_toward_the_tip(theta, expected):
    assert to_pierre("TRIANGLE", (50, 50, theta))[:2] == expected


def test_triangle_centre_shift_is_4_6_mm_before_rounding():
    for theta in (0, 37, 90, -143):
        dx = DEFAULTS["triangle_centre_shift_mm"] * math.cos(math.radians(theta))
        dy = DEFAULTS["triangle_centre_shift_mm"] * math.sin(math.radians(theta))
        assert math.hypot(dx, dy) == pytest.approx(4.6, abs=0.1)


def test_centre_stays_inside_the_square():
    assert to_pierre("TRIANGLE", (98, 1, -45))[:2] == (100, 0)


@pytest.mark.parametrize("shape,pose", [("ETOILE", (18, 67, 52)), ("HEXAGONE", (19, 32, 25)), ("ROND", (36, 36, 0))])
def test_other_shapes_unchanged(shape, pose):
    assert to_pierre(shape, pose) == pose


def test_gripper_mode_reverses_the_sign():
    config = {**DEFAULTS, "angle_mode": "pince"}
    assert to_pierre("TRIANGLE", (58, 72, -107), config)[2] == -163
    assert to_pierre("TRIANGLE", (50, 50, 90), config)[2] == 0


def test_stored_settings_match_the_adr():
    config, problem = settings()
    assert problem is None
    assert config["angle_offset_deg"]["TRIANGLE"] == -90 and config["angle_mode"] == "pose"
    assert config["triangle_centre_shift_mm"] == pytest.approx(4.6)


def test_broken_or_missing_file_falls_back_to_adr_values(tmp_path):
    broken = tmp_path / "frame.json"
    broken.write_text("{not json", encoding="utf-8")
    config, problem = settings(broken)
    assert config == DEFAULTS and "illisibles" in problem
    config, problem = settings(tmp_path / "absent.json")
    assert config == DEFAULTS and problem
    broken.write_text(json.dumps({"pierre": {"angle_mode": "autre"}}), encoding="utf-8")
    config, problem = settings(broken)
    assert config == DEFAULTS and "angle_mode" in problem


def test_conversion_is_negligible_next_to_the_send():
    start = time.perf_counter()
    for _ in range(1000):
        to_pierre("TRIANGLE", (58, 72, -107), settings()[0])
    assert (time.perf_counter() - start) / 1000 < 0.002      # file read + arithmetic: well under 2 ms per send


def test_saved_offsets_are_read_back_and_any_sign_works(tmp_path):
    from robot_control.link.romo_zero import save
    frame = tmp_path / "frame.json"
    assert save({"TRIANGLE": 45, "ETOILE": -72, "HEXAGONE": 0, "ROND": 0}, "pose", frame) is None
    config, problem = settings(frame)
    assert problem is None and config["angle_offset_deg"]["TRIANGLE"] == 45
    assert to_pierre("TRIANGLE", (50, 50, 170), config)[2] == -145
    assert to_pierre("ETOILE", (50, 50, 10), config)[2] == -62
