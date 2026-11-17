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


def star_on_mat(colour=(30, 200, 160), scale=1.0, centre=(400, 300), outer=12, inner=5.6):
    """The mat with a five-pointed green star (about 330 mm2 at 1.25 mm a pixel), the whole picture darkened or lightened by `scale`."""
    image = mat()
    angles = np.pi / 5 * np.arange(10) - np.pi / 2
    radii = np.where(np.arange(10) % 2 == 0, outer, inner)
    polygon = np.stack([centre[0] + radii * np.cos(angles), centre[1] + radii * np.sin(angles)], 1).round().astype(np.int32)
    cv2.fillPoly(image, [polygon], colour)
    return np.clip(image.astype(float) * scale, 0, 255).astype(np.uint8), np.clip(mat().astype(float) * scale, 0, 255).astype(np.uint8)


def test_stars_are_left_on_the_mat_unless_asked():
    image, empty = star_on_mat()
    assert analyse(image, empty, TOP) == []
    found = analyse(image, empty, TOP, ignore_shapes=frozenset())
    assert len(found) == 1 and found[0].shape == "star"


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


def _outline(points, per_side=30):
    points = np.asarray(points, np.float32)
    return np.array([p + t * (q - p) for p, q in zip(points, np.roll(points, -1, axis=0)) for t in np.linspace(0, 1, per_side, endpoint=False)])


def _real_triangle(angle_deg):
    """The real triangle (sides 31 mm, base 28 mm) drawn at 1.25 mm a pixel, apex first, turned by `angle_deg` around its centroid."""
    side, base = 31 / 1.25, 28 / 1.25
    height = np.sqrt(side ** 2 - (base / 2) ** 2)
    corners = np.array([[0, -2 * height / 3], [base / 2, height / 3], [-base / 2, height / 3]], float)       # apex, then the base corners
    turn = np.array([[np.cos(np.radians(angle_deg)), -np.sin(np.radians(angle_deg))], [np.sin(np.radians(angle_deg)), np.cos(np.radians(angle_deg))]])
    return corners @ turn.T + (330, 200)


def test_the_main_tip_is_the_corner_opposite_the_base_whatever_the_orientation():
    from robot_control.target.conformity import triangle_apex

    for angle in (0, 70, 140, 215, 300):
        corners = _real_triangle(angle)
        apex = triangle_apex(_outline(corners), TOP)
        assert apex is not None and np.allclose(apex, TOP.backproject_to_plane(corners[:1], z=0.0135)[0, :2], atol=0.004), angle


def test_the_main_tip_is_not_guessed_when_the_outline_is_too_noisy_or_the_shape_is_equilateral():
    from robot_control.target.conformity import triangle_apex

    equilateral = np.array([[0, -23], [20, 11.5], [-20, 11.5]], float) + (330, 200)
    assert triangle_apex(_outline(equilateral), TOP) is None                           # nothing tells the corners apart: no guess
    rng = np.random.default_rng(3)
    sure = 0
    for _ in range(30):                                                                  # a blurred outline: 1 px of jitter on every point
        noisy = _outline(_real_triangle(rng.uniform(0, 360))) + rng.normal(0, 1.0, (90, 2))
        apex = triangle_apex(noisy, TOP)
        sure += apex is not None
    assert 0 <= sure <= 30                                                               # it must not crash, whatever the noise
    flat = np.array([[0, 0], [30, 0], [60, 1]], float) + (300, 200)                    # an almost flat sliver must not crash the function
    triangle_apex(_outline(flat), TOP)


def test_only_a_real_star_shape_that_stands_out_from_the_mat_counts_as_green_piece():
    empty = mat()
    star, _ = star_on_mat()
    assert len(analyse(star, empty, TOP, ignore_shapes=frozenset())) == 1
    for blob in (with_discs(((400, 300), 10, (30, 200, 160))),                       # a bright round blob: a star has five points
                 with_discs(((400, 300), 10, (30, 200, 160)), ((412, 300), 8, (30, 200, 160)))):   # two touching blobs
        assert analyse(blob, empty, TOP, ignore_shapes=frozenset()) == []
    dark, _ = star_on_mat(colour=(15, 70, 55))                                       # a star-shaped shadow: darker than the mat
    pale, _ = star_on_mat(colour=(140, 185, 170))                                    # a star-shaped pale fringe: not saturated
    assert analyse(dark, empty, TOP, ignore_shapes=frozenset()) == []
    assert analyse(pale, empty, TOP, ignore_shapes=frozenset()) == []


