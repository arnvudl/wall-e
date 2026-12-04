"""The angle given to Romo for a hexagon (a flat side) and a star (a tip), measured on the whole outline: synthetic
pictures at the real size of the pieces (~20 px wide), no camera, no robot."""

import cv2
import numpy as np
import pytest

from robot_control.auto.delivery import piece_orientation
from robot_control.link.camera_pose import (
    MIN_STRENGTH,
    PICTURES,
    Detection,
    MeasureRefused,
    Proposal,
    angle_note,
    camera_from_picture,
    contour_angle,
    detect_pieces,
    pose_from_detections,
)
from robot_control.target.conformity import PIECE_TOP_Z
from robot_control.twin.store import load_twin_cameras

from .test_romo_camera import ORIGIN, REFERENCE, ROOT

PERIOD = {"hexagon": 60.0, "star": 72.0}


def corners(shape, radius, rotation_deg, centre=(0.0, 0.0)):
    """Vertices of a hexagon or tips and hollows of a star, first vertex / tip at `rotation_deg`."""
    if shape == "hexagon":
        a, r = np.radians(rotation_deg) + np.arange(6) * np.pi / 3, np.full(6, radius)
    elif shape == "star":
        a = np.radians(rotation_deg) + np.arange(10) * np.pi / 5
        r = np.where(np.arange(10) % 2 == 0, radius, radius * 0.45)
    else:                                                       # a round piece
        a, r = np.linspace(0, 2 * np.pi, 64, endpoint=False), np.full(64, radius)
    return np.c_[r * np.cos(a), r * np.sin(a)] + centre


def seen_outline(shape, radius_px, rotation_deg, rng):
    """The outline found in a blurred, noisy picture of 80 x 80 px (drawn 8 times finer, then reduced)."""
    centre = np.array([40.3, 40.7]) + rng.uniform(-0.5, 0.5, 2)
    fine = np.zeros((640, 640), np.uint8)
    cv2.fillPoly(fine, [np.round(corners(shape, radius_px, rotation_deg, centre) * 8).astype(np.int32)], 255)
    picture = cv2.GaussianBlur(cv2.resize(fine, (80, 80), interpolation=cv2.INTER_AREA), (3, 3), 0.8)
    picture = np.clip(picture + rng.normal(0, 12, picture.shape), 0, 255).astype(np.uint8)
    _, mask = cv2.threshold(picture, 127, 255, cv2.THRESH_BINARY)
    outlines, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    outline = max(outlines, key=cv2.contourArea).reshape(-1, 2).astype(float)
    moments = cv2.moments(outline.astype(np.float32).reshape(-1, 1, 2))
    return outline, np.array([moments["m10"], moments["m01"]]) / moments["m00"]


def gap(a, b, period):
    return abs((a - b + period / 2) % period - period / 2)


# --- accuracy on noisy pictures --------------------------------------------------------------------------------------

@pytest.mark.parametrize("shape, radius_px, min_found, max_error", [
    ("hexagon", 12, 0.97, 3.0), ("hexagon", 10, 0.95, 3.0), ("star", 14, 1.0, 3.0), ("star", 10, 1.0, 3.0),
    ("hexagon", 8, 0.80, 8.0),                  # smaller than the real pieces (radius ~10 px): less precise
])
def test_noisy_pieces_get_an_angle_close_to_the_truth(shape, radius_px, min_found, max_error):
    rng = np.random.default_rng(3)
    found = 0
    for _ in range(100):
        rotation = rng.uniform(0, PERIOD[shape])
        angle, _ = contour_angle(shape, *seen_outline(shape, radius_px, rotation, rng))
        if angle is not None:
            found += 1
            assert gap(angle, rotation, PERIOD[shape]) < max_error
    assert found >= min_found * 100


@pytest.mark.parametrize("shape", ["hexagon", "star"])
@pytest.mark.parametrize("radius_px", [7, 10])
def test_a_round_piece_never_gets_a_hexagon_or_star_angle(shape, radius_px):
    rng = np.random.default_rng(5)
    for _ in range(300):
        angle, strength = contour_angle(shape, *seen_outline("circle", radius_px, 0.0, rng))
        assert angle is None and strength < MIN_STRENGTH[shape]


# --- same reference as the old measure: a vertex (hexagon), a tip (star) ---------------------------------------------

@pytest.mark.parametrize("shape", ["hexagon", "star"])
@pytest.mark.parametrize("rotation", [0.0, 7.5, 13.0, 21.0, 33.0, 47.0])
def test_a_sharp_piece_gives_the_same_angle_as_the_corner_count(shape, rotation):
    outline = corners(shape, 0.015, rotation)                  # metres, as on the mat
    dense = np.concatenate([np.linspace(p, q, 40, endpoint=False) for p, q in zip(outline, np.roll(outline, -1, 0))])
    old = piece_orientation(type("Piece", (), {"shape": shape})(), np.zeros(2), dense)["yaw_deg"]
    new, _ = contour_angle(shape, dense, np.zeros(2))
    assert old is not None and new is not None
    assert gap(new, old, PERIOD[shape]) < 1.0              # the corner count itself is off by up to 0.8 degree
    assert gap(new, rotation, PERIOD[shape]) < 0.5


@pytest.mark.parametrize("shape", ["hexagon", "star"])
def test_the_unit_does_not_matter(shape):
    outline = corners(shape, 0.015, 17.0, centre=(0.45, -0.12))
    in_m, _ = contour_angle(shape, outline, (0.45, -0.12))
    in_mm, _ = contour_angle(shape, outline * 1000, (450.0, -120.0))
    assert in_m is not None and in_mm is not None and gap(in_m, in_mm, PERIOD[shape]) < 1e-6


