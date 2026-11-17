"""Which pieces are conform, on synthetic pictures (a flat green mat, a camera looking straight down from 0.8 m)."""

import cv2
import numpy as np

from robot_control.target.conformity import (
    REFERENCE_AREA_MM2, analyse, colour_family, geometry_class, judge, split_by_hue)
from robot_control.twin.camera import Camera

TOP = Camera(f=640.0, k1=0.0, rvec=np.array([np.pi, 0, 0]), tvec=np.array([0.0, 0.0, 0.8]))   # 1 px = 1.25 mm
ROUND = {"solidity": 0.94, "fill": 0.81}
STAR = {"solidity": 0.70, "fill": 0.50}
TRIANGLE = {"solidity": 0.86, "fill": 0.49}


def mat():
    image = np.full((360, 640, 3), (92, 116, 106), np.uint8)
    image[::10] = (120, 150, 120)                                   # grid lines
    return image


def with_discs(*discs):
    image = mat()
    for (u, v), radius, colour in discs:
        cv2.circle(image, (u, v), radius, colour, -1)
    return image


def test_the_four_colours_and_the_others_are_told_apart():
    assert colour_family(14, 200) == "orange" and colour_family(28, 200) == "jaune"
    assert colour_family(82, 200) == "vert" and colour_family(178, 200) == "rouge" and colour_family(2, 200) == "rouge"
    assert colour_family(120, 200) == "inconnue"            # blue
    assert colour_family(28, 30) == "inconnue"              # a pale yellow is not the piece's yellow


def test_the_outline_tells_round_triangle_and_star_apart():
    assert geometry_class(ROUND) == "round" and geometry_class(TRIANGLE) == "triangle" and geometry_class(STAR) == "star"


def test_colour_shape_and_size_must_agree():
    assert judge("jaune", REFERENCE_AREA_MM2["hexagon"] * 1.05, ROUND) == ("hexagon", [])
    assert judge("jaune", REFERENCE_AREA_MM2["hexagon"] * 1.6, ROUND) == ("hexagon", ["taille"])
    assert judge("vert", REFERENCE_AREA_MM2["star"], ROUND) == ("star", ["forme"])           # a round green piece is no star
    assert judge("rouge", REFERENCE_AREA_MM2["triangle"] * 0.6, TRIANGLE) == ("triangle", ["taille"])
    assert judge("inconnue", 400.0, ROUND) == (None, ["couleur"])


def test_a_conform_piece_is_seen_where_it_lies_and_judged_conform():
    empty = mat()
    image = with_discs(((400, 300), 10, (255, 140, 20)))           # an orange disc of about 527 mm2 at (0.10, -0.15)
    pieces = analyse(image, empty, TOP)
    assert len(pieces) == 1
    piece = pieces[0]
    assert piece.colour == "orange" and piece.shape == "circle" and piece.conform
    assert np.allclose(piece.centre_m, (0.10, -0.15), atol=0.004)
    assert 0.8 < piece.size_ratio < 1.2 and piece.task == "Pick the orange circle"


def test_a_piece_that_is_too_big_or_of_another_colour_goes_to_the_trash():
    empty = mat()
    big = analyse(with_discs(((400, 300), 16, (255, 140, 20))), empty, TOP)[0]
    assert not big.conform and big.reasons == ["taille"] and big.task == "Trash the defective piece"
    blue = analyse(with_discs(((400, 300), 10, (30, 60, 220))), empty, TOP)[0]
    assert not blue.conform and "couleur" in blue.reasons and blue.shape is None


def test_pieces_are_numbered_from_left_to_right_and_things_outside_the_feed_zone_are_ignored():
    empty = mat()
    image = with_discs(((480, 250), 10, (255, 220, 40)), ((380, 300), 10, (255, 140, 20)), ((600, 300), 10, (255, 140, 20)))
    pieces = analyse(image, empty, TOP)
    assert [(p.number, p.colour) for p in pieces] == [(1, "orange"), (2, "jaune")]   # the one at x = 0.35 m is out of the zone


