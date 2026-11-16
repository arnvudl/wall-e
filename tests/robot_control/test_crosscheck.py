import cv2
import numpy as np

from robot_control.target.conformity import PieceInfo
from robot_control.target.crosscheck import confirm
from robot_control.twin.camera import Camera

SIDE = Camera(f=640.0, k1=0.0, rvec=np.array([np.pi, 0, 0]), tvec=np.array([0.0, 0.0, 0.8]))
OUTLINE = np.array([[0, 0], [10, 0], [10, 10], [0, 10]], float)
HUE = {"orange": 14, "jaune": 28, "vert": 82, "rouge": 0}      # OpenCV hue of each colour


def piece(colour, xy):
    return PieceInfo(1, xy, OUTLINE, 450.0, None, colour, True)


def scene(blobs):
    """An empty grey side picture, and the same with coloured discs at the projected centre of each (colour, xy)."""
    empty = np.full((360, 640, 3), 120, np.uint8)
    image = empty.copy()
    for colour, xy in blobs:
        u, v = SIDE.project(np.array([[xy[0], xy[1], 0.007]]))[0]
        hsv = np.uint8([[[HUE[colour], 220, 220]]])
        rgb = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)[0, 0]
        cv2.circle(image, (int(u), int(v)), 10, tuple(int(c) for c in rgb), -1)
    return image, empty


def test_a_piece_seen_from_the_side_is_confirmed_and_a_phantom_is_refused():
    real, ghost = (0.10, -0.15), (0.20, -0.12)
    image, empty = scene([("orange", real)])
    assert confirm([piece("orange", real), piece("orange", ghost)], image, empty, SIDE) == [True, False]


def test_the_colour_must_match_not_just_any_change():
    image, empty = scene([("rouge", (0.10, -0.15))])
    assert confirm([piece("jaune", (0.10, -0.15))], image, empty, SIDE) == [False]


def test_green_cannot_be_judged_so_it_is_neither_confirmed_nor_refused():
    image, empty = scene([])
    assert confirm([piece("vert", (0.10, -0.15)), piece("inconnue", (0.10, -0.15))], image, empty, SIDE) == [None, None]
