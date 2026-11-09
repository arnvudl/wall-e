"""Planning the erasing of an episode: the target and what touches it stay, far pieces go, in every view."""

import numpy as np

from robot_control.rerun_view.episode import EpisodeData
from robot_control.target.masked_dataset import plan_episode
from robot_control.twin.camera import Camera
from tests.robot_control.test_target_masking import _mat, _with_piece

# Looking straight down from 0.8 m: the mat (twin frame) covers pixels u 288-640, v 146-360.
TOP = Camera(f=640.0, k1=0.0, rvec=np.array([np.pi, 0, 0]), tvec=np.array([0.0, 0.0, 0.8]))


def test_far_pieces_are_planned_for_erasing_and_the_target_is_guarded():
    empty = _mat(7)
    first = _with_piece(_with_piece(empty, (350, 200)), (550, 300), colour=(230, 220, 40))
    last = _with_piece(empty, (550, 300), colour=(230, 220, 40))              # the piece at (350, 200) was taken
    data = EpisodeData("X", 0, 30.0, "Pick", np.zeros((2, 6)), np.zeros((2, 6)), np.zeros(2), {"dessus": None})
    regions, report = plan_episode(data, {"dessus": first}, {"dessus": last}, {"dessus": empty}, {"dessus": TOP},
                                   base_xy=[5.0, 5.0], tip_xy=[5.0, 5.1])
    assert report.target_found and report.pieces == 2 and report.erased == 1
    assert regions["dessus"][300, 550] and not regions["dessus"][200, 350]


def test_nothing_is_erased_when_the_target_is_not_found():
    empty = _mat(8)
    first = _with_piece(_with_piece(empty, (350, 200)), (550, 300), colour=(230, 220, 40))
    data = EpisodeData("X", 0, 30.0, "Pick", np.zeros((2, 6)), np.zeros((2, 6)), np.zeros(2), {"dessus": None})
    regions, report = plan_episode(data, {"dessus": first}, {"dessus": first}, {"dessus": empty}, {"dessus": TOP},
                                   base_xy=[5.0, 5.0], tip_xy=[5.0, 5.1])
    assert not report.target_found and not regions["dessus"].any()
