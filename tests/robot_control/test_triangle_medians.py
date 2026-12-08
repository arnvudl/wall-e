"""Medians must be built on the metric top plane, not in perspective pixels."""
import numpy as np
import cv2
import pytest
from robot_control.target.triangle_scores import median_apex
from robot_control.twin.camera import Camera


def vertices(angle=0):
    height=np.sqrt(31**2-14**2)
    points=np.array([[0,2*height/3],[-14,-height/3],[14,-height/3]])
    a=np.radians(angle)
    return points@np.array([[np.cos(a),np.sin(a)],[-np.sin(a),np.cos(a)]])


@pytest.mark.parametrize('angle',range(0,360,15))
def test_farthest_vertex_from_intersection_of_medians(angle):
    points=vertices(angle)
    report=median_apex(points)
    assert report['accepted'] and report['chosen']==1
    assert np.allclose(report['centre_mat_mm'],points.mean(0))
    assert np.allclose(report['opposite_midpoints_mat_mm'],(np.roll(points,1,axis=0)+np.roll(points,-1,axis=0))/2)
    radii=[c['radius_mm'] for c in report['candidates']]
    assert radii[0]==pytest.approx(18.4390889)
    assert radii[1]==pytest.approx(np.sqrt(281))
    assert report['radius_gap_mm']==pytest.approx(radii[0]-radii[1])


def test_perspective_rectification_preserves_apex_even_when_pixel_distances_do_not():
    pixel_mistakes=0
    for angle in range(0,360,30):
        xy=vertices(angle)/1000+[.49,-.13]
        for offset in [[0,0,.26],[.25,.15,.26],[.4,0,.26]]:
            centre=np.array([.49,-.13,0])+offset
            forward=np.array([.49,-.13,.0135])-centre;forward/=np.linalg.norm(forward)
            right=np.cross(forward,[0.,0.,1.])
            right=np.array([1.,0.,0.]) if np.linalg.norm(right)<1e-8 else right/np.linalg.norm(right)
            down=np.cross(forward,right)
            rotation=np.stack([right,down,forward]);r=cv2.Rodrigues(rotation)[0].ravel()
            camera=Camera(700.,-.08,r,-rotation@centre,1920,1080)
            pixels=camera.project(np.c_[xy,np.full(3,.0135)])
            world=camera.backproject_to_plane(pixels,z=.0135)[:,:2]*1000
            report=median_apex(world)
            assert report['chosen']==1
            pixel_mistakes += np.argmax(np.linalg.norm(pixels-pixels.mean(0),axis=1))!=0
    assert pixel_mistakes>0
