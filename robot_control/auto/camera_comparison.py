"""Local post-drop camera comparison. No network or robot commands; experimental DJI calibration."""
from __future__ import annotations

import json
import math
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from robot_control.link import camera_pose
from robot_control.twin.camera import Camera
from robot_control.twin.calibration import detect_markers, marker_corners_world, pose_from_markers

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FOLDER = ROOT / 'robot_control_data' / 'dji-comparison'
SHAPES = {'circle': 'ROND', 'triangle': 'TRIANGLE', 'hexagon': 'HEXAGONE', 'star': 'ETOILE'}


def fit_dji_camera(observed, layout, size, height_m):
    """Known mat layout and measured height; fit a provisional pinhole + radial term, not metrological certification."""
    from scipy.optimize import least_squares

    if not math.isfinite(height_m) or not .3 <= height_m <= 3:
        raise ValueError('Hauteur DJI attendue entre 30 et 300 cm.')
    ids = sorted(set(observed) & set(layout))
    if len(ids) < 4:
        raise ValueError('Préparation DJI : les quatre marqueurs du tapis doivent être visibles.')
    world = marker_corners_world(layout)
    points = np.concatenate([world[k] for k in ids])
    pixels = np.concatenate([observed[k] for k in ids])
    edge = np.median([np.linalg.norm(observed[k][0]-observed[k][1]) for k in ids])
    f0 = float(edge * height_m / .048)
    start = pose_from_markers({k:observed[k] for k in ids}, layout, f0, size)

    def camera(p):
        return Camera(float(p[0]), float(p[1]), p[2:5], p[5:8], *size)

    def residual(p):
        model = camera(p)
        return np.r_[(model.project(points)-pixels).ravel(), (model.centre[2]-height_m)*500]

    fitted = least_squares(residual, np.r_[f0, 0., start.rvec, start.tvec],
                           bounds=(np.r_[50., -.8, np.full(6, -np.inf)],
                                   np.r_[10000., .8, np.full(6, np.inf)]), x_scale='jac')
    model = camera(fitted.x)
    error = float(np.sqrt(np.mean(np.sum((model.project(points)-pixels)**2, axis=1))))
    if not fitted.success or not np.isfinite(error) or error > 2 or abs(model.centre[2]-height_m) > .02:
        raise ValueError(f'Calibration DJI inexploitable : écart marqueurs {error:.2f} px.')
    return model, error


def capture_worker(folder):
    """Compatibility entry point; production starts the minimal hardware module directly."""
    from robot_control.hardware.dji import capture_worker as read
    return read(folder)


def capture_dji(folder):
    try:
        subprocess.run([sys.executable, '-m', 'robot_control.hardware.dji', 'capture', str(folder)],
                       cwd=ROOT, check=True, timeout=15, capture_output=True)
    except subprocess.TimeoutExpired as error:
        raise RuntimeError('DJI sans réponse après 15 s : vérifier USB, mode webcam et autres aperçus caméra. Aucun envoi à Pierre.') from error
    except subprocess.CalledProcessError as error:
        raise RuntimeError('Capture DJI impossible : vérifier USB, mode webcam OsmoAction6 et fermer les autres aperçus. Aucun envoi à Pierre.') from error
    images = [cv2.imread(str(p)) for p in sorted(Path(folder).glob('[0-9][0-9].png'))]
    if len(images) != camera_pose.PICTURES or any(i is None for i in images):
        raise ValueError('La DJI ne fournit pas sept images lisibles.')
    return images


def active_crop(image):
    """Remove only transport letterboxing. Keep native pixels and save the exact crop in the experiment config."""
    nonblack = image.max(axis=2) > 15
    xs = np.flatnonzero(nonblack.mean(axis=0) > .15)
    ys = np.flatnonzero(nonblack.mean(axis=1) > .15)
    if len(xs) < 100 or len(ys) < 100:
        raise ValueError('Image DJI noire ou cadrage illisible.')
    return [int(xs[0]), int(ys[0]), int(xs[-1]+1), int(ys[-1]+1)]


