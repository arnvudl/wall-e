"""Normalize pale green pixels ONLY to localize an already validated, deposited star.

This changes colour evidence. Never use it to classify conformity, select feed pieces or prepare model images.
The protocol service supplies the post-delivery guard. Inputs are never changed in place.
"""

import cv2
import numpy as np


def normalize_validated_star(picture_bgr):
    hsv=cv2.cvtColor(picture_bgr,cv2.COLOR_BGR2HSV)
    h,s,v=cv2.split(hsv)
    mask=(h>=65)&(h<=110)&(s>=15)&(v>=140)
    fixed=hsv.copy()
    fixed[:,:,0][mask]=82
    fixed[:,:,1][mask]=np.maximum(s[mask],180)
    fixed[:,:,2][mask]=np.minimum(v[mask],170)
    corrected=cv2.cvtColor(fixed,cv2.COLOR_HSV2BGR)
    result=picture_bgr.copy()
    result[mask]=corrected[mask]
    return result
