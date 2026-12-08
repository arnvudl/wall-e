"""Saved photo and live overlay for returning the DJI to its calibrated view. Camera only."""
from __future__ import annotations

import hashlib
import json
import unicodedata
from collections import deque
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

from robot_control.vision.camera_alignment import estimate_alignment, overlay, reference_edges


def save_reference(config_file):
    config_file=Path(config_file).resolve()
    config=json.loads(config_file.read_text(encoding='utf-8'))
    source=Path(config['folder'])/'empty.png'
    data=source.read_bytes()
    folder=Path(config['folder'])/'alignment'
    folder.mkdir(parents=True,exist_ok=True)
    target=folder/'reference.png'
    if target.exists() and target.read_bytes()!=data:
        raise ValueError('La référence enregistrée diffère : utiliser une nouvelle préparation, sans écraser celle-ci.')
    if not target.exists():
        target.write_bytes(data)
    metadata=target.with_suffix('.json')
    if not metadata.exists():
        crop=config.get('crop')
        orientation='inconnue' if crop is None else ('portrait' if crop[3]-crop[1]>crop[2]-crop[0] else 'paysage')
        metadata.write_text(json.dumps({
            'saved_at':datetime.now().astimezone().isoformat(timespec='seconds'),
            'reference_source':str(source.resolve()),'config':str(config_file),
            'reference_sha256':hashlib.sha256(data).hexdigest(),
            'height_cm':config.get('height_cm'),'transport_size':config.get('transport_size'),
            'crop':config.get('crop'),'square_mm':config.get('square_mm'),
            'device':'OsmoAction6','orientation':orientation,
            'instructions':'Reprendre le même champ/zoom et mode webcam ; superposer le ruban et le marqueur. '
                           'Le guide ne modifie ni cette référence ni la calibration.'
        },ensure_ascii=False,indent=2),encoding='utf-8')
    return target


def _roi(config,shape):
    height,width=shape[:2]
    points=config.get('square_pixels',[])+config.get('anchor_pixels',[])
    if not points:
        return (0,0,width,height)
    points=np.asarray(points,float)
    low=np.maximum(np.floor(points.min(0)-30),0).astype(int)
    high=np.minimum(np.ceil(points.max(0)+30),[width,height]).astype(int)
    return int(low[0]),int(low[1]),int(high[0]),int(high[1])


def estimate_guide_alignment(reference,current,config):
    if reference.shape!=current.shape:
        return None
    x0,y0,x1,y1=_roi(config,reference.shape)
    # Match the mat, not cables or the floor whose parallax/position can change.
    return estimate_alignment(reference[y0:y1,x0:x1],current[y0:y1,x0:x1])


def guide_ok(alignment,metric_guard):
    return bool(metric_guard and alignment is not None and
                max(abs(alignment.dx),abs(alignment.dy))<=2 and
                abs(alignment.angle)<=.4 and abs(alignment.scale-1)<=.01)


def render_guide(reference,current,config,alignment,metric_guard,reason,mode='contours',require_confirmation=False):
    edges=reference_edges(reference)
    x0,y0,x1,y1=_roi(config,reference.shape)
    mask=np.zeros(edges.shape,np.uint8);mask[y0:y1,x0:x1]=1
    edges*=mask
    view=overlay(current,reference,edges,mode)
    result=np.zeros((view.shape[0]+110,view.shape[1],3),np.uint8)
    result[110:]=view
    green=guide_ok(alignment,metric_guard)
    colour=(80,220,80) if green else (0,180,255)
    status='EN PLACE - repere et guides conformes' if green else 'A AJUSTER - superposer les contours'
    delta='Vue non reconnue : viser le carre et le marqueur.' if alignment is None else (
        f'dx {alignment.dx:+.1f}px  dy {alignment.dy:+.1f}px  '
        f'rotation {alignment.angle:+.2f}deg  echelle {alignment.scale:.3f}')
    keys='Entree : valider | Espace/O : vue | Q : annuler' if require_confirmation else 'Espace : vue | Q : quitter'
    lines=[f'DJI {config.get("height_cm",26):g} cm | {keys}',status,delta,
           'Repere valide.' if metric_guard else reason]
    for i,line in enumerate(lines):
        text=unicodedata.normalize('NFKD',line).encode('ascii','ignore').decode()[:82]
        cv2.putText(result,text,(8,20+25*i),cv2.FONT_HERSHEY_SIMPLEX,.45,colour if i else (230,230,230),1,cv2.LINE_AA)
    return result


