"""Compare what a camera sees now with a reference image of the same view, to
put the camera back exactly where it was when the demonstrations were recorded.

Feature points (ORB) are matched between both images and a rotation +
translation (+ scale) is fitted with RANSAC. Points on things that moved (the
arm in another pose, a hand) are rejected as outliers, so the estimate relies on
the fixed scene: mat grid, tape lines, box. On the lab references, synthetic
shifts up to 60 px / 5 degrees are recovered within 0.2 px / 0.05 degrees.

Conventions (image coordinates, x to the right, y downwards):
  dx, dy  where the scene centre appears now, minus where it appeared in the
          reference, in pixels of the 640 x 480 image;
  angle   rotation of the scene in the current image, degrees, positive when
          it appears turned clockwise;
  scale   > 1 when the scene appears bigger (camera closer).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np

ORB_FEATURES = 3000
RATIO_TEST = 0.75
RANSAC_THRESHOLD_PX = 3.0
MIN_INLIERS = 40
# Below this many inliers a camera is not considered to show the reference view.
MIN_IDENTIFY_INLIERS = 80

# Targets for "back in place". Training uses small random shifts (up to 5 %
# of the image, i.e. ~30 px, and 5 degrees): "ok" is half of that, "proche"
# is still inside it. Tighter targets could not be reached by hand in the lab
# (the mat grid also makes the estimate jump by about one cell).
OK_PX, OK_DEG, OK_SCALE = 15.0, 2.0, 0.03
CLOSE_PX, CLOSE_DEG, CLOSE_SCALE = 30.0, 5.0, 0.05


@dataclass(frozen=True)
class Alignment:
    dx: float
    dy: float
    angle: float
    scale: float
    inliers: int
    matches: int

    @property
    def quality(self) -> float:
        return self.inliers / self.matches if self.matches else 0.0


def _gray(image: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image


def estimate_alignment(reference: np.ndarray, current: np.ndarray) -> Alignment | None:
    """None when the two images do not show the same scene (too few consistent matches)."""
    orb = cv2.ORB_create(ORB_FEATURES)
    ref_points, ref_desc = orb.detectAndCompute(_gray(reference), None)
    cur_points, cur_desc = orb.detectAndCompute(_gray(current), None)
    if ref_desc is None or cur_desc is None or len(ref_points) < MIN_INLIERS or len(cur_points) < MIN_INLIERS:
        return None

    pairs = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(ref_desc, cur_desc, k=2)
    good = [p[0] for p in pairs if len(p) == 2 and p[0].distance < RATIO_TEST * p[1].distance]
    if len(good) < MIN_INLIERS:
        return None

    src = np.float32([ref_points[m.queryIdx].pt for m in good])
    dst = np.float32([cur_points[m.trainIdx].pt for m in good])
    matrix, inlier_mask = cv2.estimateAffinePartial2D(src, dst, method=cv2.RANSAC, ransacReprojThreshold=RANSAC_THRESHOLD_PX)
    if matrix is None:
        return None
    inliers = int(inlier_mask.sum())
    if inliers < MIN_INLIERS:
        return None

    height, width = reference.shape[:2]
    centre = np.array([width / 2.0, height / 2.0, 1.0])
    shift = matrix @ centre - centre[:2]
    return Alignment(
        dx=float(shift[0]),
        dy=float(shift[1]),
        angle=math.degrees(math.atan2(matrix[1, 0], matrix[0, 0])),
        scale=float(math.hypot(matrix[0, 0], matrix[1, 0])),
        inliers=inliers,
        matches=len(good),
    )


def alignment_status(alignment: Alignment | None) -> str:
    """'ok', 'proche', 'à corriger', or 'introuvable' when the view was not recognised."""
    if alignment is None:
        return "introuvable"
    offset = max(abs(alignment.dx), abs(alignment.dy))
    turn = abs(alignment.angle)
    zoom = abs(alignment.scale - 1.0)
    if offset <= OK_PX and turn <= OK_DEG and zoom <= OK_SCALE:
        return "ok"
    if offset <= CLOSE_PX and turn <= CLOSE_DEG and zoom <= CLOSE_SCALE:
        return "proche"
    return "à corriger"


def movement_hints(alignment: Alignment | None) -> list[str]:
    """What to do with the camera, in plain French, for each component that is off.

    Panning a camera to the right moves the scene to the left in its image, so
    a scene that appears too far right is fixed by aiming the camera further
    right, and likewise for the other directions."""
    if alignment is None:
        return ["Vue non reconnue : vérifiez que c'est la bonne caméra et que rien ne la masque."]
    hints = []
    if abs(alignment.dx) > OK_PX:
        side = "droite" if alignment.dx > 0 else "gauche"
        hints.append(f"Décor décalé de {abs(alignment.dx):.0f} px vers la {side} : orientez la caméra un peu vers la {side}.")
    if abs(alignment.dy) > OK_PX:
        down = alignment.dy > 0
        hints.append(
            f"Décor décalé de {abs(alignment.dy):.0f} px vers le {'bas' if down else 'haut'} : "
            f"inclinez la caméra un peu vers le {'bas' if down else 'haut'}."
        )
    if abs(alignment.angle) > OK_DEG:
        way = "horaire" if alignment.angle > 0 else "antihoraire"
        hints.append(f"Décor tourné de {abs(alignment.angle):.1f}° (sens {way}) : tournez la caméra dans le sens {way}.")
    if abs(alignment.scale - 1.0) > OK_SCALE:
        closer = alignment.scale > 1.0
        hints.append(
            f"Décor {'plus grand' if closer else 'plus petit'} de {abs(alignment.scale - 1.0) * 100:.0f} % : "
            f"{'éloignez' if closer else 'rapprochez'} la caméra."
        )
    return hints or ["Caméra en place."]


def identify_cameras(
    frames: dict[int, np.ndarray],
    references: dict[str, np.ndarray],
    min_inliers: int = MIN_IDENTIFY_INLIERS,
) -> tuple[dict[str, int], dict[tuple[str, int], int]]:
    """Which camera index shows which reference view.

    Every (view, index) pair is scored by the number of consistent feature
    matches; the best pairs are assigned first. Returns the mapping and the
    scores (to explain the decision). A laptop webcam filming the room matches
    none of the references and is left out."""
    scores: dict[tuple[str, int], int] = {}
    for view, reference in references.items():
        for index, frame in frames.items():
            alignment = estimate_alignment(reference, frame)
            scores[(view, index)] = alignment.inliers if alignment else 0

    mapping: dict[str, int] = {}
    for (view, index), score in sorted(scores.items(), key=lambda item: item[1], reverse=True):
        if score < min_inliers or view in mapping or index in mapping.values():
            continue
        mapping[view] = index
    return mapping, scores


def reference_edges(reference: np.ndarray) -> np.ndarray:
    """Outline of the reference scene, drawn over the live image while adjusting."""
    blurred = cv2.GaussianBlur(_gray(reference), (5, 5), 0)
    return cv2.Canny(blurred, 60, 150)


def overlay(current: np.ndarray, reference: np.ndarray, edges: np.ndarray, mode: str) -> np.ndarray:
    """'contours': reference outline in magenta; 'melange': both images at 50 %; anything else: live only."""
    if mode == "melange":
        return cv2.addWeighted(current, 0.5, reference, 0.5, 0)
    view = current.copy()
    if mode == "contours":
        view[edges > 0] = (255, 0, 255)
    return view
