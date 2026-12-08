"""Experimental fixed DJI calibration from the measured exchange square and one known ArUco.

No homography of the mat is mistaken for the top of a piece: the fitted camera still uses z=13.4 mm.
Only the local comparator can opt into this method; the production Romo path stays unchanged.
"""
from __future__ import annotations

from itertools import permutations

import cv2
import numpy as np
from scipy.optimize import least_squares

from robot_control.link.camera_pose import MeasureRefused
from robot_control.twin.camera import Camera
from robot_control.twin.calibration import detect_markers, marker_corners_world, pose_from_markers


def find_square(image, expected):
    """Find the green hole of the white tape frame; preserve the world-corner order of the prediction."""
    expected=np.asarray(expected,float).reshape(4,2)
    hsv=cv2.cvtColor(image,cv2.COLOR_BGR2HSV)
    white=cv2.inRange(hsv,(0,0,145),(179,75,255))
    white=cv2.morphologyEx(white,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
    contours,hierarchy=cv2.findContours(white,cv2.RETR_TREE,cv2.CHAIN_APPROX_NONE)
    side=float(np.mean(np.linalg.norm(expected-np.roll(expected,1,axis=0),axis=1)))
    expected_area=abs(cv2.contourArea(expected.astype(np.float32)))
    candidates=[]
    if hierarchy is not None:
        for i,contour in enumerate(contours):
            if hierarchy[0][i][3]<0 or not .5*expected_area<cv2.contourArea(contour)<1.5*expected_area:
                continue
            approx=cv2.approxPolyDP(contour,.02*cv2.arcLength(contour,True),True)
            if len(approx)!=4 or not cv2.isContourConvex(approx):
                continue
            ordered=min((np.asarray(p,float) for p in permutations(approx[:,0,:])),
                        key=lambda p:float(np.linalg.norm(p-expected,axis=1).mean()))
            error=float(np.linalg.norm(ordered-expected,axis=1).max())
            if error<.2*side:
                # Intersect robust lines fitted to the middle of each side. A ragged
                # tape corner must not make the fixed frame jump by several pixels.
                boundary=contour[:,0,:].astype(float)
                lines=[]
                for start,end in zip(ordered,np.roll(ordered,-1,axis=0)):
                    vector=end-start
                    length=float(np.linalg.norm(vector))
                    along=((boundary-start)@vector)/(length*length)
                    distance=np.abs((boundary[:,0]-start[0])*vector[1]-(boundary[:,1]-start[1])*vector[0])/length
                    selected=boundary[(along>.15)&(along<.85)&(distance<.06*side)]
                    if len(selected)<12:
                        break
                    vx,vy,x,y=cv2.fitLine(selected.astype(np.float32),cv2.DIST_HUBER,0,.01,.01).ravel()
                    lines.append((np.array([x,y]),np.array([vx,vy])))
                if len(lines)!=4:
                    continue
                refined=[]
                for j in range(4):
                    a,u=lines[j-1];b,v=lines[j]
                    matrix=np.c_[u,-v]
                    if abs(np.linalg.det(matrix))<.2:
                        break
                    refined.append(a+np.linalg.solve(matrix,b-a)[0]*u)
                if len(refined)==4:
                    candidates.append((error,np.asarray(refined,float)))
    if not candidates:
        raise MeasureRefused('Les quatre coins intérieurs du carré ne sont pas lisibles : ruban masqué ou cadrage changé.')
    return min(candidates,key=lambda item:item[0])[1]


def square_from_marker(image, observed, layout, origin_mm, size_mm):
    """Use the marker only to locate/order the square; its tiny baseline is not the final metric transform."""
    ids=sorted(set(observed)&set(layout))
    if not ids:
        raise MeasureRefused('Aucun repère ArUco connu visible près du carré.')
    anchor=max(ids,key=lambda i:abs(cv2.contourArea(np.asarray(observed[i],np.float32))))
    marker=marker_corners_world(layout)[anchor]
    origin=np.asarray(origin_mm,float)/1000
    width,height=np.asarray(size_mm,float)/1000
    world=np.c_[np.array([origin,origin+[width,0],origin+[width,height],origin+[0,height]]),np.zeros(4)]
    homography=cv2.getPerspectiveTransform(marker[:,:2].astype(np.float32),np.asarray(observed[anchor],np.float32))
    predicted=cv2.perspectiveTransform(world[None,:,:2].astype(np.float32),homography)[0]
    return anchor,world,find_square(image,predicted)


def fit_fixed_square(observed, layout, square_world, square_pixels, size, height_m):
    if not np.isfinite(height_m) or not .15<=height_m<=3:
        raise ValueError('Hauteur DJI attendue entre 15 et 300 cm.')
    ids=sorted(set(observed)&set(layout))
    if not ids:
        raise ValueError('Un repère ArUco connu est nécessaire pour ce repère fixe.')
    markers=marker_corners_world(layout)
    points=np.concatenate([np.asarray(square_world,float),*[markers[k] for k in ids]])
    pixels=np.concatenate([np.asarray(square_pixels,float),*[observed[k] for k in ids]])
    if points.shape[1]!=3 or pixels.shape[1]!=2 or not np.isfinite(points).all() or not np.isfinite(pixels).all():
        raise ValueError('Coins du carré invalides.')
    edge=np.median([np.linalg.norm(observed[k][0]-observed[k][1]) for k in ids])
    f0=float(edge*height_m/.048)
    start=pose_from_markers({k:observed[k] for k in ids},layout,f0,size)
    def camera(p):
        return Camera(float(p[0]),float(p[1]),p[2:5],p[5:8],*size)
    def residual(p):
        model=camera(p)
        # The measured square defines the origin. The old marker layout locates/orders
        # it initially, but is not an independent millimetre reference for its tape.
        fitted_layout={k:p[8+3*i:11+3*i] for i,k in enumerate(ids)}
        fitted_markers=marker_corners_world(fitted_layout)
        fitted_points=np.concatenate([np.asarray(square_world,float),*[fitted_markers[k] for k in ids]])
        return np.r_[(model.project(fitted_points)-pixels).ravel(),(model.centre[2]-height_m)*500]
    initial=np.r_[f0,0.,start.rvec,start.tvec,np.concatenate([layout[k] for k in ids])]
    fit=least_squares(residual,initial,x_scale='jac',
                      bounds=(np.r_[50.,-.8,np.full(len(initial)-2,-np.inf)],np.r_[10000.,.8,np.full(len(initial)-2,np.inf)]))
    model=camera(fit.x)
    error=float(np.sqrt(np.mean(np.sum(residual(fit.x)[:-1].reshape(-1,2)**2,axis=1))))
    if not fit.success or not np.isfinite(error) or error>2 or abs(model.centre[2]-height_m)>.02:
        raise ValueError(f'Repère fixe DJI inexploitable : écart de reprojection {error:.2f} px.')
    return model,error


def _anchor_camera(image, config):
    """The fiducial must pass on every frame, even when tape checks are aggregated."""
    nominal=Camera.from_dict(config['camera'])
    if (image.shape[1],image.shape[0])!=(nominal.width,nominal.height):
        raise MeasureRefused('Résolution DJI modifiée depuis la préparation du repère fixe.')
    observed=detect_markers(image)
    anchor=config['anchor_id']
    if anchor not in observed:
        raise MeasureRefused(f'Le repère ArUco {anchor} de contrôle est masqué : mesure DJI non lancée.')
    deltas=np.asarray(observed[anchor])-config['anchor_pixels']
    distances=np.linalg.norm(deltas,axis=1)
    shift=float(np.median(distances))
    worst=float(distances.max())
    deformation=float(np.linalg.norm(deltas-np.median(deltas,axis=0),axis=1).max())
    if shift>3 or worst>5 or deformation>1.5:
        raise MeasureRefused(f'Cadrage DJI déplacé ou repère illisible : médiane {shift:.2f} px, '
                             f'maximum {worst:.2f} px, déformation {deformation:.2f} px. '
                             'Vérifiez le support ; refaire la préparation si la caméra a bougé.')
    return nominal


def _check_square(corners,config):
    expected=np.asarray(config['square_pixels'],float)
    errors=np.linalg.norm(corners-expected,axis=1)
    # One ragged tape corner is not a camera motion. The independent ArUco
    # remains constrained to 3 px; coherent tape motion or a large outlier still refuses.
    if np.median(errors)>4 or errors.max()>8:
        raise MeasureRefused('Carré de dépôt déplacé ou bord masqué : refaire la préparation ou dégager le ruban.')


def fixed_camera(image, config):
    """Single-image diagnostic; full measurements use the seven-frame tape estimate below."""
    nominal=_anchor_camera(image,config)
    _check_square(find_square(image,config['square_pixels']),config)
    return nominal


def fixed_batch_camera(images,config):
    """Verify every marker and the median tape geometry; never move the calibrated camera."""
    if len(images)!=7:
        raise MeasureRefused('Sept images sont nécessaires pour contrôler le carré DJI fixe.')
    corners=[]
    for image in images:
        nominal=_anchor_camera(image,config)
        corners.append(find_square(image,config['square_pixels']))
    _check_square(np.median(corners,axis=0),config)
    return nominal


def register_fixed_batch(images,config):
    """Compensate a small stable image translation measured solely on the fiducial.

    Raw captures and calibration remain untouched. Rotation/zoom/deformation or motion
    during acquisition refuse the batch; this is not a new calibration or a coordinate offset.
    """
    if len(images)!=7:
        raise MeasureRefused('Sept images sont nécessaires pour recaler la DJI.')
    nominal=Camera.from_dict(config['camera'])
    anchor=config['anchor_id'];reference=np.asarray(config['anchor_pixels'],float)
    limits=dict(config.get('registration_limits_px',{}))
    for key,default,maximum in [('translation',6.,20.),('deformation',1.,4.),('variation',.75,3.)]:
        value=limits.get(key,default)
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not np.isfinite(value) or not 0<value<=maximum:
            raise MeasureRefused(f'Marge de recalage DJI invalide : {key}.')
        limits[key]=float(value)
    shifts=[];deformations=[]
    for image in images:
        if (image.shape[1],image.shape[0])!=(nominal.width,nominal.height):
            raise MeasureRefused('Résolution DJI modifiée depuis la préparation.')
        observed=detect_markers(image)
        if anchor not in observed:
            raise MeasureRefused(f'Repère ArUco {anchor} masqué : recalage DJI impossible.')
        delta=np.asarray(observed[anchor],float)-reference
        shift=np.median(delta,axis=0)
        shifts.append(shift)
        deformations.append(float(np.linalg.norm(delta-shift,axis=1).max()))
    shift=np.median(shifts,axis=0)
    magnitude=float(np.linalg.norm(shift))
    variation=float(np.linalg.norm(np.asarray(shifts)-shift,axis=1).max())
    deformation=max(deformations)
    if variation>limits['variation']:
        raise MeasureRefused(f"DJI instable pendant les images : variation de translation {variation:.2f} px (maximum {limits['variation']:g}).")
    if magnitude>limits['translation'] or deformation>limits['deformation']:
        raise MeasureRefused(f"Recalage DJI refusé : translation {magnitude:.2f} px (maximum {limits['translation']:g}), "
                             f"déformation {deformation:.2f} px (maximum {limits['deformation']:g}). Refaire la préparation à la position actuelle.")
    matrix=np.array([[1.,0.,-shift[0]],[0.,1.,-shift[1]]],np.float32)
    aligned=[cv2.warpAffine(image,matrix,(nominal.width,nominal.height),flags=cv2.INTER_LINEAR,
                            borderMode=cv2.BORDER_CONSTANT) for image in images]
    return aligned,{'translation_px':np.round(shift,3).tolist(),'magnitude_px':round(magnitude,3),
                    'variation_px':round(variation,3),'deformation_px':round(deformation,3),'limits_px':limits}
