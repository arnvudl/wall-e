"""Fixed DJI experimental frame: square geometry plus the one visible marker."""
import cv2
import numpy as np
import pytest
from robot_control.auto.dji_fixed_square import fit_fixed_square, find_square, fixed_batch_camera
from robot_control.link.camera_pose import MeasureRefused
from robot_control.twin.camera import Camera
from robot_control.twin.calibration import marker_corners_world


def geometry():
    layout={1:(.527,0.,np.pi)}
    square=np.array([[.4388,-.1728,0],[.5388,-.1728,0],[.5388,-.0728,0],[.4388,-.0728,0]])
    r=np.array([2.9,.05,.1]);rotation=cv2.Rodrigues(r)[0]
    camera=Camera(450.,.03,r,-rotation@np.array([.49,-.13,.26]),608,1080)
    observed={1:camera.project(marker_corners_world(layout)[1])}
    return camera,layout,square,observed


def test_fixed_square_fit_corrects_piece_height_with_one_marker():
    original,layout,square,observed=geometry()
    model,error=fit_fixed_square(observed,layout,square,original.project(square),(608,1080),.26)
    assert error<.1 and abs(model.centre[2]-.26)<.001
    points=np.array([[.46,-.15,.0134],[.51,-.1,.0134]])
    assert np.max(np.linalg.norm(model.backproject_to_plane(original.project(points),.0134)-points,axis=1))<.001


def test_square_hole_is_found_and_ordered_without_using_piece_colour():
    points=np.array([[80,70],[310,80],[295,300],[60,280]],np.float32)
    image=np.full((380,400,3),(50,100,50),np.uint8)
    cv2.polylines(image,[points.astype(np.int32)],True,(250,250,250),16)
    corners=find_square(image,points)
    assert np.max(np.linalg.norm(corners-points,axis=1))<14


def test_fixed_camera_refuses_anchor_motion_or_loss(monkeypatch):
    original,layout,square,observed=geometry()
    config={'camera':original.to_dict(),'anchor_id':1,'anchor_pixels':observed[1].tolist(),
            'square_pixels':original.project(square).tolist()}
    monkeypatch.setattr('robot_control.auto.dji_fixed_square.detect_markers',lambda image:observed)
    monkeypatch.setattr('robot_control.auto.dji_fixed_square.find_square',lambda image,expected:np.asarray(expected))
    assert fixed_batch_camera([np.zeros((1080,608,3),np.uint8)]*7,config).f==original.f
    monkeypatch.setattr('robot_control.auto.dji_fixed_square.detect_markers',lambda image:{1:observed[1]+10})
    with pytest.raises(MeasureRefused,match='déplacé'):fixed_batch_camera([np.zeros((1080,608,3),np.uint8)]*7,config)
    monkeypatch.setattr('robot_control.auto.dji_fixed_square.detect_markers',lambda image:{})
    with pytest.raises(MeasureRefused,match='repère'):fixed_batch_camera([np.zeros((1080,608,3),np.uint8)]*7,config)


def test_fixed_square_shift_is_not_silently_recalibrated(monkeypatch):
    original,layout,square,observed=geometry()
    config={'camera':original.to_dict(),'anchor_id':1,'anchor_pixels':observed[1].tolist(),
            'square_pixels':original.project(square).tolist()}
    monkeypatch.setattr('robot_control.auto.dji_fixed_square.detect_markers',lambda image:observed)
    monkeypatch.setattr('robot_control.auto.dji_fixed_square.find_square',lambda image,expected:np.asarray(expected)+6)
    with pytest.raises(MeasureRefused,match='déplacé'):
        fixed_batch_camera([np.zeros((1080,608,3),np.uint8)]*7,config)