def measure_dji(shape, folder, config):
    images = capture_dji(folder)
    expected = config['transport_size']
    for image in images:
        camera_pose.check_resolution((image.shape[1],image.shape[0]), tuple(expected))
    x0,y0,x1,y1 = config['crop']
    empty = cv2.imread(str(Path(config['folder']) / 'empty.png'))
    if empty is None:
        raise ValueError('Photo vide DJI absente : refaire la préparation dédiée.')
    nominal = Camera.from_dict(config['camera'])
    layout = {int(k):v for k,v in config['layout'].items()}
    camera_for_picture=None
    detector=None
    registration=None
    cropped=[image[y0:y1,x0:x1] for image in images]
    if config.get('mode')=='fixed_square':
        from robot_control.auto.dji_fixed_square import register_fixed_batch
        from robot_control.auto.dji_measure import detect_dji_pieces
        if not np.allclose(config['origin_mat_mm'],camera_pose.load_origin(),atol=.01,rtol=0):
            raise ValueError('Origine Romo modifiée depuis la préparation DJI fixe.')
        cropped,registration=register_fixed_batch(cropped,config)
        # The occupied piece can hide the tape. Its geometry was established at
        # empty-scene preparation; every current fiducial is checked by registration.
        camera_for_picture=lambda image:nominal
        detector=detect_dji_pieces
    result=measure_images(shape, cropped,
                          cv2.cvtColor(empty,cv2.COLOR_BGR2RGB), nominal, layout,camera_for_picture,detector,folder)
    result['detector']='geometry_topface_v1' if detector else 'colour_baseline'
    result['transport_size']=[images[0].shape[1],images[0].shape[0]]
    result['active_size']=[cropped[0].shape[1],cropped[0].shape[0]]
    if registration is not None:
        result['registration']=registration
    return result


def measure_images(shape, images, empty_rgb, nominal, layout, camera_for_picture=None, detector=None, diagnostic_folder=None):
    """Keep the existing seven-image acceptance rules; position and main-apex validity are independent."""
    origin = camera_pose.load_origin()
    frames = []
    seen = []
    errors = []
    triangle_reports=[]
    diagnostic_choice=None
    for image_index,image in enumerate(images):
        try:
            camera_pose.check_resolution((image.shape[1],image.shape[0]), (nominal.width,nominal.height))
            camera = camera_for_picture(image) if camera_for_picture is not None else camera_pose.camera_from_picture(image, nominal, layout)
            frame = (detector or camera_pose.detect_pieces)(image, empty_rgb, camera, origin)
            if shape=='triangle' and len(frame)==1 and getattr(frame[0],'triangle_report',None):
                report={'image_index':image_index,**frame[0].triangle_report}
                triangle_reports.append(report)
                if diagnostic_choice is None or (not diagnostic_choice[2]['accepted'] and report['accepted']):
                    diagnostic_choice=(image,camera,report)
        except Exception as error:
            errors.append(str(error))
            frame=[]
        frames.append(frame)
        seen.append(len(frame)==1 and frame[0].shape==shape)
    if diagnostic_folder is not None and diagnostic_choice is not None:
        from robot_control.target.triangle_scores import save_overlay
        image,camera,report=diagnostic_choice
        try:report['overlay']=save_overlay(image,camera,report,diagnostic_folder)
        except (OSError,cv2.error) as error:report['overlay_error']=str(error)
    position={'position_ok':False,'position_mm':None}
    if not errors and len(frames)==camera_pose.PICTURES and all(seen):
        centres=np.array([frame[0].centre_mat_mm for frame in frames],float)
        middle=np.median(centres,axis=0)
        spread=float(np.linalg.norm(centres-middle,axis=1).max())
        local=middle-np.asarray(origin)
        if np.isfinite(centres).all() and spread<=camera_pose.MAX_SPREAD_MM and np.all(local>=0) and np.all(local<=100):
            position={'position_ok':True,'position_mm':np.round(local,2).tolist(),'position_spread_mm':spread}
    if triangle_reports:position['triangle_diagnostics']=triangle_reports
    try:
        if errors:
            raise camera_pose.MeasureRefused(errors[0])
        proposal = camera_pose.pose_from_detections(frames, SHAPES[shape], origin)
        return {'ok':True, 'pose':list(proposal.pose), 'detected_frames':sum(seen),
                'spread_mm':proposal.spread_mm, 'spread_deg':proposal.spread_deg,**position}
    except camera_pose.MeasureRefused as error:
        return {'ok':False, 'reason':str(error), 'detected_frames':sum(seen),**position}


