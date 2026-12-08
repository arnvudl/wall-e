"""Triangle medians and distances on the perspective-corrected top-face plane."""
from __future__ import annotations

import numpy as np


def median_apex(corners_mm, min_radius_gap_mm=1.):
    """Intersect medians in the rectified metric plane, then select the farthest vertex.

    This is the main apex for our acute isosceles piece (31/31 mm, base 28 mm).
    It is not a universal rule for every possible isosceles triangle.
    """
    corners=np.asarray(corners_mm,float)
    refused={'accepted':False,'chosen':None,'candidates':[],
             'reason':'géométrie du triangle inexploitable','method':'medians_metric_plane'}
    if corners.shape!=(3,2) or not np.isfinite(corners).all():return refused
    sides=np.linalg.norm(corners-np.roll(corners,-1,axis=0),axis=1)
    cross=np.linalg.det(np.stack([corners[1]-corners[0],corners[2]-corners[0]]))
    if sides.min()<1e-6 or abs(cross)<1e-6*sides.max()**2:return refused
    midpoints=(np.roll(corners,1,axis=0)+np.roll(corners,-1,axis=0))/2
    # A centroid lies one third of the way from the opposite midpoint to its vertex.
    intersections=midpoints+(corners-midpoints)/3
    centre=intersections.mean(0)
    vectors=corners-centre
    radii=np.linalg.norm(vectors,axis=1)
    best,second=np.argsort(radii)[-2:][::-1]
    gap=float(radii[best]-radii[second])
    accepted=gap>=min_radius_gap_mm
    candidates=[{'id':i+1,'corner_mat_mm':corners[i].tolist(),
                 'angle_deg':float((np.degrees(np.arctan2(vectors[i,1],vectors[i,0]))+180)%360-180),
                 'radius_mm':float(radii[i])} for i in range(3)]
    return {'accepted':bool(accepted),'chosen':int(best+1) if accepted else None,
            'candidates':candidates,'centre_mat_mm':centre.tolist(),
            'opposite_midpoints_mat_mm':midpoints.tolist(),
            'median_lengths_mm':np.linalg.norm(corners-midpoints,axis=1).tolist(),
            'radius_gap_mm':gap,'min_radius_gap_mm':float(min_radius_gap_mm),
            'method':'medians_metric_plane',
            'reason':'sommet le plus éloigné du centre des médianes' if accepted else
                     f'sommets trop proches : écart {gap:.2f} mm, minimum {min_radius_gap_mm:.2f} mm'}


def save_overlay(image_bgr,camera,report,folder):
    """One numbered evidence crop; the IDs belong to this particular frame only."""
    from pathlib import Path
    import cv2
    points=np.array([c['corner_mat_mm'] for c in report['candidates']])/1000
    pixels=camera.project(np.c_[points,np.full(3,.0135)])
    height,width=image_bgr.shape[:2]
    lo=np.maximum(np.floor(pixels.min(0)-45).astype(int),0)
    hi=np.minimum(np.ceil(pixels.max(0)+45).astype(int),[width,height])
    if np.any(hi<=lo):return None
    crop=image_bgr[lo[1]:hi[1],lo[0]:hi[0]].copy()
    scale=max(1.,400/max(crop.shape[:2]));crop=cv2.resize(crop,None,fx=scale,fy=scale)
    p=(pixels-lo)*scale
    midpoint_world=np.asarray(report['opposite_midpoints_mat_mm'])/1000
    midpoint_pixels=camera.project(np.c_[midpoint_world,np.full(3,.0135)])
    midpoint_pixels=(midpoint_pixels-lo)*scale
    centre_world=np.asarray(report['centre_mat_mm'])/1000
    centre_pixel=camera.project(np.array([[*centre_world,.0135]]))[0]
    centre=tuple(np.round((centre_pixel-lo)*scale).astype(int))
    for point,midpoint in zip(p,midpoint_pixels):
        cv2.line(crop,tuple(np.round(point).astype(int)),tuple(np.round(midpoint).astype(int)),(255,200,0),1)
    cv2.drawMarker(crop,centre,(255,255,255),cv2.MARKER_CROSS,12,2)
    for candidate,point in zip(report['candidates'],p):
        xy=tuple(np.round(point).astype(int));selected=candidate['id']==report['chosen']
        colour=(0,255,255) if selected else (255,255,255)
        cv2.circle(crop,xy,5,colour,2)
        text=f"S{candidate['id']} {candidate['radius_mm']:.2f} mm"
        origin=(max(2,min(xy[0]-40,crop.shape[1]-125)),max(20,xy[1]-12))
        cv2.putText(crop,text,origin,cv2.FONT_HERSHEY_SIMPLEX,.5,(0,0,0),4)
        cv2.putText(crop,text,origin,cv2.FONT_HERSHEY_SIMPLEX,.5,colour,1)
    if report['chosen'] is not None:
        tip=tuple(np.round(p[report['chosen']-1]).astype(int))
        cv2.arrowedLine(crop,centre,tip,(0,255,255),2,tipLength=.2)
    crop=cv2.copyMakeBorder(crop,28,0,0,0,cv2.BORDER_CONSTANT,value=(30,30,30))
    cv2.putText(crop,'Medianes : distances dans le plan reel',(5,18),cv2.FONT_HERSHEY_SIMPLEX,.43,(255,255,255),1)
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    path=folder/'triangle-pointes.png'
    if not cv2.imwrite(str(path),crop):return None
    return str(path.resolve())
