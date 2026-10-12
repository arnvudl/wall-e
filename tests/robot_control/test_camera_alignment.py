from pathlib import Path

import cv2
import numpy as np
import pytest

from robot_control.vision.camera_alignment import (
    Alignment,
    alignment_status,
    estimate_alignment,
    identify_cameras,
    movement_hints,
)
from robot_control.vision.references import load_references

REFERENCES = load_references(Path(__file__).resolve().parents[2] / "calibration" / "cameras")


def _move(image, dx, dy, clockwise_deg):
    """Shift the scene by (dx, dy) px and turn it clockwise by `clockwise_deg`, about the centre."""
    height, width = image.shape[:2]
    matrix = cv2.getRotationMatrix2D((width / 2, height / 2), -clockwise_deg, 1.0)
    matrix[0, 2] += dx
    matrix[1, 2] += dy
    return cv2.warpAffine(image, matrix, (width, height), borderMode=cv2.BORDER_REFLECT)


@pytest.mark.parametrize("view", sorted(REFERENCES))
@pytest.mark.parametrize("dx, dy, angle", [(0, 0, 0.0), (12, -7, 0.0), (-40, 15, 3.0), (25, 10, -2.0)])
def test_recovers_a_known_camera_shift(view, dx, dy, angle):
    reference = REFERENCES[view]
    estimate = estimate_alignment(reference, _move(reference, dx, dy, angle))
    assert estimate is not None
    assert estimate.dx == pytest.approx(dx, abs=0.5)
    assert estimate.dy == pytest.approx(dy, abs=0.5)
    assert estimate.angle == pytest.approx(angle, abs=0.1)


def test_unrelated_image_is_not_recognised():
    noise = np.random.default_rng(0).integers(0, 255, (480, 640, 3), dtype=np.uint8)
    assert estimate_alignment(REFERENCES["globale"], noise) is None
    assert alignment_status(None) == "introuvable"


def test_status_levels():
    assert alignment_status(Alignment(2, -3, 0.2, 1.0, 300, 400)) == "ok"
    # Within what training augmentation absorbs (~30 px, 5 degrees): good enough.
    assert alignment_status(Alignment(12, -8, 1.5, 1.02, 300, 400)) == "ok"
    assert alignment_status(Alignment(25, 0, 0.0, 1.0, 300, 400)) == "proche"
    assert alignment_status(Alignment(0, 0, 4.0, 1.0, 300, 400)) == "proche"
    assert alignment_status(Alignment(40, 0, 0.0, 1.0, 300, 400)) == "à corriger"
    assert alignment_status(Alignment(0, 0, 6.0, 1.0, 300, 400)) == "à corriger"


def test_hints_point_the_camera_toward_where_the_scene_drifted():
    hints = " ".join(movement_hints(Alignment(40, -20, 3.0, 1.0, 300, 400)))
    assert "vers la droite" in hints and "vers le haut" in hints and "horaire" in hints
    assert movement_hints(Alignment(12, -8, 1.5, 1.02, 300, 400)) == ["Caméra en place."]


def test_identifies_which_index_shows_which_view_and_ignores_the_laptop_webcam():
    laptop = np.random.default_rng(1).integers(0, 255, (480, 640, 3), dtype=np.uint8)
    frames = {
        0: laptop,
        1: _move(REFERENCES["droite"], 6, 3, 0.5),
        2: _move(REFERENCES["globale"], -4, 2, 0.0),
        3: _move(REFERENCES["gauche"], 0, -5, -0.5),
    }
    mapping, scores = identify_cameras(frames, REFERENCES)
    assert mapping == {"globale": 2, "gauche": 3, "droite": 1}
    assert all(scores[(view, 0)] < 80 for view in REFERENCES)
