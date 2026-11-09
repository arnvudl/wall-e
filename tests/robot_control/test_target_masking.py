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
    pieces = pieces_in_top_view(frame, mat, top)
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
