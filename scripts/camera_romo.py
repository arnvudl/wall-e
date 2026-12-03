r"""The top camera measures the piece in Romo's square and DISPLAYS the command to type in the chat_ia window.
It sends nothing. Close the cell first; the empty-mat picture must be up to date (menu "Cellule vide", so101 vide).

python scripts\camera_romo.py ROND               -> posee X Y A
python scripts\camera_romo.py ROND --corrigee    -> corrigee X Y A
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))

from robot_control.hardware.camera_store import load_cameras
from robot_control.link import camera_pose
from robot_control.link.protocol import SHAPES
from robot_control.target.live_scene import EMPTY_DIR, load_empty_cells
from robot_control.twin.store import load_twin_cameras


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("forme", type=str.upper, choices=sorted(SHAPES))
    parser.add_argument("--corrigee", action="store_true", help="afficher une commande de correction")
    parser.add_argument("--camera", type=int, help="numéro de la caméra du dessus (sinon celui enregistré)")
    args = parser.parse_args()
    try:
        index = args.camera
        if index is None:
            index = load_cameras(PROJECT / "robot_control_data" / "cameras.json").get("dessus")
        if index is None:
            raise camera_pose.MeasureRefused("caméra du dessus non enregistrée (--camera N)")
        origin = camera_pose.load_origin()
        empty = load_empty_cells().get("dessus")
        if empty is None:
            raise camera_pose.MeasureRefused("pas de photo du tapis vide (so101 vide)")
        taken = datetime.fromtimestamp((EMPTY_DIR / "dessus.png").stat().st_mtime)
        print(f"Photo du tapis vide du {taken:%d/%m à %H:%M} (à refaire si la caméra ou le tapis a bougé).")
        stored = load_twin_cameras(PROJECT / "calibration" / "twin" / "cameras.json")
        nominal = stored.cameras["dessus"]
        frames = []
        for picture in camera_pose.grab(index):
            camera_pose.check_resolution((picture.shape[1], picture.shape[0]), (nominal.width, nominal.height))
            camera = camera_pose.camera_from_picture(picture, nominal, stored.layout)
            frames.append(camera_pose.detect_pieces(picture, empty, camera, origin))
        proposal = camera_pose.pose_from_detections(frames, args.forme, origin)
    except (camera_pose.MeasureRefused, OSError, ValueError, KeyError) as error:
        print(f"REFUS : {error}")
        return 1
    print(f"{datetime.now():%H:%M:%S}  {proposal.shape}  (écart entre images : {proposal.spread_mm:.1f} mm, "
          f"{proposal.spread_deg:.0f} degrés)")
    print(f"Angle : {camera_pose.angle_note(proposal)}")
    print("Rien n'est envoyé. Vérifiez, puis tapez dans la fenêtre chat_ia :")
    print(f"    {camera_pose.command_line(proposal, args.corrigee)}")
    print("Si la pièce bouge, relancez la mesure.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
