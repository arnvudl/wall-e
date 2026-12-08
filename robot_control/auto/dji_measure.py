"""Experimental geometric top-face measurement for the fixed DJI comparator only.

Colour locates foreground, never chooses a shape. Bright top faces and dark side faces
belong to one component. Multiple components are kept, not merged to fit a request.
"""
from __future__ import annotations

import cv2
import numpy as np

from robot_control.link.camera_pose import Detection, contour_angle, _area_centre
from robot_control.target.conformity import PIECE_TOP_Z, contour_features


def _top_face(image, body):
    hsv=cv2.cvtColor(image,cv2.COLOR_BGR2HSV)
    green=(hsv[:,:,0]>42)&(hsv[:,:,0]<110)&(hsv[:,:,1]>60)
    if float(np.mean(green[body>0]))>.75:
        # Green foreground is already selected by saturation/contrast against a
        # grid-free background. A second brightness split would cut off star tips.
        return body
    lab=cv2.cvtColor(image,cv2.COLOR_BGR2LAB).astype(float)
    samples=lab[body>0]
    split=float(np.mean(np.percentile(samples[:,0],[10,90])))
    labels=(samples[:,0]>split).astype(int)
    if len(np.unique(labels))<2:
        return body
    # Deterministic two-colour clustering: the surface and its shaded side.
    for _ in range(20):
        centres=np.array([samples[labels==i].mean(0) for i in range(2)])
        updated=np.argmin(((samples[:,None,:]-centres)**2).sum(2),axis=1)
        if len(np.unique(updated))<2 or np.array_equal(updated,labels):
            break
        labels=updated
    bright=int(np.argmax(centres[:,0]))
    fraction=float(np.mean(labels==bright))
    if abs(centres[0,0]-centres[1,0])<12 or not .15<=fraction<=.9:
        return body
    face=np.zeros(body.shape,np.uint8)
    colour=np.median(samples[labels==bright],axis=0)
    face[body>0]=(np.linalg.norm(samples-colour,axis=1)<22).astype(np.uint8)
    face=cv2.morphologyEx(face,cv2.MORPH_OPEN,np.ones((2,2),np.uint8))
    return cv2.morphologyEx(face,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))


def _triangle(points_mm, apex_gap=.10):
    """Intersect robust side lines, then identify the isosceles apex without choosing a requested angle."""
    points=np.asarray(points_mm,np.float32).reshape(-1,2)
    outline=points.reshape(-1,1,2)
    rough=cv2.approxPolyDP(outline,.04*cv2.arcLength(outline,True),True).reshape(-1,2)
    if len(rough)!=3:
        _,enclosing=cv2.minEnclosingTriangle(outline)
        rough=enclosing.reshape(-1,2)
    lines=[]
    for a,b in zip(rough,np.roll(rough,-1,axis=0)):
        v=b-a;length=float(np.linalg.norm(v))
        if length<8:
            return None,None
        t=((points-a)@v)/(length*length)
        distance=np.abs((points[:,0]-a[0])*v[1]-(points[:,1]-a[1])*v[0])/length
        selected=points[(t>.15)&(t<.85)&(distance<max(1.5,.06*length))]
        if len(selected)<5:
            return None,None
        vx,vy,x,y=cv2.fitLine(selected,cv2.DIST_HUBER,0,.01,.01).ravel()
        lines.append((np.array([x,y]),np.array([vx,vy])))
    corners=[]
    for i in range(3):
        a,u=lines[i-1];b,v=lines[i]
        matrix=np.c_[u,-v]
        if abs(np.linalg.det(matrix))<.3:
            return None,None
        corners.append(a+np.linalg.solve(matrix,b-a)[0]*u)
    corners=np.asarray(corners,float)
    area=abs(cv2.contourArea(corners.astype(np.float32)))
    measured=abs(cv2.contourArea(points))
    if not .8<=area/max(measured,1e-6)<=1.5:
        return None,None
    sides=np.linalg.norm(corners-np.roll(corners,-1,axis=0),axis=1)
    wanted=np.array([31.,31.,28.])/30
    errors=[]
    for apex in range(3):
        reference=np.empty(3)
        reference[(apex-1)%3],reference[apex],reference[(apex+1)%3]=wanted
        errors.append(float(np.linalg.norm(sides/sides.mean()-reference)))
    best,second=np.argsort(errors)[:2]
    # Never modulo 120°. The caller may use the higher-resolution margin,
    # while the default remains the conservative low-resolution one.
    tip=None if errors[second]-errors[best]<apex_gap else corners[best]
    return corners,tip


