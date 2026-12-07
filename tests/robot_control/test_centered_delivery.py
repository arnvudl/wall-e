"""Centred release paths and reported coordinates without motors or cameras."""
import numpy as np
import pytest

from robot_control.target.drops import DropPath


class LinearArm:
    def tool_point(self, state):
        return np.asarray(state, float)[:3] / 1000


def path():
    orders = np.zeros((100, 6))
    orders[:, :3] = [10, 20, 15]
    orders[40:60, 5] = np.linspace(0, 30, 20)
    orders[60:, 5] = 30
    return DropPath("case_1_1", orders, 40, np.array([.01, .02, .015]), "test")


def test_centering_moves_release_and_holds_it_while_opening_without_changing_gripper():
    from robot_control.target.drops import center_drop
    original = path()
    before = original.orders.copy()
    centered = center_drop(original, [.015, .024], LinearArm())
    np.testing.assert_allclose(LinearArm().tool_point(centered.orders[40]), [.015, .024, .015], atol=1e-5)
    np.testing.assert_allclose(centered.orders[40:54, :5], np.tile(centered.orders[40, :5], (14, 1)))
    np.testing.assert_array_equal(centered.orders[:, 5], before[:, 5])
    np.testing.assert_array_equal(centered.orders[0], before[0])
    np.testing.assert_array_equal(centered.orders[-1], before[-1])
    np.testing.assert_array_equal(original.orders, before)


def test_centering_refuses_unreachable_or_large_corrections():
    from robot_control.target.drops import center_drop
    with pytest.raises(ValueError):
        center_drop(path(), [.2, .2], LinearArm())
    class StuckArm:
        def tool_point(self, state):
            return np.array([.01, .02, .015])
    with pytest.raises(ValueError):
        center_drop(path(), [.015, .024], StuckArm())


def test_delivery_measurement_distinguishes_target_from_actual_and_rejects_ambiguity():
    from types import SimpleNamespace
    from robot_control.auto.delivery import delivery_measurement
    scene = {"zones": {"exchange": {"x": [.4, .5], "y": [-.2, -.1]}}}
    p = SimpleNamespace(shape="triangle", colour="rouge", centre_m=(.429, -.126), conform=True)
    event = delivery_measurement([p], "case_1_1", "triangle", scene)
    assert event["target_mm"] == {"x":425.0,"y":-125.0}
    assert event["measured_mm"] == {"x":429.0,"y":-126.0}
    assert event["measurement_valid"] and event["frame_id"] == "mat_aruco_0"
    assert event["yaw_deg"] is None
    assert not delivery_measurement([], "case_1_1", "triangle", scene)["measurement_valid"]
    assert not delivery_measurement([p,p], "case_1_1", "triangle", scene)["measurement_valid"]


def test_measurement_rejects_wrong_shape_and_fake_success_has_no_ready_signal():
    from types import SimpleNamespace
    from robot_control.auto.delivery import delivery_measurement
    scene={"zones":{"exchange":{"x":[.4,.5],"y":[-.2,-.1]}}}
    p=SimpleNamespace(shape="circle",colour="orange",centre_m=(.425,-.125),conform=True)
    event=delivery_measurement([p],"case_1_1","triangle",scene)
    assert not event["measurement_valid"] and event["measured_mm"] is None
    assert "ready" not in event


def test_real_controller_exports_fresh_coordinates_after_one_deposit(tmp_path, monkeypatch):
    from tests.robot_control.test_auto import piece, controller
    from robot_control.auto.controller import RunResult
    import json
    world=[piece(1,(.1,-.1),shape="triangle",colour="rouge")]
    loop,runner,state=controller(tmp_path,monkeypatch,world)
    loop.measure_deliveries=True
    calls=[]
    def deposit(target,case):
        calls.append(case)
        world[:]=[piece(1,(.4645,-.1145),shape="triangle",colour="rouge")]
        return RunResult(True)
    runner.run=deposit
    state.set_run(True)
    loop.turn()
    event=json.loads((tmp_path/'deliveries.jsonl').read_text().splitlines()[0])
    assert event['measurement_valid']
    assert event['measured_mm']=={'x':464.5,'y':-114.5}
    assert event['target_mm']=={'x':462.5,'y':-113.5}
    assert calls==['case_1_1'] and loop.delivered==1
    assert state.data['last_delivery']['id']==event['id']


def test_real_controller_stops_for_occupied_cell_or_unconfirmed_deposit(tmp_path, monkeypatch):
    from tests.robot_control.test_auto import piece,controller
    world=[piece(1,(.1,-.1)),piece(2,(.4625,-.1135))]
    loop,runner,state=controller(tmp_path,monkeypatch,world)
    loop.measure_deliveries=True
    state.set_run(True)
    assert loop.turn()=='stopped'
    assert runner.calls==[]
    world[:]=[world[0]]
    state.set_run(True)
    loop.turn()
    assert not state.data['last_delivery']['measurement_valid']
    assert not state.wants_to_run() and loop.delivered==0
    assert loop.failed == 0 and loop.unconfirmed == 1
    assert state.data['unconfirmed'] == 1


def test_camera_report_uses_geometric_centroid_not_the_mean_of_contour_samples():
    from types import SimpleNamespace
    from robot_control.auto.delivery import delivery_measurement
    class Camera:
        def backproject_to_plane(self, pixels, z):
            return np.c_[np.asarray(pixels)/1000, np.full(len(pixels),z)]
    p=SimpleNamespace(shape="triangle",colour="rouge",conform=True,centre_m=(.425,-.125),
                      outline_px=np.array([[410,-140],[440,-140],[420,-110],[410,-140]]))
    scene={"zones":{"exchange":{"x":[.4,.5],"y":[-.2,-.1]}}}
    event=delivery_measurement([p],"case_1_1","triangle",scene,camera=Camera())
    assert event['measured_mm']=={'x':423.3,'y':-130.0}


def test_new_attempt_invalidates_previous_coordinates_even_when_grasp_fails(tmp_path, monkeypatch):
    from tests.robot_control.test_auto import piece,controller
    world=[piece(1,(.1,-.1))]
    loop,runner,state=controller(tmp_path,monkeypatch,world,fail={1})
    loop.measure_deliveries=True
    state.set(last_delivery={'measurement_valid':True,'measured_mm':{'x':1,'y':2}})
    state.set_run(True)
    loop.turn()
    assert not state.data['last_delivery']['measurement_valid']
    assert state.data['last_delivery']['measured_mm'] is None


def test_post_delivery_snapshot_waits_for_a_renewed_camera_buffer(monkeypatch):
    from robot_control.auto.session import Bridge
    bridge=Bridge()
    for _ in range(7):bridge.push(np.zeros((2,2,3),np.uint8))
    monkeypatch.setattr('robot_control.auto.session.time.sleep',lambda seconds:bridge.push(np.full((2,2,3),123,np.uint8)))
    assert np.all(bridge.snapshot(wait_s=2,fresh=True)==123)
