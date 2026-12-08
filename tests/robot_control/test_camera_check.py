from robot_control.modes.camera_check import align_key_action, align_summary


def test_keys_of_the_view_by_view_alignment():
    assert align_key_action(13) == "valider"  # Enter
    assert align_key_action(10) == "valider"
    assert align_key_action(ord("n")) == "passer"
    assert align_key_action(ord("o")) == "affichage"
    assert align_key_action(ord("q")) == "quitter"
    assert align_key_action(27) == "quitter"  # Esc
    assert align_key_action(255) is None  # no key pressed


def test_summary_lists_every_view_and_what_happened():
    text = align_summary(
        ["globale", "gauche", "droite"],
        {"globale": ("validée", "proche"), "gauche": ("passée", "pas d'image")},
    )
    assert "globale : validée (dernier statut : proche)" in text
    assert "gauche : passée (dernier statut : pas d'image)" in text
    assert "droite : pas vue" in text


def test_enabled_dji_requires_explicit_confirmation(tmp_path,monkeypatch):
    import json
    from robot_control.modes import camera_check
    from robot_control.auto import dji_alignment
    settings=tmp_path/'dji.json'
    profile=tmp_path/'profile.json'
    settings.write_text(json.dumps({'enabled':True,'profile':str(profile)}),encoding='utf-8')
    calls=[]
    monkeypatch.setattr(dji_alignment,'run_guide',lambda path,require_confirmation=False:calls.append((path,require_confirmation)) or 0)
    assert camera_check.align_production_dji(settings)==0
    assert calls==[(profile,True)]


def test_dji_cancellation_or_driver_failure_blocks_startup(tmp_path,monkeypatch):
    import json
    from robot_control.modes import camera_check
    from robot_control.auto import dji_alignment
    settings=tmp_path/'dji.json'
    settings.write_text(json.dumps({'enabled':True,'profile':str(tmp_path/'profile.json')}),encoding='utf-8')
    monkeypatch.setattr(dji_alignment,'run_guide',lambda *a,**k:1)
    assert camera_check.align_production_dji(settings)==1
    def failed(*a,**k):raise OSError('camera unavailable')
    monkeypatch.setattr(dji_alignment,'run_guide',failed)
    assert camera_check.align_production_dji(settings)==1


def test_disabled_or_missing_dji_does_not_open_camera(tmp_path,monkeypatch):
    import json
    from robot_control.modes import camera_check
    from robot_control.auto import dji_alignment
    def forbidden(*a,**k):raise AssertionError('no DJI configured')
    monkeypatch.setattr(dji_alignment,'run_guide',forbidden)
    file=tmp_path/'dji.json'
    assert camera_check.align_production_dji(file)==0
    file.write_text(json.dumps({'enabled':False}),encoding='utf-8')
    assert camera_check.align_production_dji(file)==0


def test_all_three_native_views_then_dji_before_success(tmp_path,monkeypatch):
    import numpy as np
    from robot_control.modes import camera_check
    calls=[]
    monkeypatch.setattr(camera_check,'load_references',lambda *a:{name:np.zeros((20,20,3),np.uint8) for name in ['dessus','paysage','pc']})
    monkeypatch.setattr(camera_check,'load_cameras',lambda *a:{'dessus':1,'paysage':0,'pc':3})
    monkeypatch.setattr(camera_check,'_align_one_view',lambda name,*a:(calls.append(name) or 'valider','ok'))
    monkeypatch.setattr(camera_check,'align_production_dji',lambda:calls.append('dji') or 1)
    assert camera_check.run_align(tmp_path/'cams.json',tmp_path)==1
    assert calls==['dessus','paysage','pc','dji']
