"""The camera-only diagnostic must persist refusals without robot/network access."""
import json
import subprocess

import pytest

from scripts import dji_compare
from robot_control.auto import camera_comparison


def test_static_measure_reports_profile_and_measured_pose(tmp_path, monkeypatch):
    profile=tmp_path/'config.json'
    profile.write_text(json.dumps({'height_cm':26,'mode':'fixed_square',
        'transport_size':[1920,1088],'crop':[656,0,1264,1080]}),encoding='utf-8')
    monkeypatch.setattr(camera_comparison,'measure_dji',lambda *args:{'ok':True,'pose':[63,83,161]})
    result=dji_compare.static_measure(profile,'triangle',tmp_path/'output')
    assert result['measurement']['pose']==[63,83,161]
    assert result['expected_transport_size']==[1920,1088] and result['active_size']==[608,1080]
    assert result['sent_to_romo'] is False and result['frame_id']=='romo_red_dot'
    assert json.loads((tmp_path/'output'/'measurement.json').read_text(encoding='utf-8'))==result


def test_static_measure_persists_driver_timeout_as_refusal(tmp_path, monkeypatch):
    profile=tmp_path/'config.json'
    profile.write_text(json.dumps({'height_cm':26,'mode':'fixed_square',
        'transport_size':[1920,1088],'crop':[656,0,1264,1080]}),encoding='utf-8')
    def failed(*args): raise TimeoutError('DJI sans réponse')
    monkeypatch.setattr(camera_comparison,'measure_dji',failed)
    result=dji_compare.static_measure(profile,'triangle',tmp_path/'output')
    assert result['measurement']=={'ok':False,'reason':'DJI sans réponse'}
    assert result['sent_to_romo'] is False


def test_unresponsive_dji_has_explicit_timeout_reason(tmp_path, monkeypatch):
    def blocked(*args, **kwargs): raise subprocess.TimeoutExpired('capture',15)
    monkeypatch.setattr(camera_comparison.subprocess,'run',blocked)
    with pytest.raises(RuntimeError,match='15 s'):
        camera_comparison.capture_dji(tmp_path)
