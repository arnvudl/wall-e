"""Production selection uses fresh independent batches and the existing Romo checks."""
from types import SimpleNamespace

import pytest

from robot_control.link.dual_camera import CombinedMeasure
from robot_control.link.service import RomoLink


def build(tmp_path, top, dji, rest=lambda:True):
    return CombinedMeasure(tmp_path,top,dji,rest,lambda line:None)


def test_dji_can_measure_even_if_top_acquisition_fails(tmp_path):
    def top(*args): raise ValueError('dessus sans image')
    measure=build(tmp_path,top,lambda *a:{'ok':True,'pose':[20,30,40]})
    assert measure.fresh('TRIANGLE',10)==(20,30,40)


def test_complete_native_fallback_and_two_fresh_batches(tmp_path):
    afters=[]
    def top(shape,folder,after):
        afters.append(after)
        return {'ok':True,'pose':[20,30,40]}
    measure=build(tmp_path,top,lambda *a:{'ok':False,'reason':'La forme reconnue dans le carré est inconnue'})
    assert measure.fresh('TRIANGLE',10)==(20,30,40)
    assert measure.fresh('TRIANGLE',20)==(20,30,40)
    assert afters==[10,20]
    assert len(list(tmp_path.glob('*/measurement.json')))==2


@pytest.mark.parametrize('dji',[
    {'ok':False,'reason':'DJI sans réponse après 15 s'},
    {'ok':True,'pose':[80,80,40]},
    {'ok':False,'position_ok':True,'position_mm':[20,30]},
])
def test_unavailable_disagreeing_or_unreadable_angle_is_not_sent(tmp_path,dji):
    top={'ok':False,'position_ok':True,'position_mm':[20,30]}
    measure=build(tmp_path,lambda *a:top,lambda *a:dji)
    with pytest.raises(ValueError):measure.fresh('TRIANGLE',10)


def test_rest_is_required_before_and_after_acquisition(tmp_path):
    def forbidden(*args):raise AssertionError('no camera while moving')
    with pytest.raises(ValueError):build(tmp_path,forbidden,forbidden,lambda:False).fresh('TRIANGLE',1)
    states=iter([True,False])
    measure=build(tmp_path,lambda *a:{'ok':True,'pose':[20,30,0]},
                  lambda *a:{'ok':True,'pose':[20,30,0]},lambda:next(states))
    with pytest.raises(ValueError):measure.fresh('TRIANGLE',1)


def test_link_uses_fresh_provider_instead_of_waiting_for_top_first(tmp_path):
    calls=[]
    class Measure:
        def fresh(self,shape,after):calls.append((shape,after));return (20,30,40)
        def __call__(self,*args):raise AssertionError('legacy acquisition must not run')
    link=RomoLink(SimpleNamespace(),Measure(),lambda:None,config_file=tmp_path/'link.json')
    assert link._measured('TRIANGLE',7)==(20,30,40)
    assert calls==[('TRIANGLE',7)]


def test_link_confirms_with_a_second_combined_batch_before_queueing_pose(tmp_path):
    from robot_control.link.protocol import Phase, State
    calls=[]
    def top(shape,folder,after):
        calls.append(after)
        return {'ok':False,'position_ok':True,'position_mm':[20,30]}
    measure=build(tmp_path,top,lambda *a:{'ok':True,'pose':[20,30,40]})
    bridge=SimpleNamespace(frame_count=10,arm_at_rest=True)
    link=RomoLink(bridge,measure,lambda:None,config_file=tmp_path/'link.json')
    link.on=link.connected=True
    link.state=State(Phase.DEPOSE,'TRIANGLE')
    link.connection_id='test'
    sent=[]
    link._send=lambda line,phase:(sent.append(line) is None,'')
    assert link.measure_offer()==(True,'')
    assert sent==[]
    bridge.frame_count=20
    assert link.confirm_offer()==(True,'')
    assert calls==[10,20] and sent==['posee 24 33 -50']  # measured (20,30,40) in Pierre's zero (ADR-005)


def test_missing_profile_keeps_explicit_native_mode_and_bad_enabled_profile_refuses(tmp_path,monkeypatch):
    import json
    from robot_control.link import dual_camera
    sentinel=object()
    monkeypatch.setattr(dual_camera,'camera_measure',lambda **kwargs:sentinel)
    logs=[]
    file=tmp_path/'dji.json'
    assert dual_camera.production_camera_measure(None,logs.append,file) is sentinel
    assert 'Logitech seule' in logs[-1]
    file.write_text(json.dumps({'enabled':True,'profile':str(tmp_path/'absent.json')}),encoding='utf-8')
    with pytest.raises(OSError):dual_camera.production_camera_measure(None,logs.append,file)

