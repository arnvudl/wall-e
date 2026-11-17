"""Erasing pieces from recorded pictures: empty cell, camera blocks, pieces seen from above and in the side views."""

import cv2
import numpy as np

from robot_control.target.masking import (
    Piece, camera_blocks, camera_shift, empty_cell, erase, piece_region, pieces_in_top_view)
from robot_control.twin.camera import Camera


def _mat(seed=0):
    rng = np.random.default_rng(seed)
    image = np.full((360, 640, 3), (70, 110, 90), np.uint8)
    for _ in range(60):                         # a textured mat, so that a move can be measured
        x, y = rng.integers(0, 600), rng.integers(0, 330)
        cv2.rectangle(image, (int(x), int(y)), (int(x) + 25, int(y) + 20), tuple(int(v) for v in rng.integers(40, 200, 3)), -1)
    return image


def _with_piece(image, centre, colour=(250, 140, 20), radius=12):
    out = image.copy()
    cv2.circle(out, centre, radius, colour, -1)
    return out


def test_a_moved_camera_starts_a_new_block_and_a_moved_piece_does_not():
    mat = _mat()
    moved = np.roll(mat, 6, axis=1)
    frames = [_with_piece(mat, (100, 100)), _with_piece(mat, (300, 200)), _with_piece(moved, (200, 150)), _with_piece(moved, (420, 90))]
    assert camera_shift(mat, moved) > 5
    assert camera_blocks(frames) == [0, 0, 1, 1]


def test_the_empty_cell_is_what_stays_when_the_pieces_go_elsewhere():
    mat = _mat()
    empty = empty_cell([_with_piece(mat, (100 + 60 * k, 100 + 20 * k)) for k in range(5)])
    assert np.abs(empty.astype(int) - mat.astype(int)).max() == 0


def test_the_pieces_are_found_from_above():
    mat = _mat()
    top = Camera(f=640.0, k1=0.0, rvec=np.array([np.pi, 0, 0]), tvec=np.array([0.0, 0.0, 0.8]))
    frame = _with_piece(_with_piece(mat, (200, 120)), (450, 250), colour=(230, 220, 40))
    pieces = pieces_in_top_view(frame, mat, top, bounds=None)
    assert pieces_in_top_view(frame, mat, top, bounds=((5, 6), (5, 6))) == []   # off the mat: not a piece
    assert len(pieces) == 2
    centres = sorted(tuple(np.round(p.outline_px.mean(0))) for p in pieces)
    assert np.allclose(centres, [(200, 120), (450, 250)], atol=2)


def test_a_piece_seen_from_above_lands_where_the_other_camera_sees_that_spot():
    top = Camera(f=640.0, k1=0.0, rvec=np.array([np.pi, 0, 0]), tvec=np.array([0.0, 0.0, 0.8]))
    side = Camera(f=600.0, k1=0.0, rvec=np.array([2.2, 0.0, 0.0]), tvec=np.array([0.0, -0.1, 0.6]))
    centre = np.array([0.05, -0.02])
    angles = np.linspace(0, 2 * np.pi, 24, endpoint=False)
    outline_world = np.c_[centre[0] + 0.015 * np.cos(angles), centre[1] + 0.015 * np.sin(angles), np.full(24, 0.0135)]
    piece = Piece(top.project(outline_world), centre)
    region = piece_region(piece, top, side, (360, 640), margin=0)
    u, v = np.round(side.project(np.array([[*centre, 0.007]]))[0]).astype(int)
    assert region[v, u]
    assert 200 < region.sum() < 5000


def test_erasing_keeps_whatever_passes_over_the_piece():
    empty = _mat()
    first = _with_piece(empty, (300, 180))
    later = first.copy()
    later[170:190, 300:320] = (255, 255, 255)        # the white arm over half of the piece
    region = np.zeros((360, 640), bool)
    region[160:200, 280:320] = True
    out = erase(later, region, first, empty)
    assert np.array_equal(out[170:190, 300:320], later[170:190, 300:320])      # the arm stays
    assert np.array_equal(out[180:190, 290:299], empty[180:190, 290:299])      # the piece is gone
    assert np.array_equal(out[:150], later[:150])                              # nothing else changes


def test_what_lies_along_the_arm_is_not_a_piece():
    from robot_control.target.masking import away_from_arm

    pieces = [Piece(np.zeros((3, 2)), np.array(xy)) for xy in ([0.067, -0.161], [0.271, -0.149], [0.291, -0.055])]
    kept = away_from_arm(pieces, base_xy=[0.27, 0.035], tip_xy=[0.26, -0.17])
    assert [p.centre_m.tolist() for p in kept] == [[0.067, -0.161]]


def test_the_side_view_takes_the_piece_s_real_outline_near_where_it_is_projected():
    from robot_control.target.masking import refine_region

    empty = _mat()
    frame = _with_piece(_with_piece(empty, (300, 200), radius=15), (500, 100), radius=15)
    projected = np.zeros((360, 640), bool)
    projected[195:205, 285:300] = True              # the calibration is a few pixels off and too small
    region = refine_region(projected, frame, empty)
    assert region[200, 312] and region[188, 300]    # the whole real piece
    assert not region[100, 500]                     # not the other piece