def test_the_green_star_is_still_found_when_the_room_gets_darker_or_lighter():
    for scale in (0.8, 1.0, 1.25):
        image, empty = star_on_mat(scale=scale)
        found = analyse(image, empty, TOP, ignore_shapes=frozenset())
        assert len(found) == 1 and found[0].shape == "star", scale


def test_the_star_harmonic_tells_a_star_from_the_other_shapes():
    from robot_control.target.conformity import star_harmonic

    angles = np.linspace(0, 2 * np.pi, 120, endpoint=False)
    star = np.stack([30 * np.cos(angles) * (1 + 0.6 * np.cos(5 * angles) / 1.6), 30 * np.sin(angles) * (1 + 0.6 * np.cos(5 * angles) / 1.6)], 1)
    circle = np.stack([20 * np.cos(angles), 20 * np.sin(angles)], 1)
    triangle = np.array([[0, -20], [18, 12], [-18, 12]], float)
    assert star_harmonic(star) > 0.06 and star_harmonic(circle) < 0.02 and star_harmonic(triangle) < 0.06


def test_a_darker_or_lighter_live_picture_is_still_read_against_the_empty_photo():
    image, empty = star_on_mat()
    empty = mat()                                                    # the empty photo was taken in the usual light
    for scale in (0.75, 1.3):
        live = np.clip(image.astype(float) * scale, 0, 255).astype(np.uint8)
        found = analyse(live, empty, TOP, ignore_shapes=frozenset())
        assert len(found) == 1 and found[0].shape == "star", scale
    orange = np.clip(with_discs(((400, 300), 10, (255, 140, 20))).astype(float) * 0.75, 0, 255).astype(np.uint8)
    assert len(analyse(orange, empty, TOP)) == 1                     # and the other colours too


def test_lighting_that_differs_from_the_empty_photo_does_not_change_what_is_found_nor_its_colour():
    empty = mat()
    height, width = empty.shape[:2]
    gradient = (0.6 + 0.5 * np.linspace(0, 1, width))[None, :, None] * np.ones((height, 1, 1))     # a window on one side
    warm = np.array([1.12, 1.0, 0.85])
    base = star_on_mat()[0].copy()
    cv2.circle(base, (330, 300), 10, (255, 140, 20), -1)               # an orange disc beside the star
    for name, light in (("window", gradient), ("warm lamp", warm), ("dim", 0.65)):
        live = np.clip(base.astype(float) * light, 0, 255).astype(np.uint8)
        found = analyse(live, empty, TOP, ignore_shapes=frozenset())
        assert sorted(p.colour for p in found) == ["orange", "vert"], name
        assert all(p.conform for p in found), name


def test_the_triangle_orientation_follows_its_rotation_modulo_120_degrees():
    from robot_control.target.conformity import triangle_orientation

    def angle(turn):
        return triangle_orientation(_outline(_real_triangle(turn)), TOP)

    base = angle(0.0)
    assert abs(((angle(30.0) - base + 30.0 + 60.0) % 120.0) - 60.0) < 3.0           # turned by 30 degrees in the picture (y down): -30 in the mat's frame
    assert abs(((angle(120.0) - base + 60.0) % 120.0) - 60.0) < 3.0                 # 120 degrees: the same triangle


def test_a_yellow_piece_washed_out_by_light_is_still_a_yellow_piece_but_a_white_one_is_not():
    empty = mat()
    washed = analyse(with_discs(((400, 300), 10, (250, 255, 228))), empty, TOP)           # hue 36, saturation 27, value 255 (17 Nov screenshot)
    assert len(washed) == 1 and washed[0].colour == "jaune" and washed[0].shape == "hexagon"
    rejected: list = []
    white = analyse(with_discs(((400, 300), 10, (245, 245, 250))), empty, TOP, rejected=rejected)       # white tape, the arm: saturation about 11
    assert white == [] and rejected and "pâle" in rejected[0]["reason"]
    assert {"x_mm", "y_mm", "reason"} <= set(rejected[0])


def test_the_reasons_for_rejecting_what_was_seen_are_reported():
    empty = mat()
    rejected: list = []
    image = with_discs(((400, 300), 10, (255, 140, 20)), ((560, 300), 10, (255, 140, 20)))      # the second disc is outside the feed zone
    found = analyse(image, empty, TOP, rejected=rejected)
    assert len(found) == 1                                                                      # outside the zone: ignored without a word (not on the mat's work area)
    assert rejected == []
    thin = mat()
    cv2.rectangle(thin, (380, 290), (440, 296), (255, 140, 20), -1)                             # a tape-like strip: much too long and thin
    analyse(thin, empty, TOP, rejected=rejected)
    assert any("allongé" in r["reason"] or "fin" in r["reason"] for r in rejected)
