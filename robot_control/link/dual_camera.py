"""Fresh dual-camera metrology for the normal Romo service; no motion or TCP here."""
from __future__ import annotations

import hashlib
import json
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2

from robot_control.auto.camera_comparison import SHAPES, hybrid_proposal, measure_dji, measure_images
from robot_control.link.protocol import valid_pose
from robot_control.link.service import PROJECT, camera_measure, fresh_pictures
from robot_control.target.live_scene import load_empty_cells
from robot_control.twin.camera import Camera
from robot_control.twin.store import load_twin_cameras

CONFIG_FILE=PROJECT/'robot_control_data/link/dji.json'


ATTEMPTS=3            # fresh pictures again before giving the hand back (the automatic mode then retries every 2 s)
REFINE_MM=5.0         # the DJI refines the Logitech position only when both agree within this distance


def _xy(result):
    if result.get('position_ok') and result.get('position_mm') is not None:return [float(v) for v in result['position_mm']]
    if result.get('ok') and result.get('pose') is not None:return [float(v) for v in result['pose'][:2]]
    return None


def production_selection(top,dji,shape):
    """Position from the Logitech, refined by the DJI (sharper) when they agree; angle from the DJI, else Logitech."""
    top_xy,dji_xy=_xy(top),_xy(dji)
    if top_xy is not None and dji_xy is not None:
        gap=((top_xy[0]-dji_xy[0])**2+(top_xy[1]-dji_xy[1])**2)**0.5
        if gap<=REFINE_MM:xy,position_source=dji_xy,f'Logitech affinée par la DJI (écart {gap:.1f} mm)'
        else:xy,position_source=top_xy,f'Logitech (DJI écartée : {gap:.1f} mm de désaccord)'
    elif top_xy is not None:xy,position_source=top_xy,'Logitech (DJI sans position)'
    elif dji_xy is not None:xy,position_source=dji_xy,'DJI (Logitech sans position)'
    else:
        return {'valid':False,'reason':'aucune position : '+'; '.join(
            f"{name} : {result.get('reason','sans pièce')}" for name,result in (('Logitech',top),('DJI',dji)))}
    if shape=='circle':angle,angle_source=0,'sans orientation'
    elif dji.get('ok'):angle,angle_source=dji['pose'][2],'DJI'
    elif top.get('ok'):angle,angle_source=top['pose'][2],'Logitech (DJI sans angle)'
    else:return {'valid':False,'reason':'orientation absente sur les deux caméras'}
    pose=[round(xy[0]),round(xy[1]),int(angle)]
    if not valid_pose(tuple(pose)):
        return {'valid':False,'reason':f'pose hors du carré de Romo : {pose}'}
    return {'valid':True,'pose':pose,'position_mm':xy,'position_source':position_source,'angle_source':angle_source}