def test_isolated_tape_corner_pixel_noise_does_not_invalidate_fixed_anchor(monkeypatch):
    original,layout,square,observed=geometry()
    expected=original.project(square)
    config={'camera':original.to_dict(),'anchor_id':1,'anchor_pixels':observed[1].tolist(),'square_pixels':expected.tolist()}
    corners=expected.copy();corners[0,0]+=4.5
    monkeypatch.setattr('robot_control.auto.dji_fixed_square.detect_markers',lambda image:observed)
    monkeypatch.setattr('robot_control.auto.dji_fixed_square.find_square',lambda image,p:corners)
    assert fixed_batch_camera([np.zeros((1080,608,3),np.uint8)]*7,config).f==original.f


def test_marker_uses_robust_motion_not_the_single_worst_corner(monkeypatch):
    original,layout,square,observed=geometry()
    expected=original.project(square)
    config={'camera':original.to_dict(),'anchor_id':1,'anchor_pixels':observed[1].tolist(),'square_pixels':expected.tolist()}
    jitter=observed[1]+np.array([[.08,3.04],[.03,2.75],[-.13,2.1],[-.05,2.38]])
    monkeypatch.setattr('robot_control.auto.dji_fixed_square.detect_markers',lambda image:{1:jitter})
    monkeypatch.setattr('robot_control.auto.dji_fixed_square.find_square',lambda image,p:np.asarray(p))
    assert fixed_batch_camera([np.zeros((1080,608,3),np.uint8)]*7,config).f==original.f


def test_coherent_marker_shift_still_refuses_measurement(monkeypatch):
    original,layout,square,observed=geometry()
    config={'camera':original.to_dict(),'anchor_id':1,'anchor_pixels':observed[1].tolist(),'square_pixels':original.project(square).tolist()}
    monkeypatch.setattr('robot_control.auto.dji_fixed_square.detect_markers',lambda image:{1:observed[1]+[0.,3.5]})
    with pytest.raises(MeasureRefused,match='déplacé'):
        fixed_batch_camera([np.zeros((1080,608,3),np.uint8)]*7,config)


def test_fixed_batch_uses_all_frames_for_tape_reflection_noise(monkeypatch):
    from robot_control.auto.dji_fixed_square import fixed_batch_camera
    original,layout,square,observed=geometry();expected=original.project(square)
    config={'camera':original.to_dict(),'anchor_id':1,'anchor_pixels':observed[1].tolist(),'square_pixels':expected.tolist()}
    corners=iter([expected,expected,expected+6,expected,expected,expected+6,expected])
    monkeypatch.setattr('robot_control.auto.dji_fixed_square.detect_markers',lambda image:observed)
    monkeypatch.setattr('robot_control.auto.dji_fixed_square.find_square',lambda image,p:next(corners))
    assert fixed_batch_camera([np.zeros((1080,608,3),np.uint8)]*7,config).f==original.f


def test_fixed_batch_refuses_coherent_tape_motion(monkeypatch):
    from robot_control.auto.dji_fixed_square import fixed_batch_camera
    original,layout,square,observed=geometry();expected=original.project(square)
    config={'camera':original.to_dict(),'anchor_id':1,'anchor_pixels':observed[1].tolist(),'square_pixels':expected.tolist()}
    monkeypatch.setattr('robot_control.auto.dji_fixed_square.detect_markers',lambda image:observed)
    monkeypatch.setattr('robot_control.auto.dji_fixed_square.find_square',lambda image,p:expected+6)
    with pytest.raises(MeasureRefused,match='déplacé'):
        fixed_batch_camera([np.zeros((1080,608,3),np.uint8)]*7,config)


def test_small_measured_translation_is_registered_without_changing_calibration(monkeypatch):
    from robot_control.auto.dji_fixed_square import register_fixed_batch
    original,layout,square,observed=geometry();config={'camera':original.to_dict(),'anchor_id':1,'anchor_pixels':observed[1].tolist()}
    image=np.zeros((1080,608,3),np.uint8);image[102,103]=255
    monkeypatch.setattr('robot_control.auto.dji_fixed_square.detect_markers',lambda im:{1:observed[1]+[3.,2.]})
    aligned,info=register_fixed_batch([image]*7,config)
    assert np.min(aligned[0][100,100])>240 and np.min(image[102,103])==255
    assert info['translation_px']==pytest.approx([3.,2.])
    assert config['anchor_pixels']==observed[1].tolist()