def compare_positions(top,dji):
    def position(result):
        if result.get('position_ok'):
            return result['position_mm']
        return result['pose'][:2] if result.get('ok') else None
    a,b=position(top),position(dji)
    if a is None or b is None:
        return None
    delta=np.asarray(b,float)-np.asarray(a,float)
    return {'dx_mm':float(delta[0]),'dy_mm':float(delta[1]),'distance_mm':round(float(np.linalg.norm(delta)),3)}


def compare_poses(top, dji, shape):
    if not top.get('ok') or not dji.get('ok'):
        return None
    a,b = np.asarray(top['pose'],float), np.asarray(dji['pose'],float)
    delta = b[:2]-a[:2]
    period = camera_pose.PERIOD_DEG.get(shape)
    angle = None if period is None else abs(float((b[2]-a[2]+period/2)%period-period/2))
    return {'dx_mm':float(delta[0]), 'dy_mm':float(delta[1]),
            'distance_mm':round(float(np.linalg.norm(delta)),3), 'angle_delta_deg':angle}


def hybrid_proposal(top,dji,shape):
    """Select validated sources without averaging or sending network commands."""
    result={'valid':False,'sent_to_romo':False,'reason':'position DJI non confirmée'}
    if dji.get('reason'):
        result['reason']+=f" : {dji['reason']}"
    if not (dji.get('position_ok') or dji.get('ok')):
        # A recognition refusal can use the independently complete native pose.
        # Technical/calibration failures and ambiguous multiple objects stay explicit.
        recognition_refused=dji.get('reason','').startswith((
            'La forme reconnue dans le carré est inconnue',
            'Aucune pièce reconnue dans le carré'))
        if top.get('ok') and recognition_refused:
            xy=top['position_mm'] if top.get('position_ok') else top['pose'][:2]
            angle=0 if shape=='circle' else top['pose'][2]
            return {**result,'valid':True,'reason':'secours Logitech : reconnaissance DJI refusée',
                    'pose':[round(xy[0]),round(xy[1]),angle],'position_mm':list(xy),
                    'position_source':'dessus','angle_source':'sans orientation' if shape=='circle' else 'dessus'}
        return result
    delta=compare_positions(top,dji)
    if delta is not None and delta['distance_mm']>3:
        return {**result,'reason':f"positions en désaccord de {delta['distance_mm']:.2f} mm (maximum 3)"}
    poses=compare_poses(top,dji,shape)
    if poses and poses['angle_delta_deg'] is not None and poses['angle_delta_deg']>5:
        return {**result,'reason':f"angles en désaccord de {poses['angle_delta_deg']:.1f}° (maximum 5)"}
    position_source='dessus' if top.get('position_ok') or top.get('ok') else 'dji'
    position=top if position_source=='dessus' else dji
    xy=position['position_mm'] if position.get('position_ok') else position['pose'][:2]
    if shape=='circle':
        angle,angle_source=0,'sans orientation'
    elif dji.get('ok'):
        angle,angle_source=dji['pose'][2],'dji'
    elif top.get('ok'):
        angle,angle_source=top['pose'][2],'dessus'
    else:
        return {**result,'reason':'orientation absente sur les deux caméras'}
    return {**result,'valid':True,'reason':'proposition de mesure, aucun envoi à ce stade',
            'pose':[round(xy[0]),round(xy[1]),angle],'position_mm':list(xy),
            'position_source':position_source,'angle_source':angle_source}


