"""Auditable isosceles-apex scores in metric coordinates; no calibrated probabilities."""
from __future__ import annotations

import numpy as np


def score_triangle(corners_mm, min_side_gap=.10):
    corners=np.asarray(corners_mm,float)
    refused={'accepted':False,'chosen':None,'candidates':[],
             'reason':'géométrie du triangle inexploitable','score_kind':'heuristic_not_probability'}
    if corners.shape!=(3,2) or not np.isfinite(corners).all():return refused
    sides=np.linalg.norm(corners-np.roll(corners,-1,axis=0),axis=1)
    if sides.min()<1e-6:return refused
    centre=corners.mean(0);vectors=corners-centre
    radii=np.linalg.norm(vectors,axis=1)
    height=np.sqrt(31.**2-14.**2)
    expected_radii=np.array([2*height/3,np.sqrt(14**2+(height/3)**2),np.sqrt(14**2+(height/3)**2)])
    errors=[];costs=[];candidates=[]
    for i in range(3):
        expected=np.empty(3)
        expected[(i-1)%3],expected[i],expected[(i+1)%3]=np.array([31.,31.,28.])/30
        error=float(np.linalg.norm(sides/sides.mean()-expected));errors.append(error)
        expected_r=np.roll(expected_radii,i)
        radial=float(np.linalg.norm(radii/radii.mean()-expected_r/expected_r.mean()))
        adjacent=abs(sides[(i-1)%3]-sides[i])/sides.mean()
        base_penalty=max(0.,sides[(i+1)%3]-min(sides[(i-1)%3],sides[i]))/sides.mean()
        # Correlated cues are combined once, not multiplied as independent probabilities.
        costs.append(.60*error**2+.25*radial**2+.15*(adjacent**2+base_penalty**2))
        candidates.append({'id':i+1,'corner_mat_mm':corners[i].tolist(),
            'angle_deg':float((np.degrees(np.arctan2(vectors[i,1],vectors[i,0]))+180)%360-180),
            'radius_mm':float(radii[i]),'adjacent_mm':[float(sides[(i-1)%3]),float(sides[i])],
            'base_mm':float(sides[(i+1)%3]),'side_error':error,'radius_error':radial})
    weights=np.exp(-(np.array(costs)-min(costs))/.0025);weights=100*weights/weights.sum()
    best,second=np.argsort(costs)[:2];geometric=np.argsort(errors)
    accepted=(best==geometric[0] and errors[geometric[1]]-errors[geometric[0]]>=min_side_gap
              and weights[best]-weights[second]>=15 and errors[best]<=.18)
    for candidate,score in zip(candidates,weights):candidate['score']=round(float(score),2)
    return {'accepted':bool(accepted),'chosen':int(best+1) if accepted else None,
            'candidates':candidates,'centre_mat_mm':centre.tolist(),
            'side_gap':float(errors[geometric[1]]-errors[geometric[0]]),
            'score_gap':float(weights[best]-weights[second]),'min_side_gap':float(min_side_gap),
            'score_kind':'heuristic_not_probability',
            'reason':'pointe principale distinguée' if accepted else 'sommets ambigus ou critères géométriques discordants'}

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
    for candidate,point in zip(report['candidates'],p):
        xy=tuple(np.round(point).astype(int));selected=candidate['id']==report['chosen']
        colour=(0,255,255) if selected else (255,255,255)
        cv2.circle(crop,xy,5,colour,2)
        text=f"S{candidate['id']} {candidate['score']:.2f}/100"
        origin=(max(2,min(xy[0]-40,crop.shape[1]-125)),max(20,xy[1]-12))
        cv2.putText(crop,text,origin,cv2.FONT_HERSHEY_SIMPLEX,.5,(0,0,0),4)
        cv2.putText(crop,text,origin,cv2.FONT_HERSHEY_SIMPLEX,.5,colour,1)
    if report['chosen'] is not None:
        centre=tuple(np.round(p.mean(0)).astype(int));tip=tuple(np.round(p[report['chosen']-1]).astype(int))
        cv2.arrowedLine(crop,centre,tip,(0,255,255),2,tipLength=.2)
    crop=cv2.copyMakeBorder(crop,28,0,0,0,cv2.BORDER_CONSTANT,value=(30,30,30))
    cv2.putText(crop,'Scores geometriques - pas probabilites',(5,18),cv2.FONT_HERSHEY_SIMPLEX,.43,(255,255,255),1)
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    path=folder/'triangle-pointes.png'
    if not cv2.imwrite(str(path),crop):return None
    return str(path.resolve())