def test_registration_refuses_a_large_camera_move(monkeypatch):
    from robot_control.auto.dji_fixed_square import register_fixed_batch
    original,layout,square,observed=geometry();config={'camera':original.to_dict(),'anchor_id':1,'anchor_pixels':observed[1].tolist()}
    monkeypatch.setattr('robot_control.auto.dji_fixed_square.detect_markers',lambda im:{1:observed[1]+[8.,0.]})
    with pytest.raises(MeasureRefused,match='translation'):
        register_fixed_batch([np.zeros((1080,608,3),np.uint8)]*7,config)


def test_registration_refuses_motion_during_the_batch(monkeypatch):
    from robot_control.auto.dji_fixed_square import register_fixed_batch
    original,layout,square,observed=geometry();config={'camera':original.to_dict(),'anchor_id':1,'anchor_pixels':observed[1].tolist()}
    found=iter([{1:observed[1]+[shift,0.]} for shift in [0,0,3,3,3,3,3]])
    monkeypatch.setattr('robot_control.auto.dji_fixed_square.detect_markers',lambda im:next(found))
    with pytest.raises(MeasureRefused,match='pendant'):
        register_fixed_batch([np.zeros((1080,608,3),np.uint8)]*7,config)
def test_profile_can_tolerate_few_pixel_jitter_without_changing_calibration(monkeypatch):
    from robot_control.auto.dji_fixed_square import register_fixed_batch
    original,layout,square,observed=geometry()
    config={'camera':original.to_dict(),'anchor_id':1,'anchor_pixels':observed[1].tolist(),
            'registration_limits_px':{'translation':12,'deformation':2.5,'variation':1.5}}
    marker=observed[1]+[8.,0.];marker[0]+=[0.,2.]
    monkeypatch.setattr('robot_control.auto.dji_fixed_square.detect_markers',lambda im:{1:marker})
    _,info=register_fixed_batch([np.zeros((1080,608,3),np.uint8)]*7,config)
    assert info['translation_px']==pytest.approx([8,0])
    assert info['limits_px']==config['registration_limits_px']
    assert config['anchor_pixels']==observed[1].tolist()


def test_looser_profile_still_refuses_a_large_camera_move(monkeypatch):
    from robot_control.auto.dji_fixed_square import register_fixed_batch
    original,layout,square,observed=geometry()
    config={'camera':original.to_dict(),'anchor_id':1,'anchor_pixels':observed[1].tolist(),
            'registration_limits_px':{'translation':12,'deformation':2.5,'variation':1.5}}
    monkeypatch.setattr('robot_control.auto.dji_fixed_square.detect_markers',lambda im:{1:observed[1]+[34.,0.]})
    with pytest.raises(MeasureRefused,match='maximum 12'):
        register_fixed_batch([np.zeros((1080,608,3),np.uint8)]*7,config)


@pytest.mark.parametrize('key,value',[('translation',21),('deformation',4.1),('variation',3.1),
                                      ('translation',0),('translation',float('nan')),('translation',True)])
def test_registration_limits_remain_finite_positive_and_bounded(key,value):
    from robot_control.auto.dji_fixed_square import register_fixed_batch
    original,layout,square,observed=geometry()
    config={'camera':original.to_dict(),'anchor_id':1,'anchor_pixels':observed[1].tolist(),
            'registration_limits_px':{key:value}}
    with pytest.raises(MeasureRefused,match='Marge'):
        register_fixed_batch([np.zeros((1080,608,3),np.uint8)]*7,config)
