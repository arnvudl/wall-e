"""Prepare or report a separate DJI experiment. No robot imports, movement or network calls."""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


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
    report=commands.add_parser('report',help='bilan de tous les essais, y compris les refus')
    report.add_argument('folder',type=Path,help='dossier runs/session affiché dans le journal')
    args=parser.parse_args()
    if args.command=='report':
        events=[json.loads(line) for line in (args.folder/'results.jsonl').read_text(encoding='utf-8').splitlines() if line.strip()]
        print(json.dumps(summarize(events),indent=2,ensure_ascii=False))
        return 0
    print('PRÉPARATION DJI SEULE : robots immobiles, carré de dépôt vide, quatre ArUco visibles.')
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
    camera,error=fit_dji_camera(detect_markers(empty),layout,(empty.shape[1],empty.shape[0]),args.height_cm/100)
    if not cv2.imwrite(str(folder/'empty.png'),empty):
        raise OSError('Photo vide DJI non écrite.')
    config={'schema':1,'folder':str(folder),'transport_size':[image.shape[1],image.shape[0]],'crop':crop,
            'camera':camera.to_dict(),'layout':layout,'height_cm':args.height_cm,'reprojection_px':error,
            'calibration_validated':False,'note':'Estimation sur marqueurs et hauteur ; à comparer aux positions connues.'}
    config_file=folder/'config.json'
    config_file.write_text(json.dumps(config,indent=2),encoding='utf-8')
    print(f'Préparation enregistrée ; écart marqueurs {error:.2f} px. Précision absolue non validée.')
    print('Fermez cet outil puis lancez (la commande demande la confirmation de mouvement habituelle) :')
    print(f'.\\.venv\\Scripts\\so101.exe auto --compare-dji "{config_file}"')
    return 0


if __name__=='__main__':
    raise SystemExit(main())
