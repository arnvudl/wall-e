"""Shadow comparison: independent failures, symmetric angles and executed-drop hook."""
from types import SimpleNamespace
import numpy as np
import pytest
from robot_control.auto.camera_comparison import compare_poses, summarize, Comparison, fit_dji_camera
from robot_control.twin.camera import Camera
from robot_control.twin.calibration import marker_corners_world


def test_pose_comparison_respects_shape_symmetry():
    a={'ok':True,'pose':[20,30,59]};b={'ok':True,'pose':[23,34,1]}
    result=compare_poses(a,b,'hexagon')
    assert result['distance_mm']==5 and result['angle_delta_deg']==2
    assert compare_poses(a,b,'circle')['angle_delta_deg'] is None
    assert compare_poses(a,b,'triangle')['angle_delta_deg']==58
    assert compare_poses({'ok':False},b,'hexagon') is None


def test_failures_stay_in_denominator_and_no_false_accuracy_claim():
    events=[{'shape':'circle','cell':'case_1_1','top':{'ok':False},'dji':{'ok':True},'delta':None},
            {'shape':'circle','cell':'case_1_1','top':{'ok':True},'dji':{'ok':True},
             'delta':{'distance_mm':2,'angle_delta_deg':None}}]
    result=summarize(events)
    assert result['total']==2 and result['top_success']==1 and result['dji_success']==2
    assert result['paired']==1 and result['within_3mm']==1
    assert result['accuracy_validated'] is False


def test_each_camera_is_attempted_even_when_the_other_fails(tmp_path):
    calls=[]
    def top(shape,folder):calls.append('top');raise ValueError('absente')
    def dji(shape,folder):calls.append('dji');return {'ok':True,'pose':[20,30,0]}
    comparison=Comparison(tmp_path,top,dji,rest=lambda:True,wait=lambda seconds:None)
    result=comparison.run('circle','case_1_1')
    assert set(calls)=={'top','dji'}
    assert not result['top']['ok'] and result['dji']['ok']
    assert comparison.summary()['total']==1


def test_no_image_or_measurement_without_measured_rest(tmp_path):
    def forbidden(*args):raise AssertionError('must not capture')
    comparison=Comparison(tmp_path,forbidden,forbidden,rest=lambda:False,wait=lambda s:None)
    result=comparison.run('triangle','case_1_2')
    assert not result['top']['ok'] and not result['dji']['ok']
    assert 'repos' in result['top']['reason']


def test_completed_route_runs_comparison_even_in_demo_and_then_pauses(tmp_path,monkeypatch):
    from tests.robot_control.test_auto import controller,piece
    world=[piece(1,(.1,-.1))];cell,runner,state=controller(tmp_path,monkeypatch,world)
    calls=[]
    cell.delivery_comparison=lambda target,case:calls.append((target.shape,case))
    state.request_demo(0)
    cell.turn()
    assert calls==[('hexagon','case_1_1')]
    assert cell.delivered==1 and not state.wants_to_run()


def test_dji_calibration_recovers_height_and_piece_plane():
    layout={0:(0.,0.,0.),1:(.52,0.,0.),2:(0.,-.36,0.),3:(.52,-.36,0.)}
    original=Camera(700.,-.08,np.array([2.85,.1,.15]),np.array([-.2,.1,.9]),608,1080)
    observed={k:original.project(v) for k,v in marker_corners_world(layout).items()}
    fitted,error=fit_dji_camera(observed,layout,(608,1080),float(original.centre[2]))
    assert error<.1
    points=np.array([[.46,-.15,.0134],[.51,-.1,.0134]])
    recovered=fitted.backproject_to_plane(original.project(points),z=.0134)
    assert np.max(np.linalg.norm(recovered-points,axis=1))<.001


def test_original_transport_size_is_checked_before_crop(tmp_path,monkeypatch):
    import robot_control.auto.camera_comparison as module
    monkeypatch.setattr(module,'capture_dji',lambda folder:[np.zeros((20,30,3),np.uint8)])
    with pytest.raises(module.camera_pose.MeasureRefused,match='résolution'):
        module.measure_dji('circle',tmp_path,{'transport_size':[1920,1088]})


def test_cli_forwards_comparison_without_executing_robot(monkeypatch):
    import torch
    from robot_control.modes.auto_mode import run_auto_real
    from robot_control.target import live_scene
    monkeypatch.setattr(torch.cuda,'is_available',lambda:True)
    monkeypatch.setattr(live_scene,'load_empty_cells',lambda:dict.fromkeys(['dessus','pc','paysage'],'image'))
    calls=[]
    result=run_auto_real('COM7','test',{'dessus':0,'pc':1,'paysage':2},None,
        'test-model',8765,True,False,False,None,compare_dji='test-config.json',
        call=lambda argv:(calls.append(argv) or 0))
    assert result==0
    assert calls[0][calls[0].index('--compare-dji')+1]=='test-config.json'


def test_comparison_waits_for_next_control_tick_then_one_second_of_rest(tmp_path):
    now=[0.];calls=[]
    def wait(seconds):now[0]+=seconds
    def rest():return now[0]>=.1
    def measure(shape,folder):
        calls.append(now[0]);return {'ok':True,'pose':[20,30,0]}
    comparison=Comparison(tmp_path,measure,measure,rest=rest,wait=wait)
    result=comparison.run('circle','case_1_1')
    assert result['top']['ok'] and result['dji']['ok']
    assert len(calls)==2 and min(calls)>=1.1


