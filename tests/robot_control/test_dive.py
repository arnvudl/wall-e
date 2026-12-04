"""The dive (ticket A): the farther the piece from the arm's base, the lower the target posture is aimed."""

import json

import numpy as np
import pytest

from robot_control.target.drops import MAX_LOWER_MM, dive_mm


def test_no_dive_below_the_start_radius():
    assert dive_mm(0.0, 150.0, 200.0, 5.0) == 0.0
    assert dive_mm(0.0, 200.0, 200.0, 5.0) == 0.0
    assert dive_mm(4.0, 120.0, 200.0, 5.0) == 4.0                  # the constant « Grasp lower » still applies


def test_the_dive_grows_linearly_beyond_the_start_radius():
    assert dive_mm(0.0, 250.0, 200.0, 5.0) == pytest.approx(2.5)
    assert dive_mm(0.0, 300.0, 200.0, 5.0) == pytest.approx(5.0)
    assert dive_mm(3.0, 300.0, 200.0, 5.0) == pytest.approx(8.0)   # added to the constant


def test_the_dive_is_capped():
    assert dive_mm(0.0, 1000.0, 100.0, 15.0) == MAX_LOWER_MM == 30.0
    assert dive_mm(25.0, 400.0, 200.0, 10.0) == 30.0


@pytest.mark.parametrize("radius", [0.0, 150.0, 250.0, 400.0])
def test_a_zero_slope_keeps_the_behaviour_before_the_dive(radius):
    assert dive_mm(0.0, radius, 200.0, 0.0) == 0.0
    assert dive_mm(6.0, radius, 200.0, 0.0) == 6.0


def test_default_settings_do_not_dive():
    from robot_control.auto.runtime import EXTRA_DEFAULTS

    assert EXTRA_DEFAULTS['dive_from_mm'] == 200.0 and EXTRA_DEFAULTS['dive_per_100mm'] == 0.0


BASE = {'noise_scale': .55, 'near_noise_scale': None, 'num_steps': 10, 'inference': 'async'}


@pytest.mark.parametrize("key,value", [('dive_from_mm', 99.0), ('dive_from_mm', 401.0), ('dive_per_100mm', -1.0),
                                       ('dive_per_100mm', 16.0), ('dive_per_100mm', float('nan')), ('dive_per_100mm', True),
                                       ('dive_from_mm', '200')])
def test_out_of_range_dive_settings_are_refused(key, value):
    from robot_control.auto.runtime import validate_settings

    with pytest.raises(ValueError, match='plongée'):
        validate_settings({**BASE, key: value})


def test_valid_dive_settings_are_kept():
    from robot_control.auto.runtime import validate_settings

    kept = validate_settings({**BASE, 'dive_from_mm': 250, 'dive_per_100mm': 5})
    assert kept['dive_from_mm'] == 250.0 and kept['dive_per_100mm'] == 5.0


def test_the_radius_is_measured_from_the_calibrated_arm_base():
    from robot_control.auto.session import ARM_BASE_FILE, _base_radius_mm

    base = json.loads(ARM_BASE_FILE.read_text(encoding='utf-8'))
    assert _base_radius_mm((base['x_m'], base['y_m'])) == pytest.approx(0.0)
    assert _base_radius_mm((base['x_m'] + 0.3, base['y_m'] + 0.4)) == pytest.approx(500.0)
    assert _base_radius_mm(None) is None


def test_the_session_dives_more_for_a_far_piece_and_notes_it(tmp_path):
    from robot_control.auto.recorder import Recorder
    from robot_control.auto.runtime import RuntimeTuning, request_settings
    from robot_control.auto.session import ARM_BASE_FILE, SessionLoop, _base_radius_mm
    from robot_control.auto.state import write_json
    from robot_control.rerun_view.kinematics import ArmKinematics
    from robot_control.target.trial import V2Trial
    from tests.robot_control.test_session import Bridge, DropStub, LiveChunker, frame, erase

    try:
        kin = ArmKinematics.from_file()
    except (OSError, FileNotFoundError):
        pytest.skip("modèle 3D du bras absent")
    base = json.loads(ARM_BASE_FILE.read_text(encoding='utf-8'))
    target = np.array([5.0, -40.0, 55.0, 35.0])

    class Far:
        task, shape, conform = "Take the yellow hexagon", "hexagon", True
        centre_m = (base['x_m'] + 0.3, base['y_m'])                   # 300 mm from the base

    tuning = RuntimeTuning(tmp_path, dict(BASE), supports_target=True)
    snap = tuning.snapshot()
    request_settings(tmp_path, {**snap['settings'], 'dive_from_mm': 200.0, 'dive_per_100mm': 8.0}, snap['revision'], snap['session_id'])
    control = tmp_path / "control.json"
    control.write_text(json.dumps({"run": True}))
    logged: list = []
    loop = SessionLoop(Bridge(), lambda obs, wants, task, case, xy, **k: (V2Trial(DropStub(), target.copy()), "scene"),
                       LiveChunker(lambda f: np.zeros((50, 6)), "sync", chunk=50), wants_target=True, control_file=control,
                       log=logged.append, finish_ticks=2, runtime=tuning)
    loop.recorder = Recorder(tmp_path / "rec", every=1)
    loop.record_file = tmp_path / "record.json"
    write_json(loop.record_file, {"want": True, "decision": None})
    loop.step(frame(), erase)
    loop.bridge.submit(Far(), "case_2_1")
    loop.step(frame(), erase)
    assert _base_radius_mm(Far.centre_m) == pytest.approx(300.0)
    before = kin.tool_point(np.array([*target, 20.0, 0.5]))[2]
    after = kin.tool_point(np.array([*loop.trial.target, 20.0, 0.5]))[2]
    assert before - after == pytest.approx(0.008, abs=0.002)        # 8 mm per 100 mm, 100 mm beyond 200 mm
    assert any("abaissée de 8 mm (pièce à 300 mm" in line for line in logged)
    event = loop.recorder._events[-1]
    assert event["grasp_lower_mm"] == 8.0 and event["base_radius_mm"] == 300.0
    loop.recorder.stop()