def test_the_target_is_the_piece_that_is_gone_at_the_end():
    from robot_control.target.masking import gone_at_the_end

    mat = _mat()
    top = Camera(f=640.0, k1=0.0, rvec=np.array([np.pi, 0, 0]), tvec=np.array([0.0, 0.0, 0.8]))
    first = _with_piece(_with_piece(mat, (200, 120)), (450, 250), colour=(230, 220, 40))
    last = _with_piece(mat, (450, 250), colour=(230, 220, 40))          # the piece at (200, 120) was taken
    pieces = pieces_in_top_view(first, mat, top, bounds=None)
    taken = gone_at_the_end(pieces, last, mat)
    assert len(taken) == 1 and np.allclose(taken[0].outline_px.mean(0), (200, 120), atol=2)


def test_only_pieces_far_from_the_target_and_still_there_are_erased():
    from robot_control.target.masking import erasable, gone_at_the_end

    mat = _mat(3)
    top = Camera(f=640.0, k1=0.0, rvec=np.array([np.pi, 0, 0]), tvec=np.array([0.0, 0.0, 0.8]))
    first = _with_piece(mat, (200, 120))                                    # the target
    first = _with_piece(first, (450, 250), colour=(230, 220, 40))          # far: erasable
    first = _with_piece(first, (300, 300), colour=(200, 30, 40))           # far, but pushed away during the episode
    last = _with_piece(_with_piece(mat, (450, 250), colour=(230, 220, 40)), (340, 310), colour=(200, 30, 40))
    pieces = pieces_in_top_view(first, mat, top, bounds=None)
    taken = gone_at_the_end(pieces, last, mat)
    erased = erasable(pieces, taken, last, mat)
    assert [tuple(np.round(p.outline_px.mean(0))) for p in erased] == [(450.0, 250.0)]
    assert erasable(pieces, [], last, mat) == []                            # target unknown: erase nothing


def test_a_piece_glued_to_the_target_is_kept():
    from robot_control.target.masking import erasable, gone_at_the_end

    mat = _mat(4)
    top = Camera(f=640.0, k1=0.0, rvec=np.array([np.pi, 0, 0]), tvec=np.array([0.0, 0.0, 0.8]))
    first = _with_piece(_with_piece(mat, (200, 120)), (229, 120), colour=(230, 220, 40), radius=12)  # 5 px apart
    first = _with_piece(first, (450, 250), colour=(200, 30, 40))
    last = _with_piece(_with_piece(mat, (229, 120), colour=(230, 220, 40), radius=12), (450, 250), colour=(200, 30, 40))
    pieces = pieces_in_top_view(first, mat, top, bounds=None)
    erased = erasable(pieces, gone_at_the_end(pieces, last, mat), last, mat)
    assert [tuple(np.round(p.outline_px.mean(0))) for p in erased] == [(450.0, 250.0)]


def test_erasing_inside_the_bounding_box_gives_exactly_the_same_pixels():
    from robot_control.target.masking import bounding_box, erase, erase_in_box

    rng = np.random.default_rng(1)
    first = rng.integers(0, 255, (60, 80, 3), dtype=np.uint8)
    empty = rng.integers(0, 255, (60, 80, 3), dtype=np.uint8)
    frame = first.copy()
    frame[20:30, 40:50] = 7                                       # something that moved inside the region
    for rows, columns in [((10, 25), (30, 55)), ((0, 60), (0, 80))]:          # a small region, then the whole picture
        region = np.zeros((60, 80), bool)
        region[rows[0]:rows[1], columns[0]:columns[1]] = True
        region[50:55, 5:9] = True                                  # and a second, separate one
        box = bounding_box(region)
        assert np.array_equal(erase(frame, region, first, empty), erase_in_box(frame, region, first, empty, box))
    assert bounding_box(np.zeros((5, 5), bool)) is None


def test_the_live_scene_erases_with_a_box_for_small_regions_and_the_usual_way_for_large_ones():
    from robot_control.target.live_scene import LiveScene
    from robot_control.target.masking import erase

    rng = np.random.default_rng(2)
    first = rng.integers(0, 255, (60, 80, 3), dtype=np.uint8)
    empty = rng.integers(0, 255, (60, 80, 3), dtype=np.uint8)
    small, large = np.zeros((60, 80), bool), np.ones((60, 80), bool)
    small[10:20, 10:20] = True
    scene = LiveScene(np.zeros(2), np.zeros(4), {"dessus": small, "pc": large}, {"dessus": first, "pc": first}, {"dessus": empty, "pc": empty}, 3, 2)
    assert "dessus" in scene.boxes and "pc" not in scene.boxes
    for view, region in (("dessus", small), ("pc", large)):
        assert np.array_equal(scene.erase(view, first), erase(first, region, first, empty))
