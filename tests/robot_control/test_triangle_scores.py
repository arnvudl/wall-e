"""Ambiguous median lengths must not invent a main apex."""
import numpy as np
from robot_control.target.triangle_scores import median_apex


def test_equilateral_and_degenerate_do_not_invent_an_apex():
    equal=np.array([[0,17.320508],[-15,-8.660254],[15,-8.660254]])
    result=median_apex(equal,.5)
    assert result['chosen'] is None and not result['accepted']
    assert result['radius_gap_mm']<.01
    for points in [np.zeros((3,2)),np.array([[0,0],[1,0],[2,0]]),np.full((3,2),np.nan)]:
        assert not median_apex(points)['accepted']


def test_vertex_order_does_not_change_physical_apex():
    height=np.sqrt(31**2-14**2)
    points=np.array([[0,2*height/3],[-14,-height/3],[14,-height/3]])
    for order in [[2,0,1],[1,0,2],[2,1,0]]:
        result=median_apex(points[order],.5)
        assert result['chosen']==order.index(0)+1
