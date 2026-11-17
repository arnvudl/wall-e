import numpy as np

from robot_control.target.grasp_roll import ALPHA0_DEG, azimuth_deg, roll_base, roll_candidates, snap_roll


def test_the_candidates_are_120_degrees_apart_inside_the_range_the_demonstrations_used():
    assert roll_candidates(100.0) == [100.0]
    assert roll_candidates(40.0) == [40.0, 160.0]
    assert roll_candidates(-80.0) == [40.0, 160.0]                 # the same family, brought into the range
    assert all(20.0 <= c <= 180.0 for base in range(-360, 360, 7) for c in roll_candidates(float(base)))


def test_the_roll_follows_the_triangle_and_the_piece_direction():
    assert np.isclose(roll_base(50.0, 10.0), 50.0 - 10.0 - ALPHA0_DEG)
    assert np.isclose(azimuth_deg((0.2, 0.1), (0.1, 0.1)), 0.0) and np.isclose(azimuth_deg((0.1, 0.2), (0.1, 0.1)), 90.0)


def test_snapping_goes_to_the_nearest_candidate_a_little_at_a_time():
    candidates = [40.0, 160.0]
    assert snap_roll(asked=120.0, previous=100.0, candidates=candidates) == 102.5        # nearest is 160: 2.5 degrees towards it
    assert snap_roll(asked=60.0, previous=100.0, candidates=candidates) == 97.5          # nearest is 40
    assert snap_roll(asked=160.0, previous=159.0, candidates=candidates) == 160.0        # arrives, never overshoots
    assert snap_roll(asked=77.0, previous=70.0, candidates=[]) == 77.0                   # nothing to reach: the model's order