class CombinedMeasure:
    def __init__(self, folder, top, dji, rest, log, profile_metadata=None, *, prefer_native=False):
        self.folder,self.top,self.dji,self.rest,self.log=Path(folder),top,dji,rest,log
        self.profile_metadata=profile_metadata or {}
        self.prefer_native=prefer_native
        self.automatic_single_batch=prefer_native

    def fresh(self, requested, after):
        """Every call acquires both sources anew, including the confirmation call."""
        if not self.rest():
            raise ValueError('Mesure combinée refusée : bras pas au repos.')
        started=time.perf_counter()
        shape=next(key for key,value in SHAPES.items() if value==requested)
        folder=self.folder/uuid.uuid4().hex
        folder.mkdir(parents=True)
        def guarded(callback,*args):
            start=time.perf_counter()
            try:result=callback(*args)
            except Exception as error:result={'ok':False,'reason':str(error)}
            return {**result,'elapsed_s':round(time.perf_counter()-start,3)}
        if self.prefer_native:
            # Both cameras at once (time of the slower one, not the sum). Position: Logitech, refined by the DJI when
            # they agree; angle: DJI, Logitech when the DJI has none. No pose: new pictures, up to ATTEMPTS times.
            for attempt in range(1,ATTEMPTS+1):
                suffix='' if attempt==1 else str(attempt)
                with ThreadPoolExecutor(max_workers=2) as pool:
                    a=pool.submit(guarded,self.top,shape,folder/f'top{suffix}',after)
                    b=pool.submit(guarded,self.dji,shape,folder/f'dji{suffix}')
                    top,dji=a.result(),b.result()
                selection=production_selection(top,dji,shape)
                if selection['valid'] or attempt==ATTEMPTS or not self.rest():
                    break
                self.log(f"Romo mesure essai {attempt}/{ATTEMPTS} sans pose ({selection['reason']}) : nouvelles images.")
            selection['attempts']=attempt
        else:
            with ThreadPoolExecutor(max_workers=2) as pool:
                a=pool.submit(guarded,self.top,shape,folder/'top',after)
                b=pool.submit(guarded,self.dji,shape,folder/'dji')
                top,dji=a.result(),b.result()
            selection=hybrid_proposal(top,dji,shape)
        if not self.rest():
            selection={'valid':False,'reason':'repos du bras perdu pendant la mesure'}
        event={'frame_id':'romo_red_dot','shape':requested,'after_frame':after,
               'top':top,'dji':dji,'selection':selection,'sent_to_romo':False,
               'profile':self.profile_metadata,'elapsed_s':round(time.perf_counter()-started,3)}
        (folder/'measurement.json').write_text(json.dumps(event,ensure_ascii=False,indent=2),encoding='utf-8')
        self.log(f"Romo durée mesure : {event['elapsed_s']:.2f} s (Logitech {top['elapsed_s']:.2f} s, DJI {dji['elapsed_s']:.2f} s"
                 + (f", {selection['attempts']} essais" if selection.get('attempts',1)>1 else '') + ').')
        for label,result in [('Logitech',top),('DJI',dji)]:
            detail=f"X={result['pose'][0]} Y={result['pose'][1]} mm, angle={result['pose'][2]}°" if result.get('ok') else result.get('reason','mesure incomplète')
            self.log(f'Romo mesure {label} : {detail}')
            reports=result.get('triangle_diagnostics',[])
            if reports:
                report=next((r for r in reports if r.get('overlay')),
                            next((r for r in reports if r['chosen'] is not None),reports[0]))
                scores=' ; '.join(f"S{c['id']}={c['score']:.2f}/100 ({c['angle_deg']:.0f}°)" for c in report['candidates'])
                chosen='aucun' if report['chosen'] is None else f"S{report['chosen']}"
                self.log(f"Triangle {label} image {report['image_index']+1} : {scores} ; retenu={chosen}. Scores géométriques, pas des probabilités. "
                         f"{report['reason']}.")
                overlays=[r['overlay'] for r in reports if r.get('overlay')]
                if overlays:self.log(f'Triangle {label} : photo des pointes : {overlays[0]}')
        if not selection['valid']:
            raise ValueError(f"Mesure combinée refusée : {selection['reason']}")
        pose=tuple(selection['pose'])
        if not valid_pose(pose):
            raise ValueError('Mesure combinée hors du repère Romo.')
        self.log(f'Romo mesure retenue : X={pose[0]} mm, Y={pose[1]} mm, angle={pose[2]}° ; '
                 f"origine=point rouge ; position={selection['position_source']}, angle={selection['angle_source']}. "
                 + ('Lot stable ; contrôle de zone avant envoi.' if self.prefer_native else
                  'Pas encore envoyée : confirmation fraîche et zone requises.'))
        return pose


def production_camera_measure(bridge, log=print, config_file=CONFIG_FILE):
    """A per-PC opt-in profile, shared by so101 auto and the menu; never guess a calibration."""
    config_file=Path(config_file)
    if not config_file.exists():
        log('Romo mesure : Logitech seule (aucun profil DJI de production activé sur ce PC).')
        return camera_measure(log=log)
    settings=json.loads(config_file.read_text(encoding='utf-8'))
    if settings.get('enabled') is not True:
        log('Romo mesure : Logitech seule (DJI désactivée sur ce PC).')
        return camera_measure(log=log)
    profile=Path(settings['profile'])
    if not profile.is_absolute():profile=PROJECT/profile
    raw=profile.read_bytes()
    config=json.loads(raw)
    if config.get('schema')!=1 or config.get('mode')!='fixed_square' or not Path(config['folder'],'empty.png').exists():
        raise ValueError('Profil DJI production invalide : préparer le carré fixe et sa référence vide.')
    Camera.from_dict(config['camera'])
    stored=load_twin_cameras(PROJECT/'calibration/twin/cameras.json')
    def top(shape,folder,after):
        pictures=fresh_pictures(bridge,after)
        empty=load_empty_cells().get('dessus')
        if empty is None:raise ValueError('Photo vide Logitech absente.')
        folder.mkdir(parents=True)
        images=[cv2.cvtColor(p,cv2.COLOR_RGB2BGR) for p in pictures]
        for i,picture in enumerate(images):cv2.imwrite(str(folder/f'{i:02}.png'),picture)
        return measure_images(shape,images,empty,stored.cameras['dessus'],stored.layout,diagnostic_folder=folder)
    metadata={'config':str(profile),'sha256':hashlib.sha256(raw).hexdigest(),
              'height_cm':config['height_cm'],'transport_size':config['transport_size'],'crop':config['crop']}
    log(f"Romo mesure combinée DJI/Logitech activée : {profile} ; hauteur={config['height_cm']} cm ; "
        f"transport attendu={config['transport_size']}, recadrage={config['crop']}. Production : les deux caméras en même temps, position Logitech affinée par la DJI, angle DJI, jusqu'à 3 essais ; un lot de sept images stables en automatique.")
    return CombinedMeasure(PROJECT/'robot_control_data/link/measurements',top,
                           lambda shape,folder:measure_dji(shape,folder,config),
                           lambda:bool(bridge.arm_at_rest),log,metadata,prefer_native=True)