def native(tmp_path,top,dji,lines=None):
    return CombinedMeasure(tmp_path,top,dji,lambda:True,(lines if lines is not None else []).append,prefer_native=True)


def test_position_logitech_refined_by_the_dji_and_angle_from_the_dji(tmp_path):
    measure=native(tmp_path,lambda *a:{'ok':True,'pose':[20,30,40]},lambda *a:{'ok':True,'pose':[22,31,-107]})
    assert measure.fresh('TRIANGLE',1)==(22,31,-107)
    assert measure.automatic_single_batch


def test_a_dji_far_from_the_logitech_keeps_the_logitech_position_but_its_angle(tmp_path):
    lines=[]
    measure=native(tmp_path,lambda *a:{'ok':True,'pose':[20,30,40]},lambda *a:{'ok':True,'pose':[40,30,-107]},lines)
    assert measure.fresh('TRIANGLE',1)==(20,30,-107)
    assert any('DJI écartée' in line for line in lines)


@pytest.mark.parametrize('top,dji,expected',[
    ({'ok':False,'reason':'rien'},{'ok':True,'pose':[50,50,33]},(50,50,33)),            # DJI alone
    ({'ok':True,'pose':[20,30,40]},{'ok':False,'reason':'DJI sans réponse'},(20,30,40)),  # Logitech alone
    ({'ok':False,'position_ok':True,'position_mm':[20.4,30.4]},{'ok':True,'pose':[21,30,12]},(21,30,12)),
])
def test_one_camera_is_enough(tmp_path,top,dji,expected):
    assert native(tmp_path,lambda *a:top,lambda *a:dji).fresh('ETOILE',1)==expected


def test_circle_is_sent_at_zero(tmp_path):
    assert native(tmp_path,lambda *a:{'ok':True,'pose':[50,50,0]},lambda *a:{'ok':True,'pose':[50,50,33]}).fresh('ROND',1)==(50,50,0)


def test_no_pose_retries_with_new_pictures_before_giving_up(tmp_path):
    answers=iter([{'ok':False,'reason':'pas de pièce'},{'ok':False,'reason':'pas de pièce'},{'ok':True,'pose':[20,30,40]}])
    lines=[]
    measure=native(tmp_path,lambda *a:next(answers),lambda *a:{'ok':False,'reason':'DJI absente'},lines)
    assert measure.fresh('TRIANGLE',1)==(20,30,40)
    assert sum('essai' in line and 'nouvelles images' in line for line in lines)==2
    calls=[]
    measure=native(tmp_path,lambda *a:calls.append(1) or {'ok':False,'reason':'rien'},lambda *a:{'ok':False,'reason':'rien'})
    with pytest.raises(ValueError):measure.fresh('TRIANGLE',1)
    assert len(calls)==3                     # then the automatic mode measures again 2 s later, without abandoning


def test_both_cameras_are_read_at_the_same_time(tmp_path):
    import time as clock
    def slow(*a):
        clock.sleep(0.3)
        return {'ok':True,'pose':[20,30,40]}
    start=clock.perf_counter()
    native(tmp_path,slow,slow).fresh('TRIANGLE',1)
    assert clock.perf_counter()-start<0.55

@pytest.mark.parametrize('change', ['none','stale','moving','demand'])
def test_automatic_stable_batch_is_sent_once_without_a_second_acquisition(tmp_path, change):
    import threading
    from robot_control.link.protocol import Phase, State
    calls=[]
    measure=CombinedMeasure(tmp_path,lambda *a:{'ok':False,'reason':'Logitech non sollicitée'},
                            lambda *a:(calls.append(1) or {'ok':True,'pose':[18,10,39]}),lambda:True,lambda line:None,
                            prefer_native=True)
    bridge=SimpleNamespace(frame_count=10,arm_at_rest=True,motion_locked=threading.Event())
    bridge.motion_locked.set()
    link=RomoLink(bridge,measure,lambda:None,config_file=tmp_path/'link.json')
    link.on=link.connected=True
    link.state=State(Phase.DEPOSE,'HEXAGONE');link.connection_id='test';link.automation=object()
    sent=[];link._send=lambda line,phase:(sent.append(line) is None,'')
    assert link.measure_offer()==(True,'')
    if change=='stale':link.clock=lambda:link.offer.taken_at+2
    if change=='moving':bridge.arm_at_rest=False
    if change=='demand':link.demand+=1
    assert link.confirm_offer()[0] is (change=='none')
    assert calls==[1] and sent==(['posee 18 10 39'] if change=='none' else [])
    assert not link.confirm_offer()[0]