def test_missing_rest_is_not_a_camera_failure(tmp_path):
    calls=[]
    comparison=Comparison(tmp_path,lambda *a:calls.append('top'),lambda *a:calls.append('dji'),
                          rest=lambda:False,wait=lambda seconds:None)
    result=comparison.run('circle','case_1_1')
    assert not calls and result['attempted'] is False
    assert comparison.summary()['camera_attempts']==0
    assert comparison.summary()['not_acquired']==1


def test_position_comparison_survives_missing_top_angle():
    from robot_control.auto.camera_comparison import compare_positions
    a={'ok':False,'position_ok':True,'position_mm':[20.1,30.2]}
    b={'ok':True,'pose':[23,34,10],'position_ok':True,'position_mm':[23.1,34.2]}
    assert compare_positions(a,b)['distance_mm']==5
    assert compare_poses(a,b,'triangle') is None


def test_seven_valid_centres_are_reported_when_main_apex_is_unknown(monkeypatch):
    from robot_control.auto import camera_comparison as module
    from robot_control.link.camera_pose import Detection
    from robot_control.twin.camera import Camera
    image=np.zeros((20,20,3),np.uint8);camera=Camera(20,0,np.zeros(3),np.zeros(3),20,20)
    monkeypatch.setattr(module.camera_pose,'load_origin',lambda:(0.,0.))
    monkeypatch.setattr(module.camera_pose,'camera_from_picture',lambda *args:camera)
    monkeypatch.setattr(module.camera_pose,'detect_pieces',lambda *args:[Detection('triangle',(20.,30.),None)])
    result=module.measure_images('triangle',[image]*7,image,camera,{})
    assert not result['ok'] and result['position_ok']
    assert result['position_mm']==[20.,30.]


def test_occupied_square_does_not_need_four_visible_tape_corners(tmp_path,monkeypatch):
    import cv2
    from robot_control.auto import camera_comparison as module
    from robot_control.auto import dji_fixed_square
    from robot_control.twin.camera import Camera
    image=np.zeros((20,20,3),np.uint8);cv2.imwrite(str(tmp_path/'empty.png'),image)
    camera=Camera(20,0,np.zeros(3),np.zeros(3),20,20)
    config={'folder':str(tmp_path),'transport_size':[20,20],'crop':[0,0,20,20],
            'mode':'fixed_square','camera':camera.to_dict(),'layout':{},'origin_mat_mm':[0,0]}
    monkeypatch.setattr(module,'capture_dji',lambda folder:[image]*7)
    monkeypatch.setattr(module.camera_pose,'load_origin',lambda:(0,0))
    monkeypatch.setattr(dji_fixed_square,'register_fixed_batch',lambda images,config:(images,{'translation_px':[0,0]}))
    def forbidden(*args):raise AssertionError('occupied tape is not a calibration target')
    monkeypatch.setattr(dji_fixed_square,'fixed_batch_camera',forbidden)
    monkeypatch.setattr(module,'measure_images',lambda *args:{'ok':True,'pose':[20,20,0]})
    assert module.measure_dji('circle',tmp_path/'capture',config)['ok']


def test_hybrid_uses_native_position_and_dji_apex_without_averaging():
    from robot_control.auto.camera_comparison import hybrid_proposal
    top={'ok':False,'position_ok':True,'position_mm':[20.2,30.4]}
    dji={'ok':True,'position_ok':True,'position_mm':[21.1,31.2],'pose':[21,31,-89]}
    result=hybrid_proposal(top,dji,'triangle')
    assert result['valid'] and result['position_mm']==[20.2,30.4]
    assert result['pose']==[20,30,-89]
    assert result['position_source']=='dessus' and result['angle_source']=='dji'
    assert result['sent_to_romo'] is False


def test_hybrid_falls_back_to_dji_and_refuses_disagreement():
    from robot_control.auto.camera_comparison import hybrid_proposal
    dji={'ok':True,'position_ok':True,'position_mm':[21,31],'pose':[21,31,20]}
    assert hybrid_proposal({'ok':False},dji,'triangle')['position_source']=='dji'
    bad={'ok':True,'position_ok':True,'position_mm':[10,10],'pose':[10,10,20]}
    assert not hybrid_proposal(bad,dji,'triangle')['valid']
    different_angle={'ok':True,'position_ok':True,'position_mm':[21,31],'pose':[21,31,100]}
    assert not hybrid_proposal(different_angle,dji,'triangle')['valid']


def test_hybrid_never_invents_missing_orientation_or_dji_confirmation():
    from robot_control.auto.camera_comparison import hybrid_proposal
    position={'ok':False,'position_ok':True,'position_mm':[20,30]}
    assert not hybrid_proposal(position,position,'triangle')['valid']
    assert not hybrid_proposal({'ok':True,'pose':[20,30,30]},{'ok':False},'triangle')['valid']


@pytest.mark.parametrize("shape", ["star", "circle"])
def test_native_fallback_when_dji_cannot_recognize_shape(shape):
    from robot_control.auto.camera_comparison import hybrid_proposal
    top={'ok':True,'position_ok':True,'position_mm':[19.2,72.4],'pose':[19,72,4]}
    dji={'ok':False,'reason':'La forme reconnue dans le carré est inconnue, mais Pierre attend étoile (image 1).'}
    result=hybrid_proposal(top,dji,shape)
    assert result['valid'] and result['position_source']=='dessus'
    assert result['pose']==[19,72,0 if shape=='circle' else 4]
    assert result['sent_to_romo'] is False


def test_native_fallback_does_not_hide_dji_registration_failure():
    from robot_control.auto.camera_comparison import hybrid_proposal
    top={'ok':True,'pose':[20,30,30]}
    assert not hybrid_proposal(top,{'ok':False,'reason':'Cadrage DJI déplacé de 12 px'},'triangle')['valid']
