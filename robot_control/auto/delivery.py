"""Exchange-cell geometry and honest post-delivery coordinate reports (no robot/network calls)."""
from __future__ import annotations

import time
import uuid
import numpy as np
import cv2

from robot_control.target.drops import cell_centres


FRAME_ID = "mat_aruco_0"


def cell_zone(scene: dict, case: str) -> dict:
    centres = cell_centres(scene["zones"]["exchange"], 2, 2)
    if case not in centres:
        raise ValueError(f"Case inconnue : {case}")
    zone = scene["zones"]["exchange"]
    half = np.array([np.ptp(zone["x"]), np.ptp(zone["y"])])/4
    centre = centres[case]
    return {"x": [centre[0]-half[0], centre[0]+half[0]], "y": [centre[1]-half[1], centre[1]+half[1]]}


def pieces_in_cell(pieces, scene: dict, case: str):
    zone = cell_zone(scene, case)
    # Include boundaries conservatively: never declare a shared edge unoccupied.
    return [p for p in pieces if zone["x"][0]-1e-9 <= p.centre_m[0] <= zone["x"][1]+1e-9
            and zone["y"][0]-1e-9 <= p.centre_m[1] <= zone["y"][1]+1e-9]


def delivery_measurement(pieces, case: str, shape: str, scene: dict, camera=None) -> dict:
    centre = cell_centres(scene["zones"]["exchange"], 2, 2)[case]
    found = pieces_in_cell(pieces, scene, case)
    valid = len(found) == 1 and found[0].shape == shape and found[0].conform
    measured = np.asarray(found[0].centre_m, float) if valid else None
    if valid and camera is not None:
        from robot_control.target.conformity import PIECE_TOP_Z

        points = camera.backproject_to_plane(np.asarray(found[0].outline_px), z=PIECE_TOP_Z)[:, :2]
        if not np.isfinite(points).all():
            valid, measured = False, None
        else:
            moments = cv2.moments(np.asarray(points, np.float32).reshape(-1, 1, 2))
            if abs(moments['m00']) <= 1e-12:
                valid, measured = False, None
            else:
                measured = np.array([moments['m10']/moments['m00'], moments['m01']/moments['m00']])
                zone = cell_zone(scene, case)
                if not (zone['x'][0] <= measured[0] <= zone['x'][1] and zone['y'][0] <= measured[1] <= zone['y'][1]):
                    valid, measured = False, None
    if measured is not None and not np.isfinite(measured).all():
        valid, measured = False, None
    return {"id": uuid.uuid4().hex, "timestamp": time.time(), "cell": case, "shape": shape,
            "frame_id": FRAME_ID, "units": "mm", "target_mm": {"x": round(float(centre[0]*1000),1), "y": round(float(centre[1]*1000),1)},
            "measured_mm": None if measured is None else {"x": round(float(measured[0]*1000),1), "y": round(float(measured[1]*1000),1)},
            "error_mm": None if measured is None else round(float(np.linalg.norm(measured-centre)*1000),1),
            "measurement_valid": bool(valid), "measurement_source": "top_camera_estimate", "yaw_deg": None,
            "uncertainty_mm": None, "reason": "position estimée, précision non validée" if valid
            else "pièce attendue absente, ambiguë ou non conforme dans la case"}