@pytest.mark.parametrize("shape", ["hexagon", "star"])
def test_a_mirrored_outline_turns_the_other_way(shape):
    outline = corners(shape, 0.015, 17.0)
    angle, _ = contour_angle(shape, outline, (0.0, 0.0))
    mirrored, _ = contour_angle(shape, outline * [1, -1], (0.0, 0.0))
    assert angle is not None and mirrored is not None
    assert gap(mirrored, -angle, PERIOD[shape]) < 1e-6


def test_a_repeated_last_point_changes_nothing():
    outline = corners("hexagon", 0.015, 17.0)
    angle, _ = contour_angle("hexagon", outline, (0.0, 0.0))
    repeated, _ = contour_angle("hexagon", np.vstack([outline, outline[:1], outline[:1]]), (0.0, 0.0))
    assert angle is not None and repeated is not None and gap(angle, repeated, 60.0) < 1e-6


@pytest.mark.parametrize("shape, outline, centre", [
    ("hexagon", [[0, 0], [1, 0]], (0, 0)),                                  # fewer than 3 points
    ("hexagon", [[0, 0], [0, 0], [0, 0]], (0, 0)),                          # a single point
    ("hexagon", [[0, 0], [1, 0], [2, 0], [3, 0]], (1.5, 0)),                # a line, no area
    ("hexagon", [[0, 0], [1, 0], [np.nan, 1]], (0.3, 0.3)),
    ("star", [[0, 0], [1, 0], [np.inf, 1]], (0.3, 0.3)),
    ("hexagon", [[0, 0], [1, 0], [0, 1]], (np.nan, 0.3)),
    ("hexagon", [0, 1, 2, 3], (0, 0)),                                      # not a list of points
    ("circle", corners("hexagon", 1.0, 0.0), (0, 0)),                      # no direction to give
    ("triangle", corners("hexagon", 1.0, 0.0), (0, 0)),                    # the triangle keeps its apex
    (None, corners("hexagon", 1.0, 0.0), (0, 0)),
])
def test_an_unusable_outline_gives_no_angle(shape, outline, centre):
    angle, _ = contour_angle(shape, np.asarray(outline, float), np.asarray(centre, float))
    assert angle is None


# --- 5 pictures out of 7 must give an angle; they must still agree -----------------------------------------------------

def frames(shape, angles):
    return [[Detection(shape, (488.8, -122.8), a, None if a is None else 0.03)] for a in angles]


@pytest.mark.parametrize("shape, name", [("hexagon", "HEXAGONE"), ("star", "ETOILE"), ("triangle", "TRIANGLE")])
def test_two_pictures_without_an_angle_are_accepted(shape, name):
    proposal = pose_from_detections(frames(shape, [10, None, 10, 10, None, 10, 10]), name, ORIGIN)
    assert proposal.angle_pictures == 5
    assert proposal.pose[2] == {"hexagon": 40, "star": 10, "triangle": 10}[shape]   # hexagon: flat side, +30


@pytest.mark.parametrize("shape, name", [("hexagon", "HEXAGONE"), ("star", "ETOILE"), ("triangle", "TRIANGLE")])
def test_three_pictures_without_an_angle_are_refused(shape, name):
    with pytest.raises(MeasureRefused, match="4/7"):
        pose_from_detections(frames(shape, [10, None, 10, None, None, 10, 10]), name, ORIGIN)


def test_five_angles_that_disagree_are_still_refused():
    with pytest.raises(MeasureRefused, match="Orientation pas encore stable"):
        pose_from_detections(frames("hexagon", [10, None, 10, 10, None, 10, 22]), "HEXAGONE", ORIGIN)


def test_the_operator_sees_how_many_pictures_gave_the_angle_and_how_clear_it_was():
    proposal = pose_from_detections(frames("hexagon", [10, None, 10, 10, 10, 10, 10]), "HEXAGONE", ORIGIN)
    note = angle_note(proposal)
    assert f"6/{PICTURES}" in note and "0.030" in note and "seuil 0.015" in note
    assert angle_note(Proposal("ROND", (20, 30, 0), 0.1, 0.0)) == "pas d'angle (rond)"


# --- on the real reference picture of the top camera, a hexagon drawn at a known angle ---------------------------------

@pytest.mark.parametrize("rotation", [0.0, 12.0, 25.0, 41.0])
def test_a_hexagon_drawn_on_the_real_picture_gives_its_flat_side(rotation):
    stored = load_twin_cameras(ROOT / "calibration" / "twin" / "cameras.json")
    nominal, layout = stored.cameras["dessus"], stored.layout
    empty = cv2.imread(str(REFERENCE))
    camera = camera_from_picture(empty, nominal, layout)
    centre = (np.array(ORIGIN) + (50, 50)) / 1000
    outline = np.c_[corners("hexagon", 0.0131, rotation, centre), np.full(6, PIECE_TOP_Z)]
    picture = empty.copy()
    cv2.fillPoly(picture, [np.round(camera.project(outline) * 16).astype(np.int32)], (60, 225, 250), cv2.LINE_AA, shift=4)
    found = detect_pieces(picture, cv2.cvtColor(empty, cv2.COLOR_BGR2RGB), camera, ORIGIN)
    assert [d.shape for d in found] == ["hexagon"]
    assert found[0].angle_deg is not None and gap(found[0].angle_deg, rotation, 60.0) < 3.0
    proposal = pose_from_detections([found] * PICTURES, "HEXAGONE", ORIGIN)
    assert gap(proposal.pose[2], rotation + 30, 60.0) <= 3.5                    # a flat side, rounded to the degree