def summarize(events):
    pairs = [e['delta'] for e in events if e.get('delta') is not None]
    positions=[e.get('position_delta') or e.get('delta') for e in events if e.get('position_delta') or e.get('delta')]
    return {'total':len(events), 'camera_attempts':sum(e.get('attempted',True) for e in events),
            'not_acquired':sum(not e.get('attempted',True) for e in events), 'top_success':sum(bool(e['top'].get('ok')) for e in events),
            'hybrid_proposals':sum(bool(e.get('hybrid',{}).get('valid')) for e in events),
            'dji_success':sum(bool(e['dji'].get('ok')) for e in events), 'paired':len(pairs),
            'top_detected':sum(e['top'].get('detected_frames',0)==camera_pose.PICTURES for e in events),
            'dji_detected':sum(e['dji'].get('detected_frames',0)==camera_pose.PICTURES for e in events),
            'position_pairs':len(positions),
            'positions_within_3mm':sum(d['distance_mm']<=3 for d in positions),
            'median_position_delta_mm':None if not positions else float(np.median([d['distance_mm'] for d in positions])),
            'within_3mm':sum(d['distance_mm'] <= 3 for d in pairs),
            'within_3mm_5deg':sum(d['distance_mm'] <= 3 and (d['angle_delta_deg'] is None or d['angle_delta_deg'] <= 5) for d in pairs),
            'median_delta_mm':None if not pairs else float(np.median([d['distance_mm'] for d in pairs])),
            'max_delta_mm':None if not pairs else max(d['distance_mm'] for d in pairs),
            'coverage':{f'{shape}/{cell}':sum(e['shape']==shape and e['cell']==cell for e in events)
                        for shape,cell in sorted({(e['shape'],e['cell']) for e in events})},
            'accuracy_validated':False}


class Comparison:
    def __init__(self, folder, top, dji, rest, wait=time.sleep):
        self.folder, self.top, self.dji = Path(folder), top, dji
        self.rest, self.wait = rest, wait
        self.events = []

    def summary(self):
        return summarize(self.events)

    def run(self, shape, case):
        event = {'id':uuid.uuid4().hex, 'time':time.time(), 'shape':shape, 'cell':case,
                 'frame_id':'romo_red_dot', 'sent_to_romo':False, 'calibration':'DJI expérimentale ; hauteur mesurée'}
        folder = self.folder / event['id']
        folder.mkdir(parents=True)
        def guarded(measure, name):
            try:
                return measure(shape,folder/name)
            except Exception as error:
                return {'ok':False,'reason':str(error)}
        # Trial completion is published one control tick before the idle rest flag.
        # Allow settling, requiring a full second of uninterrupted measured rest.
        stable_samples = 0
        for _ in range(100):
            at_rest = self.rest()
            self.wait(.05)
            stable_samples = stable_samples + 1 if at_rest and self.rest() else 0
            if stable_samples >= 20:
                break
        event['attempted'] = stable_samples >= 20
        if event['attempted']:
            with ThreadPoolExecutor(max_workers=2) as pool:
                a,b = pool.submit(guarded,self.top,'top'),pool.submit(guarded,self.dji,'dji')
                event['top'],event['dji'] = a.result(),b.result()
            if not self.rest():
                event['top']=event['dji']={'ok':False,'reason':'repos perdu pendant les acquisitions'}
        else:
            event['top']=event['dji']={'ok':False,'reason':'Mesure non lancée : repos mesuré continu non confirmé après 5 s. Vérifiez le bras ; aucune caméra testée.'}
        event['delta'] = compare_poses(event['top'],event['dji'],shape)
        event['position_delta'] = compare_positions(event['top'],event['dji'])
        event['hybrid'] = hybrid_proposal(event['top'],event['dji'],shape)
        self.events.append(event)
        with (self.folder/'results.jsonl').open('a',encoding='utf-8') as stream:
            stream.write(json.dumps(event,ensure_ascii=False)+'\n')
        (self.folder/'summary.json').write_text(json.dumps(self.summary(),indent=2,ensure_ascii=False),encoding='utf-8')
        return event


