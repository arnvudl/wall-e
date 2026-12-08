"""Prepare or report a separate DJI experiment. No robot imports, movement or network calls."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def static_measure(config_file, shape, folder):
    """One camera-only batch. Never connect motors or instantiate a TCP service."""
    from robot_control.auto.camera_comparison import measure_dji
    config_file=Path(config_file).resolve()
    raw=config_file.read_bytes()
    config=json.loads(raw)
    folder=Path(folder).resolve()
    folder.mkdir(parents=True,exist_ok=False)
    x0,y0,x1,y1=config['crop']
    try:
        measured=measure_dji(shape,folder/'capture',config)
    except Exception as error:
        measured={'ok':False,'reason':str(error)}
    result={'config':str(config_file),'config_sha256':hashlib.sha256(raw).hexdigest(),
            'camera':'OsmoAction6','height_cm':config['height_cm'],'mode':config.get('mode'),
            'expected_transport_size':config['transport_size'],'active_size':[x1-x0,y1-y0],
            'frame_id':'romo_red_dot','units':{'xy':'mm','angle':'deg'},
            'shape':shape,'sent_to_romo':False,'measurement':measured}
    (folder/'measurement.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
    return result


def main():
    from robot_control.auto.camera_comparison import DEFAULT_FOLDER, active_crop, capture_dji, fit_dji_camera, summarize
    import cv2
    import numpy as np
    from robot_control.twin.calibration import detect_markers

    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='command',required=True)
    prepare=commands.add_parser('prepare',help='nouvelle photo vide DJI + calibration expérimentale ; aucun fichier existant remplacé')
    prepare.add_argument('--height-cm',type=float,required=True,help='hauteur verticale objectif/tapis en cm')
    prepare.add_argument('--folder',type=Path,default=DEFAULT_FOLDER)
    prepare.add_argument('--fixed-square',action='store_true',help='DJI fixe : carré de ruban + un ArUco visible')
    prepare.add_argument('--square-mm',type=float,nargs=2,default=[100.,100.],metavar=('LARGEUR','HAUTEUR'),help='dimensions intérieures mesurées du carré (mm)')
    report=commands.add_parser('report',help='bilan de tous les essais, y compris les refus')
    report.add_argument('folder',type=Path,help='dossier runs/session affiché dans le journal')
    replay=commands.add_parser('replay',help='comparer les deux détecteurs sur les mêmes images enregistrées, sans matériel')
    replay.add_argument('config',type=Path)
    replay.add_argument('folders',type=Path,nargs='+')
    replay.add_argument('--shape',choices=['triangle','circle','hexagon','star'],default='triangle')
    save=commands.add_parser('save-reference',help='conserver la photo de recalage associée à la calibration, sans caméra')
    save.add_argument('config',type=Path)
    align=commands.add_parser('align',help='DJI seule : guides superposés pour retrouver sa position')
    align.add_argument('config',type=Path)
    measure=commands.add_parser('measure',help='DJI seule, bras immobiles : un lot de mesure sans moteurs ni TCP')
    measure.add_argument('config',type=Path)
    measure.add_argument('--shape',choices=['triangle','circle','hexagon','star'],required=True)
    measure.add_argument('--folder',type=Path,help='nouveau dossier de résultat ; créé automatiquement si omis')
    args=parser.parse_args()
    if args.command=='measure':
        print('DJI SEULE : garder les deux bras immobiles et hors tension ; aucun moteur ni TCP ouvert.')
        folder=args.folder or DEFAULT_FOLDER/'static'/uuid.uuid4().hex
        result=static_measure(args.config,args.shape,folder)
        print(json.dumps(result,indent=2,ensure_ascii=False))
        print(f'Résultat et captures : {folder.resolve()}')
        return 0 if result['measurement']['ok'] else 2
    if args.command=='save-reference':
        from robot_control.auto.dji_alignment import save_reference
        print(save_reference(args.config))
        return 0
    if args.command=='align':
        from robot_control.auto.dji_alignment import run_guide
        return run_guide(args.config)
    if args.command=='report':
        events=[json.loads(line) for line in (args.folder/'results.jsonl').read_text(encoding='utf-8').splitlines() if line.strip()]
        print(json.dumps(summarize(events),indent=2,ensure_ascii=False))
        return 0
    if args.command=='replay':
        from robot_control.auto.camera_comparison import measure_images
        from robot_control.auto.dji_fixed_square import register_fixed_batch
        from robot_control.auto.dji_measure import detect_dji_pieces
        from robot_control.twin.camera import Camera
        config=json.loads(args.config.read_text(encoding='utf-8'))
        if config.get('mode')!='fixed_square':
            raise ValueError('Le rejeu géométrique attend un profil DJI fixe.')
        nominal=Camera.from_dict(config['camera'])
        layout={int(k):v for k,v in config['layout'].items()}
        empty=cv2.cvtColor(cv2.imread(str(Path(config['folder'])/'empty.png')),cv2.COLOR_BGR2RGB)
        x0,y0,x1,y1=config['crop']
        results=[]
        for folder in args.folders:
            raw=[cv2.imread(str(p)) for p in sorted(folder.glob('[0-9][0-9].png'))]
            if len(raw)!=7 or any(p is None or [p.shape[1],p.shape[0]]!=config['transport_size'] for p in raw):
                raise ValueError(f'{folder} : sept images originales à la bonne résolution sont nécessaires.')
            images=[p[y0:y1,x0:x1] for p in raw]
            def measure(detector):
                try:
                    aligned,registration=register_fixed_batch(images,config)
                    result=measure_images(args.shape,aligned,empty,nominal,layout,
                                          lambda image:nominal,detector)
                    result['registration']=registration
                    return result
                except Exception as error:
                    return {'ok':False,'reason':str(error)}
            results.append({'folder':str(folder),'baseline':measure(None),'geometry':measure(detect_dji_pieces)})
        print(json.dumps(results,indent=2,ensure_ascii=False))
        return 0
    print('PRÉPARATION DJI SEULE : robots immobiles, carré de dépôt vide ; '+('un ArUco et les quatre coins du carré visibles.' if args.fixed_square else 'quatre ArUco visibles.'))
    print('Retirez toutes les pièces du tapis, sans déplacer caméra ni tapis. Les références existantes restent intactes.')
    if input('Tapez VIDE pour capturer la nouvelle référence DJI : ').strip()!='VIDE':
        print('Préparation annulée.')
        return 1
    folder=args.folder.resolve()/uuid.uuid4().hex
    folder.mkdir(parents=True)
    images=capture_dji(folder/'preparation')
    image=np.median(np.stack(images),axis=0).astype(np.uint8)
    crop=active_crop(image);x0,y0,x1,y1=crop
    empty=image[y0:y1,x0:x1]
    stored=json.loads((ROOT/'calibration/twin/cameras.json').read_text(encoding='utf-8'))
    layout={int(k):v for k,v in stored['layout'].items()}
    observed=detect_markers(empty)
    extra={}
    if args.fixed_square:
        from robot_control.auto.dji_fixed_square import square_from_marker,fit_fixed_square
        from robot_control.link.camera_pose import load_origin
        if not all(np.isfinite(n) and 60<=n<=200 for n in args.square_mm):
            raise ValueError('Dimensions du carré attendues entre 60 et 200 mm.')
        origin=load_origin()
        anchor,world,pixels=square_from_marker(empty,observed,layout,origin,args.square_mm)
        camera,error=fit_fixed_square({anchor:observed[anchor]},layout,world,pixels,(empty.shape[1],empty.shape[0]),args.height_cm/100)
        extra={'mode':'fixed_square','anchor_id':anchor,'anchor_pixels':observed[anchor].tolist(),
               'square_pixels':pixels.tolist(),'square_world':world.tolist(),'square_mm':args.square_mm,
               'origin_mat_mm':list(origin),
               'registration_limits_px':{'translation':12.,'deformation':2.5,'variation':1.5}}
    else:
        camera,error=fit_dji_camera(observed,layout,(empty.shape[1],empty.shape[0]),args.height_cm/100)
    if not cv2.imwrite(str(folder/'empty.png'),empty):
        raise OSError('Photo vide DJI non écrite.')
    config={'schema':1,'folder':str(folder),'transport_size':[image.shape[1],image.shape[0]],'crop':crop,
            'camera':camera.to_dict(),'layout':layout,'height_cm':args.height_cm,'reprojection_px':error,
            'calibration_validated':False,'note':'Estimation sur repères et hauteur ; à comparer aux positions connues.',**extra}
    config_file=folder/'config.json'
    config_file.write_text(json.dumps(config,indent=2),encoding='utf-8')
    print(f'Préparation enregistrée ; écart marqueurs {error:.2f} px. Précision absolue non validée.')
    print('Fermez cet outil puis lancez (la commande demande la confirmation de mouvement habituelle) :')
    print(f'.\\.venv\\Scripts\\so101.exe auto --compare-dji "{config_file}"')
    return 0


if __name__=='__main__':
    raise SystemExit(main())
