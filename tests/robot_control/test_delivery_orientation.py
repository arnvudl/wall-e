"""Receiver coordinates and directed/symmetric piece orientations, without hardware."""
from types import SimpleNamespace
import numpy as np
import pytest
from robot_control.auto.delivery import delivery_measurement

SCENE={'zones':{'exchange':{'x':[.4,.5],'y':[-.2,-.1]}}}


@pytest.mark.parametrize('vector,angle',[((.018,0),0),((0,.018),90),((-.018,0),-180),((0,-.018),-90)])
def test_main_apex_has_a_directed_angle_and_local_coordinates(vector,angle):
    centre=np.array([.425,-.125])
    p=SimpleNamespace(shape='triangle',colour='rouge',conform=True,centre_m=tuple(centre),tip_xy=tuple(centre+vector))
    event=delivery_measurement([p],'case_1_1','triangle',SCENE)
    assert event['exchange_frame_id']=='exchange_bottom_left'
    assert event['exchange_pose']=={'x_mm':25.,'y_mm':75.,'angle_deg':angle}
    assert event['orientation_valid'] and event['orientation_period_deg']==360
    assert event['yaw_deg']==angle
    np.testing.assert_allclose(list(event['exchange_apex_mm'].values()),(centre+vector-[.4,-.2])*1000)


def test_unknown_apex_does_not_reuse_the_modulo_120_grasp_angle():
    p=SimpleNamespace(shape='triangle',colour='rouge',conform=True,centre_m=(.425,-.125),tip_xy=None,orientation_deg=42.)
    event=delivery_measurement([p],'case_1_1','triangle',SCENE)
    assert event['measurement_valid']
    assert event['yaw_deg'] is None and not event['orientation_valid']
    assert event['exchange_apex_mm'] is None


@pytest.mark.parametrize('shape,n,angle,period',[('hexagon',6,17.,60),('star',10,21.,72)])
def test_symmetric_shapes_export_equivalent_orientations(shape,n,angle,period):
    from robot_control.auto.delivery import piece_orientation
    a=np.radians(np.arange(n)*360/n+angle)
    radius=np.full(n,.014)
    if shape=='star':radius[1::2]*=.4
    contour=np.c_[np.cos(a)*radius,np.sin(a)*radius]
    event=piece_orientation(SimpleNamespace(shape=shape),np.zeros(2),contour)
    assert event['orientation_valid']
    assert event['yaw_deg']==pytest.approx(angle,abs=.1)
    assert event['orientation_period_deg']==period


def test_a_failed_measurement_never_exports_a_pose_or_angle():
    event=delivery_measurement([],'case_1_1','triangle',SCENE)
    assert event['exchange_pose'] is None
    assert event['yaw_deg'] is None and not event['orientation_valid']