def for_session(config_file, bridge, state):
    """Construct the comparison before connecting the arm; a missing preparation is an explicit startup error."""
    from robot_control.link.service import fresh_pictures
    from robot_control.target.live_scene import load_empty_cells
    from robot_control.twin.store import load_twin_cameras
    config = json.loads(Path(config_file).read_text(encoding='utf-8'))
    if config.get('schema') != 1 or not Path(config['folder'],'empty.png').exists():
        raise ValueError('Préparation DJI absente ou incompatible.')
    Camera.from_dict(config['camera'])
    stored = load_twin_cameras(ROOT/'calibration/twin/cameras.json')
    session = Path(config['folder'])/'runs'/uuid.uuid4().hex
    session.mkdir(parents=True)

    def top(shape,folder):
        folder.mkdir(parents=True)
        pictures = fresh_pictures(bridge,bridge.frame_count)
        for i,picture in enumerate(pictures):
            cv2.imwrite(str(folder/f'{i:02}.png'), cv2.cvtColor(picture,cv2.COLOR_RGB2BGR))
        empty=load_empty_cells().get('dessus')
        if empty is None:
            raise ValueError('Photo vide de la caméra du dessus absente.')
        return measure_images(shape,[cv2.cvtColor(p,cv2.COLOR_RGB2BGR) for p in pictures],
                              empty,stored.cameras['dessus'],stored.layout)

    comparison = Comparison(session,top,lambda shape,folder:measure_dji(shape,folder,config),
                            rest=lambda:bool(bridge.arm_at_rest))
    def after_drop(target,case):
        state.log('Comparatif DJI : attente du repos (5 s max) + stabilisation 1 s, deux lots frais ; aucun envoi à Pierre.')
        result = comparison.run(target.shape,case)
        registration=result['dji'].get('registration')
        if registration:
            dx,dy=registration['translation_px']
            state.log(f'Recalage DJI : translation observée X={dx:+.2f}, Y={dy:+.2f} px, '
                      'compensée sur les images ; calibration et coordonnées théoriques inchangées.')
        for key,label in [('top','Dessus'),('dji','DJI')]:
            measure = result[key]
            if measure['ok']:
                state.log(f"Comparatif {label} : X={measure['pose'][0]} Y={measure['pose'][1]} mm, angle={measure['pose'][2]}°")
            elif measure.get('position_ok'):
                x,y=measure['position_mm']
                state.log(f"Comparatif {label} : position X={x:.1f} Y={y:.1f} mm valide ; mesure complète refusée : {measure['reason']}")
            else:
                state.log(f"Comparatif {label} : REFUS : {measure['reason']}")
        if result['position_delta']:
            delta=result['position_delta']
            state.log(f"Comparatif positions : DJI − Dessus, ΔX={delta['dx_mm']:+.1f} mm, ΔY={delta['dy_mm']:+.1f} mm ; distance={delta['distance_mm']:.1f} mm.")
        hybrid=result['hybrid']
        if hybrid['valid']:
            x,y,angle=hybrid['pose']
            state.log(f"Pour Pierre — TEST NON ENVOYÉ : X={x} mm, Y={y} mm, angle={angle}° ; origine=point rouge ; "
                      f"position={hybrid['position_source']}, angle={hybrid['angle_source']}.")
        else:
            state.log(f"Proposition combinée non disponible : {hybrid['reason']}.")
        if result['delta']:
            delta=result['delta']
            state.log(f"Comparatif : écart XY={delta['distance_mm']:.1f} mm ; angle={delta['angle_delta_deg']}°. Accord entre caméras, précision absolue non validée.")
        total=comparison.summary()
        state.set(camera_comparison={**total,'last':result,'folder':str(session)})
        state.log(f"Bilan comparatif : mesures complètes dessus {total['top_success']}/{total['camera_attempts']}, DJI {total['dji_success']}/{total['camera_attempts']}, propositions combinées {total['hybrid_proposals']}/{total['camera_attempts']}, positions comparables {total['position_pairs']}, angles comparables {total['paired']}, non acquis {total['not_acquired']}. Pause : retirez la pièce avant le prochain essai.")
    return after_drop


if __name__ == '__main__':
    if len(sys.argv)==3 and sys.argv[1]=='capture':
        capture_worker(sys.argv[2])
    else:
        raise SystemExit('Capture interne : utiliser scripts/dji_compare.py pour préparer le test.')