def test_two_touching_pieces_of_different_colours_stay_two_pieces():
    image = with_discs(((390, 300), 10, (255, 140, 20)), ((408, 300), 10, (40, 150, 125)))
    mask = np.zeros(image.shape[:2], np.uint8)
    cv2.circle(mask, (390, 300), 10, 1, -1)
    cv2.circle(mask, (408, 300), 10, 1, -1)
    contour = max(cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea).reshape(-1, 2).astype(float)
    assert len(split_by_hue(image, contour)) == 2
    assert len(split_by_hue(with_discs(((390, 300), 10, (255, 140, 20))), contour[:20])) == 1     # a single colour stays one


def test_a_winding_red_cable_is_not_a_piece():
    empty = mat()
    image = mat()
    points = np.array([[200 + 14 * i, 150 + (22 if i % 2 else -22)] for i in range(12)], np.int32)
    cv2.polylines(image, [points], False, (220, 40, 40), 9)        # a thick saturated red zigzag
    assert analyse(image, empty, TOP) == []


def test_stars_are_left_on_the_mat_unless_asked():
    empty = mat()
    image = with_discs(((400, 300), 10, (30, 200, 160)))            # a green piece: the colour of the star
    assert analyse(image, empty, TOP) == []
    assert len(analyse(image, empty, TOP, ignore_shapes=frozenset())) == 1


def test_shape_filters_refuse_only_clear_wrong_outlines():
    from robot_control.target.conformity import judge

    circle, hexagon = {"solidity": .97, "fill": .90, "corners": 7}, {"solidity": .95, "fill": .82, "corners": 7}
    assert judge("orange", 527, circle)[1] == [] and judge("jaune", 458, hexagon)[1] == []
    assert "forme" in judge("orange", 527, hexagon)[1]           # an orange piece shaped like a hexagon
    assert "forme" in judge("jaune", 458, circle)[1]             # a yellow piece shaped like a circle
    between = {"solidity": .96, "fill": .845, "corners": 7}
    assert judge("orange", 527, between)[1] == [] and judge("jaune", 458, between)[1] == []     # ambiguous: accepted
    triangle = {"solidity": .95, "fill": .51, "corners": 3}
    assert judge("rouge", 322, triangle)[1] == []
    assert "forme" in judge("rouge", 322, {**triangle, "corners": 6})[1]


def test_the_triangle_tip_is_the_corner_nearest_to_the_arm():
    import cv2

    from robot_control.target.conformity import triangle_tip

    points = np.array([[300, 100], [360, 100], [330, 150]], np.float32)           # a triangle drawn in the picture
    outline = np.array([p + (t * (q - p)) for p, q in zip(points, np.roll(points, -1, axis=0)) for t in np.linspace(0, 1, 20, endpoint=False)])
    tip = triangle_tip(outline, TOP, base_xy=(0.0, 0.0))
    corners = TOP.backproject_to_plane(points, z=0.0135)[:, :2]
    nearest = corners[np.argmin(np.linalg.norm(corners, axis=1))]
    assert np.allclose(tip, nearest, atol=0.004)
    assert triangle_tip(np.array([[0, 0], [10, 0], [10, 10], [0, 10]], float), TOP) is None      # a square is not a triangle


def test_a_dark_or_pale_green_blob_on_the_mat_is_a_shadow_not_a_star_but_a_bright_green_piece_stays():
    empty = mat()
    # a green star-like blob (a disc is enough: only the colour is tested here), bright then dark then pale
    bright = analyse(with_discs(((400, 300), 10, (80, 210, 150))), empty, TOP, ignore_shapes=frozenset())
    dark = analyse(with_discs(((400, 300), 10, (20, 80, 60))), empty, TOP, ignore_shapes=frozenset())
    pale = analyse(with_discs(((400, 300), 10, (150, 190, 175))), empty, TOP, ignore_shapes=frozenset())
    assert len(bright) == 1 and bright[0].colour == "vert"
    assert dark == [] and pale == []
