"""Second opinion from a side camera: is a piece found from above really there?

The top camera finds the pieces. A cable, a shadow or a bit of the gripper can look like a piece from above, but a real piece also
shows up in a side camera: project the piece's centre (known from above, on the mat) into the side picture and count, around it,
the pixels that have the piece's colour AND differ from the photo of the empty cell.

Measured on the first frame of each local MULTI dataset (read-only), side camera "paysage", window of radius 22 px:
real orange, yellow and red pieces 154 to 654 pixels; places with no piece 0 to 40. Threshold 90 sits between.
Green cannot be judged this way (the mat is green, the difference to the empty cell is not clear enough: real stars 92 to 267,
empty places up to 150), so a green piece is neither confirmed nor refused. The PC camera is not used: it is moved now and then
and its pose is not the stored one (its empty places differ from the empty photo by hundreds of pixels).
"""

from __future__ import annotations

import cv2
import numpy as np

from robot_control.target.conformity import HUES, MIN_SATURATION, hue_families

MIN_PIXELS = 90
RADIUS_PX = 22
PIECE_CENTRE_Z = 0.007           # half the height of a piece (its top is at 0.0135 m)
LAB_DIFFERENCE = 25.0
UNJUDGEABLE = frozenset({"vert"})
FAMILIES = list(HUES)            # family index 1..4 = orange, jaune, vert, rouge


def side_view_maps(side_rgb: np.ndarray, side_empty_rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(hue family of each pixel where it is saturated, else 0 ; pixels that differ from the empty photo). Computed once per picture."""
    hsv = cv2.cvtColor(side_rgb, cv2.COLOR_RGB2HSV)
    lab = cv2.cvtColor(side_rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    empty = cv2.cvtColor(side_empty_rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    families = np.where(hsv[..., 1] >= MIN_SATURATION, hue_families(hsv), 0)
    return families, np.linalg.norm(lab - empty, axis=2) > LAB_DIFFERENCE


def pixels_of_colour(side_rgb: np.ndarray, side_empty_rgb: np.ndarray, camera, centre_xy, colour: str,
                     radius: int = RADIUS_PX, z: float = PIECE_CENTRE_Z, maps=None) -> int:
    """Pixels around the projected centre that have the colour's hue, are saturated and differ from the empty photo."""
    families, changed = maps if maps is not None else side_view_maps(side_rgb, side_empty_rgb)
    u, v = camera.project(np.array([[centre_xy[0], centre_xy[1], z]]))[0]
    window = np.zeros(families.shape, np.uint8)
    cv2.circle(window, (int(round(u)), int(round(v))), radius, 1, -1)
    return int(((families == FAMILIES.index(colour) + 1) & changed & window.astype(bool)).sum())


def confirm(pieces: list, side_rgb: np.ndarray, side_empty_rgb: np.ndarray, camera, min_pixels: int = MIN_PIXELS) -> list[bool | None]:
    """For each piece: True (the side camera sees it), False (it does not), None (cannot be judged: green, or colour unknown)."""
    verdicts: list[bool | None] = []
    maps = side_view_maps(side_rgb, side_empty_rgb)
    for piece in pieces:
        if piece.colour not in FAMILIES or piece.colour in UNJUDGEABLE:
            verdicts.append(None)
            continue
        verdicts.append(pixels_of_colour(side_rgb, side_empty_rgb, camera, piece.centre_m, piece.colour, maps=maps) >= min_pixels)
    return verdicts
