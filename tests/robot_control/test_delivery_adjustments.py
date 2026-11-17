"""Live offsets, bounded detector regions and preparation off the motor tick."""
import numpy as np
import pytest


def test_delivery_look_explicitly_searches_exchange_and_skips_landscape(tmp_path, monkeypatch):
    from tests.robot_control.test_auto import controller, piece
    import robot_control.auto.controller as module
    loop,_,_=controller(tmp_path,monkeypatch,[])
    calls=[]
    def analyse(*args,**kwargs):
        calls.append(kwargs)
        return [piece(1,(.4625,-.1135))]
    monkeypatch.setattr(module,'analyse',analyse)
    loop._cross_checked=lambda pieces:pytest.fail('No landscape cross-check for the delivery measurement')
    _,found=loop.look(delivery=True)
    assert len(found)==1
    assert calls[0]['bounds'] is None
    assert calls[0]['regions']==[((.4375,.5375),(-.1885,-.0885))]


def test_offset_settings_are_bounded_and_only_acknowledged_at_next_piece(tmp_path):
    from robot_control.auto.runtime import RuntimeTuning,request_settings,validate_settings
    from tests.robot_control.test_live_settings import INITIAL
    for bad in (11,float('nan'),True):
        with pytest.raises(ValueError):validate_settings({**INITIAL,'drop_dx_mm':bad})
    tuning=RuntimeTuning(tmp_path,INITIAL)
    initial=tuning.snapshot()
    wanted={**initial['settings'],'drop_dx_mm':5.,'drop_dy_mm':-3.}
    request_settings(tmp_path,wanted,initial['revision'],initial['session_id'])
    tuning.mark_prediction(tuning.snapshot(),.55)
    assert tuning.status()['active']['drop_dx_mm']==0
    assert tuning.status()['pending_piece']
    tuning.begin_piece(drop_offsets=(5.,-3.))
    assert tuning.status()['active']['drop_dx_mm']==5
    assert not tuning.status()['pending_piece']


def test_drop_planner_caches_corrections_and_leaves_calibration_in_memory_only():
    from robot_control.target.drops import DropPlanner
    from tests.robot_control.test_centered_delivery import path,LinearArm
    original=path();before=original.orders.copy()
    planner=DropPlanner({'case_1_1':original},{'case_1_1':np.array([.015,.024])},LinearArm())
    first=planner.prepare('case_1_1',1.,-1.)
    assert planner.prepare('case_1_1',1.,-1.) is first
    np.testing.assert_allclose(first.release_point[:2],[.016,.023],atol=1e-5)
    np.testing.assert_array_equal(original.orders,before)


def test_session_runner_prepares_before_handing_request_to_motor_loop():
    from types import SimpleNamespace
    from robot_control.auto.session import Bridge,SessionRunner
    from robot_control.auto.controller import RunResult
    bridge=Bridge()
    prepared=object()
    def prepare(case,dx,dy):
        assert bridge.request is None
        assert (case,dx,dy)==('case_1_1',2.,-1.)
        return prepared
    original=bridge.submit
    def submit(piece,case):
        assert piece.prepared_drop is prepared
        original(piece,case);bridge.finish(RunResult(True))
    bridge.submit=submit
    runner=SessionRunner(bridge,prepare_drop=prepare)
    piece=SimpleNamespace(drop_offsets_mm=(2.,-1.), conform=True)
    assert runner.run(piece,'case_1_1').success


def test_analysis_regions_include_exchange_without_changing_pick_target():
    from tests.robot_control.test_conformity import TOP,mat,with_discs
    from robot_control.target.conformity import analyse,WORK_AREA_M
    # TOP sees x=0.3 m at pixel 560; still in-frame but outside the pick bounds.
    image=with_discs(((400,300),10,(255,140,20)),((560,260),10,(255,140,20)))
    areas=[WORK_AREA_M,((.27,.35),(-.15,-.05))]
    both=analyse(image,mat(),TOP,bounds=None,regions=areas)
    picked=analyse(image,mat(),TOP)
    assert len(both)==2 and len(picked)==1
    np.testing.assert_allclose(both[0].centre_m,picked[0].centre_m)
    np.testing.assert_array_equal(both[0].outline_px,picked[0].outline_px)


def test_new_request_during_preparation_does_not_acknowledge_an_unprepared_offset(tmp_path):
    from robot_control.auto.runtime import RuntimeTuning,request_settings
    from tests.robot_control.test_live_settings import INITIAL
    tuning=RuntimeTuning(tmp_path,INITIAL)
    initial=tuning.snapshot()
    wanted={**initial['settings'],'drop_dx_mm':4.,'triangle_roll':True}
    request_settings(tmp_path,wanted,initial['revision'],initial['session_id'])
    tuning.mark_prediction(tuning.snapshot(),.55)
    assert not tuning.status()['active']['triangle_roll']
    tuning.begin_piece(drop_offsets=(0.,0.),triangle_settings=(0.,False))
    assert tuning.status()['active']['drop_dx_mm']==0
    assert not tuning.status()['active']['triangle_roll']
    assert tuning.status()['pending_piece']


def test_bad_offset_does_not_submit_any_motion_request():
    from types import SimpleNamespace
    from robot_control.auto.session import Bridge,SessionRunner
    bridge=Bridge()
    def refuse(*args):raise ValueError('Cible inaccessible')
    result=SessionRunner(bridge,prepare_drop=refuse).run(SimpleNamespace(drop_offsets_mm=(10.,10.),conform=True),'case_1_1')
    assert result.stopped and bridge.request is None


def test_actual_detector_finds_delivered_piece_outside_the_pick_bounds(tmp_path):
    import cv2
    from types import SimpleNamespace
    from robot_control.auto.controller import AutoController
    from robot_control.auto.state import AutoState
    from robot_control.twin.camera import Camera
    from tests.robot_control.test_conformity import mat
    from tests.robot_control.test_auto import SCENE
    camera=Camera(f=400.,k1=0.,rvec=np.array([np.pi,0,0]),tvec=np.array([0.,0.,.8]))
    image=mat()
    pixel=camera.project(np.array([[.4625,-.1135,.0135]]))[0]
    cv2.circle(image,tuple(np.round(pixel).astype(int)),7,(255,140,20),-1)
    source=SimpleNamespace(snapshot=lambda:image,empty=mat(),top_camera=camera,base_xy=(.27,.035),tip_xy=(.26,-.1))
    loop=AutoController(source,None,SCENE,AutoState(tmp_path),['case_1_1'],measure_deliveries=True)
    _,found=loop.look(delivery=True)
    assert len(found)==1 and found[0].shape=='circle'
    np.testing.assert_allclose(found[0].centre_m,(.4625,-.1135),atol=.004)