def guide_key_action(key,alignment,metric_guard,require_confirmation):
    if key in (ord('q'),ord('Q'),27):return 'quitter'
    if key in (32,ord('o')):return 'affichage'
    if require_confirmation and key in (13,10):
        return 'valider' if guide_ok(alignment,metric_guard) else 'refuser'
    return None


def run_guide(config_file,require_confirmation=False):
    import av
    from robot_control.auto.dji_fixed_square import fixed_batch_camera
    from robot_control.hardware.dji import decoded_frames

    config=json.loads(Path(config_file).read_text(encoding='utf-8'))
    if config.get('mode')!='fixed_square':
        raise ValueError('Le guide DJI attend un profil de carré fixe.')
    reference=cv2.imread(str(save_reference(config_file)))
    x0,y0,x1,y1=config['crop']
    window='DJI - retrouver la position de reference'
    cv2.namedWindow(window,cv2.WINDOW_NORMAL)
    scale=min(1100/reference.shape[1],950/(reference.shape[0]+110),1.0)
    cv2.resizeWindow(window,round(reference.shape[1]*scale),round((reference.shape[0]+110)*scale))
    frames=deque(maxlen=7)
    modes=['contours','melange','direct'];mode=0
    alignment=None;valid=False;reason='Attente de sept images fraiches.'
    confirmed=False
    def on_invalid(count):
        nonlocal alignment,valid,reason
        frames.clear()
        alignment=None;valid=False
        reason='Paquet video ignore : attente de sept nouvelles images valides.'
        if count==1:
            print('DJI : paquet video illisible ignore ; attente de nouvelles images valides avant validation.')
    print('CONTROLE DJI 4/4 : aucun moteur ni TCP.' if require_confirmation else
          'GUIDE DJI SEUL : aucun moteur ni TCP. Fermer ce guide avant de lancer la cellule.')
    print('Conserver le cadrage du profil et le meme champ/zoom. Espace/O : contours/melange/direct ; Q : quitter.')
    if require_confirmation:
        print('4e camera : DJI de mesure. Carre vide, bras au repos. Entree valide uniquement si le repere et les guides sont conformes. Q annule le demarrage.')
    print('La reference et la calibration restent inchangees.')
    try:
        with av.open('video=OsmoAction6',format='dshow',options={'video_size':'1920x1080','framerate':'30'}) as capture:
            for number,frame in enumerate(decoded_frames(capture,on_invalid=on_invalid)):
                raw=frame.to_ndarray(format='bgr24')
                if [raw.shape[1],raw.shape[0]]!=config['transport_size']:
                    raise ValueError('Résolution DJI différente de la référence enregistrée.')
                current=raw[y0:y1,x0:x1]
                frames.append(current)
                if number%10==0:
                    alignment=estimate_guide_alignment(reference,current,config)
                    valid=False
                    if len(frames)==7:
                        try:
                            fixed_batch_camera(list(frames),config)
                            valid=True;reason='Repère conforme.'
                        except Exception as error:
                            reason=str(error)
                cv2.imshow(window,render_guide(reference,current,config,alignment,valid,reason,modes[mode],require_confirmation))
                key=cv2.waitKey(1)&0xff
                if require_confirmation and key in (13,10):
                    alignment=estimate_guide_alignment(reference,current,config)
                    valid=False
                    if len(frames)==7:
                        try:
                            fixed_batch_camera(list(frames),config)
                            valid=True
                        except Exception as error:
                            reason=str(error)
                action=guide_key_action(key,alignment,valid,require_confirmation)
                if action=='valider':
                    confirmed=True
                    break
                if action=='refuser':
                    print('DJI non validee : attendre les images puis corriger le cadrage ; le repere et les guides doivent etre conformes.')
                if action=='quitter' or cv2.getWindowProperty(window,cv2.WND_PROP_VISIBLE)<1:
                    break
                if action=='affichage':
                    mode=(mode+1)%len(modes)
    finally:
        try:
            cv2.destroyWindow(window)
        except cv2.error:
            pass
    return 0 if not require_confirmation or confirmed else 1
