"""DJI repositioning uses the calibrated photo, tight guides and no robot calls."""
import json
from pathlib import Path
import cv2
import numpy as np
import pytest
from robot_control.auto.dji_alignment import save_reference, estimate_guide_alignment, guide_ok, render_guide
from robot_control.vision.camera_alignment import Alignment


def test_reference_is_saved_without_changing_original_or_calibration(tmp_path):
    image=np.full((80,100,3),120,np.uint8)
    cv2.imwrite(str(tmp_path/'empty.png'),image)
    config={'folder':str(tmp_path),'height_cm':26,'crop':[0,0,100,80],'transport_size':[100,80]}
    profile=tmp_path/'config.json';profile.write_text(json.dumps(config))
    before=profile.read_bytes();original=(tmp_path/'empty.png').read_bytes()
    saved=save_reference(profile)
    assert saved.read_bytes()==original and profile.read_bytes()==before
    metadata=json.loads(saved.with_suffix('.json').read_text(encoding='utf-8'))
    assert metadata['height_cm']==26 and metadata['reference_source'].endswith('empty.png')
    assert save_reference(profile)==saved


def test_saved_reference_is_not_silently_overwritten(tmp_path):
    cv2.imwrite(str(tmp_path/'empty.png'),np.zeros((20,20,3),np.uint8))
    profile=tmp_path/'config.json';profile.write_text(json.dumps({'folder':str(tmp_path)}))
    save_reference(profile)
    cv2.imwrite(str(tmp_path/'empty.png'),np.full((20,20,3),255,np.uint8))
    with pytest.raises(ValueError,match='référence'):save_reference(profile)


def test_alignment_guides_recover_real_camera_reference_shift():
    image=cv2.imread(str(Path('calibration/cameras/dessus.jpg')))
    matrix=np.float32([[1,0,6],[0,1,-4]])
    current=cv2.warpAffine(image,matrix,(image.shape[1],image.shape[0]),borderMode=cv2.BORDER_REFLECT)
    config={'square_pixels':[[100,50],[550,50],[550,300],[100,300]],
            'anchor_pixels':[[50,270],[100,270],[100,330],[50,330]]}
    alignment=estimate_guide_alignment(image,current,config)
    assert alignment is not None
    assert alignment.dx==pytest.approx(6,abs=.6)
    assert alignment.dy==pytest.approx(-4,abs=.6)


def test_guide_green_requires_tight_alignment_and_metric_guard():
    good=Alignment(1,1,.1,1.,200,250)
    assert guide_ok(good,True)
    assert not guide_ok(good,False)
    assert not guide_ok(Alignment(12,0,0,1,200,250),True)
    assert not guide_ok(None,True)


def test_overlay_contains_guides_without_mutating_current_image():
    image=np.zeros((200,240,3),np.uint8)
    cv2.rectangle(image,(30,30),(180,150),(255,255,255),4)
    before=image.copy()
    result=render_guide(image,image,{},None,False,'en attente','contours')
    assert result.shape[1]==240 and result.shape[0]>200
    assert np.array_equal(image,before)
    assert np.any(np.all(result==[255,0,255],axis=2))
