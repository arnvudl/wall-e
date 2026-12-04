"""Exchange-cell geometry and honest post-delivery coordinate reports (no robot/network calls)."""
from __future__ import annotations

import time
import uuid
import numpy as np
import cv2

from robot_control.target.drops import cell_centres


FRAME_ID = "mat_aruco_0"
EXCHANGE_FRAME_ID = "exchange_bottom_left"


def piece_orientation(piece, centre, world_outline=None) -> dict:
    """Planar orientation only. Never substitute the modulo-120 grasp aid for an isosceles apex."""
    shape = getattr(piece, 'shape', None)
    result = {'yaw_deg': None, 'orientation_valid': False, 'orientation_feature': None,
              'orientation_period_deg': None, 'apex_mm': None, 'orientation_reason': 'contour ou pointe non exploitable'}
    if shape == 'circle':
        result['orientation_reason'] = 'orientation non applicable au cercle'
        return result
    if shape == 'triangle':
        result.update(orientation_feature='main_apex', orientation_period_deg=360)
        tip = getattr(piece, 'tip_xy', None)
        if tip is None or centre is None:
            result['orientation_reason'] = 'pointe principale ambiguë ; ne pas utiliser l’angle modulo 120° de la prise'
            return result
        tip = np.asarray(tip, float)
        if tip.shape != (2,) or not np.isfinite(tip).all():
            return result
        delta = tip - centre
        if not .008 <= np.linalg.norm(delta) <= .03:
            return result
        angle = (float(np.degrees(np.arctan2(delta[1], delta[0])))+180) % 360 - 180
        result.update(yaw_deg=(round(angle,1)+180)%360-180, orientation_valid=True,
                      apex_mm={'x':round(float(tip[0]*1000),1),'y':round(float(tip[1]*1000),1)},
                      orientation_reason='direction du centre vers la pointe principale estimée')
        return result
    if shape not in ('star', 'hexagon') or world_outline is None or centre is None:
        return result
    points = np.asarray(world_outline, np.float32).reshape(-1,1,2)
    corners = cv2.approxPolyDP(points, .02*cv2.arcLength(points,True),True).reshape(-1,2)
    symmetry, expected = (5,10) if shape == 'star' else (6,6)
    result.update(orientation_period_deg=360/symmetry, orientation_feature='equivalent_tip' if shape == 'star' else 'equivalent_vertex')
    if len(corners) != expected:
        return result
    delta = corners - np.asarray(centre)
    if shape == 'star':
        delta = delta[np.argsort(np.linalg.norm(delta,axis=1))[-5:]]
    phase = np.mean(np.exp(1j*symmetry*np.arctan2(delta[:,1],delta[:,0])))
    if abs(phase) < .85:
        return result
    period = 360/symmetry
    angle = float(np.degrees(np.angle(phase))/symmetry) % period
    result.update(yaw_deg=round(angle,1)%period, orientation_valid=True,
                  orientation_reason=f'orientation équivalente modulo {period:g}°, sans pointe unique')
    return result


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


def delivery_measurement(pieces, case: str, shape: str, scene: dict, camera=None, operator_validated: bool = False) -> dict:
    centre = cell_centres(scene["zones"]["exchange"], 2, 2)[case]
    found = pieces_in_cell(pieces, scene, case)
    valid = len(found) == 1 and found[0].shape == shape and (found[0].conform or operator_validated)
    measured = np.asarray(found[0].centre_m, float) if valid else None
    world_outline = None
    if valid and camera is not None:
        from robot_control.target.conformity import PIECE_TOP_Z

        points = camera.backproject_to_plane(np.asarray(found[0].outline_px), z=PIECE_TOP_Z)[:, :2]
        world_outline = points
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
    orientation = piece_orientation(found[0], measured, world_outline) if valid else piece_orientation(None,None)
    zone = scene['zones']['exchange']
    origin = np.array([zone['x'][0], zone['y'][0]])
    local = None if measured is None else (measured-origin)*1000
    local_tip = None
    if orientation['apex_mm'] is not None:
        local_tip = {'x':round(orientation['apex_mm']['x']-origin[0]*1000,1),
                     'y':round(orientation['apex_mm']['y']-origin[1]*1000,1)}
    return {"id": uuid.uuid4().hex, "timestamp": time.time(), "cell": case, "shape": shape,
            "frame_id": FRAME_ID, "units": "mm", "target_mm": {"x": round(float(centre[0]*1000),1), "y": round(float(centre[1]*1000),1)},
            "measured_mm": None if measured is None else {"x": round(float(measured[0]*1000),1), "y": round(float(measured[1]*1000),1)},
            "error_mm": None if measured is None else round(float(np.linalg.norm(measured-centre)*1000),1),
            "measurement_valid": bool(valid), "operator_validated": operator_validated, "measurement_source": "top_camera_estimate",
            "exchange_frame_id": EXCHANGE_FRAME_ID,
            "exchange_origin_mat_mm": {'x':round(float(origin[0]*1000),1),'y':round(float(origin[1]*1000),1)},
            "exchange_size_mm": {'x':round(float(np.ptp(zone['x'])*1000),1),'y':round(float(np.ptp(zone['y'])*1000),1)},
            "exchange_pose": None if local is None else {'x_mm':round(float(local[0]),1),'y_mm':round(float(local[1]),1),'angle_deg':orientation['yaw_deg']},
            "exchange_target_mm": {'x':round(float((centre[0]-origin[0])*1000),1),'y':round(float((centre[1]-origin[1])*1000),1)},
            "exchange_apex_mm": local_tip, **orientation,
            "uncertainty_mm": None, "reason": "position estimée, précision non validée" if valid
            else "pièce attendue absente, ambiguë ou non conforme dans la case"}