def _round_shape(points,features):
    """Classify round contours in an ellipse-normalised frame; coordinates stay untouched."""
    points=np.asarray(points,np.float32).reshape(-1,2)
    if len(points)<5:
        return None,None,None
    centre,axes,angle=cv2.fitEllipse(points)
    if min(axes)<=0 or max(axes)/min(axes)>1.35:
        return None,None,None
    a=np.radians(angle)
    rotation=np.array([[np.cos(a),-np.sin(a)],[np.sin(a),np.cos(a)]])
    normalised=(points-centre)@rotation/np.asarray(axes)
    normalised_features=contour_features(normalised)
    hex_angle,strength=contour_angle('hexagon',normalised,[0,0])
    if normalised_features['corners']==6 and hex_angle is not None:
        # Normalisation is for recognition only: Pierre's angle stays in the metric mat frame.
        world_angle,world_strength=contour_angle('hexagon',points,[0,0])
        return 'hexagon',world_angle,world_strength
    # A single jagged contour pixel inflates a minimum enclosing circle. Use
    # the 95th-percentile radius, plus radial consistency; hexagons are tested first.
    radii=np.linalg.norm(normalised,axis=1)
    radius=float(np.percentile(radii,95))
    core=radii[radii<=radius]
    radial_cv=float(np.std(core)/max(np.mean(core),1e-9))
    robust_fill=abs(cv2.contourArea(normalised.astype(np.float32)))/(np.pi*max(radius,1e-9)**2)
    if robust_fill>.85 and radial_cv<.04:
        return 'circle',None,None
    return None,None,None


def detect_dji_pieces(picture_bgr, empty_rgb, camera, origin_mm):
    if picture_bgr.shape!=empty_rgb.shape:
        raise ValueError('Référence vide DJI incompatible avec la résolution courante.')
    origin=np.asarray(origin_mm,float)
    low,high=(origin-5)/1000,(origin+105)/1000
    square=np.array([[low[0],low[1]],[high[0],low[1]],[high[0],high[1]],[low[0],high[1]]])
    polygon=camera.project(np.c_[square,np.full(4,PIECE_TOP_Z)])
    # Crop computation, not the camera model: restore the pixel origin before backprojection.
    height,width=picture_bgr.shape[:2]
    x0,y0=np.maximum(np.floor(polygon.min(0)-8),0).astype(int)
    x1,y1=np.minimum(np.ceil(polygon.max(0)+8),[width,height]).astype(int)
    if x1<=x0 or y1<=y0:return []
    offset=np.array([x0,y0])
    picture_bgr=picture_bgr[y0:y1,x0:x1]
    empty_rgb=empty_rgb[y0:y1,x0:x1]
    rgb=cv2.cvtColor(picture_bgr,cv2.COLOR_BGR2RGB).astype(float)
    empty=empty_rgb.astype(float)
    hsv=cv2.cvtColor(picture_bgr,cv2.COLOR_BGR2HSV)
    empty_hsv=cv2.cvtColor(empty_rgb,cv2.COLOR_RGB2HSV)
    chroma=rgb/np.maximum(rgb.sum(2,keepdims=True),1)
    background=empty/np.maximum(empty.sum(2,keepdims=True),1)
    chroma_change=np.linalg.norm(chroma-background,axis=2)
    changed=chroma_change>.10
    warm=((hsv[:,:,0]<=42)|(hsv[:,:,0]>=168))&(hsv[:,:,1]>35)&(hsv[:,:,2]>45)
    background_v=cv2.medianBlur(empty_hsv[:,:,2],7)
    background_s=cv2.medianBlur(empty_hsv[:,:,1],7)
    green=(hsv[:,:,0]>42)&(hsv[:,:,0]<110)&(hsv[:,:,1]>60)&(hsv[:,:,1]>1.2*background_s)&(hsv[:,:,2]>.75*background_v)
    mask=((changed&warm)|((chroma_change>.07)&green)).astype(np.uint8)
    roi=np.zeros(mask.shape,np.uint8)
    cv2.fillPoly(roi,[np.round(polygon-offset).astype(np.int32)],1)
    mask &= roi
    mask=cv2.morphologyEx(mask,cv2.MORPH_OPEN,np.ones((3,3),np.uint8))
    mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
    contours,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
    result=[]
    for contour in contours:
        if cv2.contourArea(contour)<60:
            continue
        body=np.zeros(mask.shape,np.uint8)
        cv2.drawContours(body,[contour],-1,1,-1)
        face=_top_face(picture_bgr,body)
        faces,_=cv2.findContours(face,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
        if not faces:
            continue
        face_contour=max(faces,key=cv2.contourArea).reshape(-1,2)
        world=camera.backproject_to_plane(face_contour+offset,z=PIECE_TOP_Z)[:,:2]*1000
        centre=_area_centre(world)
        if centre is None:
            continue
        if not np.all(np.asarray(centre)>=origin-5) or not np.all(np.asarray(centre)<=origin+105):
            continue
        local=world-np.asarray(centre)
        area=abs(cv2.contourArea(local.astype(np.float32)))
        if not 120<=area<=1500:
            continue
        features=contour_features(local)
        shape,angle,strength=None,None,None
        if features['fill']<.62 and features['solidity']>.75:
            _,_,width,height=cv2.boundingRect(face_contour)
            # The old 0.10 margin was measured on ~20 px pieces. Quantisation
            # decreases with image size; keep a 0.05 floor against model bias.
            margin=max(.05,.10*min(1.,20/min(width,height)))
            corners,tip=_triangle(local,margin)
            if corners is not None:
                shape='triangle'
                centre=np.asarray(centre)+corners.mean(0)
                if tip is not None:
                    delta=tip-corners.mean(0)
                    angle=float((np.degrees(np.arctan2(delta[1],delta[0]))+180)%360-180)
        elif features['solidity']<.88:
            angle,strength=contour_angle('star',local,[0,0])
            if angle is not None:
                shape='star'
        else:
            shape,angle,strength=_round_shape(local,features)
        result.append(Detection(shape,tuple(float(v) for v in centre),angle,strength))
    return result
