"""Per-corner evidence is a heuristic score, never a calibrated probability."""
import numpy as np
import pytest
from robot_control.target.triangle_scores import score_triangle


def triangle(angle=0):
    height=np.sqrt(31**2-14**2)
    points=np.array([[0,2*height/3],[-14,-height/3],[14,-height/3]])
    a=np.radians(angle);return points@np.array([[np.cos(a),np.sin(a)],[-np.sin(a),np.cos(a)]])


@pytest.mark.parametrize('angle',range(0,360,15))
def test_isosceles_apex_scores_highest_at_every_rotation(angle):
    result=score_triangle(triangle(angle),.05)
    assert result['chosen']==1 and result['accepted']
    assert abs(sum(c['score'] for c in result['candidates'])-100)<.02
    assert result['candidates'][0]['radius_mm']>result['candidates'][1]['radius_mm']
    assert result['candidates'][0]['score']>90
    assert abs((result['candidates'][0]['angle_deg']-(90+angle)+180)%360-180)<.01


def test_equilateral_and_degenerate_do_not_invent_an_apex():
    equal=np.array([[0,17.320508],[-15,-8.660254],[15,-8.660254]])
    result=score_triangle(equal,.05)
    assert result['chosen'] is None and not result['accepted']
    assert max(c['score'] for c in result['candidates'])<34
    assert not score_triangle(np.zeros((3,2)),.05)['accepted']


def test_vertex_order_does_not_change_physical_apex():
    points=triangle(42)
    for order in [[2,0,1],[1,0,2],[2,1,0]]:
        result=score_triangle(points[order],.05)
        assert result['chosen']==order.index(0)+1
