"""Which pieces are on the mat, and which are conform, from the top camera alone (calibrated in millimetres).

1. Where: what differs from the picture of the empty cell (masking.pieces_in_top_view). Pale or dark things (the white
   arm, the cable, the box) are not pieces: a piece is saturated.
2. Touching pieces: a blob that holds two or more hue families (orange, yellow, green, red) is cut by hue, so that two
   touching pieces of different colours stay two pieces.
2b. Exact outline: the blob is only a hint. The piece's own colour (Lab distance to its median colour) gives a clean
   contour: the mat's grid lines no longer make it jagged.
3. Colour family: orange, yellow, green or red from the hue; any other hue is "inconnue". The colour tells the shape
   expected (orange circle, yellow hexagon, green star, red triangle).
4. Shape check: a circle and a hexagon look the same at this resolution (solidity 0.94 and fill 0.81 for both), so the
   geometry only tells round / triangle / star apart. A red hexagon is caught by its colour, a yellow star by its outline.
5. Size: the area in mm^2 (contour put on the plane of the piece's top face) against the area measured on the 326 recorded
   episodes for that shape (spread within +-8 %).

A piece is conform when colour, outline and size agree. Otherwise the reasons are given ("couleur", "forme", "taille"):
the interface shows them, and the piece goes to the trash. The size tolerance is 20 %; the photos of non-conform pieces
(so101 photo --state defaut_couleur) are the way to tighten it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np

from robot_control.target.masking import match_brightness, pieces_in_top_view

PIECE_TOP_Z = 0.0135
SHAPE_OF_COLOUR = {"orange": "circle", "jaune": "hexagon", "vert": "star", "rouge": "triangle"}
SHAPE_LABEL = {"circle": "cercle", "hexagon": "hexagone", "star": "étoile", "triangle": "triangle"}
TASKS = {"circle": "Pick the orange circle", "hexagon": "Pick the yellow hexagon", "star": "Pick the green star",
         "triangle": "Pick the red triangle"}
# Area (mm^2) of each conform piece as the top camera measures it (median of the recorded episodes; the nominal areas of
# the CAD model are 662 / 446 / 284 / 424: the colour contour is a little smaller for the round ones).
REFERENCE_AREA_MM2 = {"circle": 527.0, "hexagon": 458.0, "star": 332.0, "triangle": 322.0}
SIZE_TOLERANCE = 0.20
# Reference hues (OpenCV, 0-179) of the four conform colours and how far a hue may be from its reference.
HUES = {"orange": 14.0, "jaune": 28.0, "vert": 82.0, "rouge": 0.0}
HUE_SPREAD = 9.0
MIN_SATURATION = 60          # a piece is saturated; the white arm, the cable and the box are not
COLOUR_DISTANCE = 22.0       # Lab distance to the piece's median colour, to take a pixel as part of the piece
AREA_RANGE_MM2 = (120.0, 1500.0)
MIN_SIDE_PX = 8              # a piece is at least about 15 px wide in the top view; a tape edge is 3 px thick
MAX_ELONGATION = 3.5         # and never a long thin line
IGNORED_SHAPES = frozenset({"star"})   # what `analyse` ignores by default; the automatic mode passes frozenset() (stars handled), --sans-etoiles keeps this
# The mat is green too, so a green piece has to be a STAR and has to stand out from the mat around it. Measured on the 13 real stars of
# the local pictures (4 MULTI frames and the 9 guided photos):
#  - shape: the distance from the centre to the outline, as a function of the angle, has a strong 5th harmonic (0.094-0.141 of the
#    mean radius) and exactly 5 peaks; triangle, hexagon and circle stay under 0.03. A shadow or a colour fringe has no 5 points.
#  - colour, as a RATIO to the mat in a ring around the piece (so a change of lighting cancels out): brightness 1.21-1.36 times the
#    mat's, saturation 1.62-2.69 times; identical at +30 % light. (Absolute thresholds fail as soon as the room gets darker.)
STAR_MIN_HARMONIC = 0.06
# A yellow piece in a strong light or a reflection is blown out: measured on a screenshot of the 17 Nov (hexagon at the edge of the feed zone) the
# core was hue 36, saturation 27, value 255 and its edge hue 29, saturation 56 (the mat: saturation 61, value 123). Saturation alone then rejects
# it. Nothing else on the mat is that bright and yellow-green (the white tape and the arm have a saturation of about 11).
PALE_YELLOW_HUE = (22.0, 42.0)
PALE_YELLOW_SATURATION = (20.0, MIN_SATURATION)
PALE_YELLOW_MIN_VALUE = 220.0
GREEN_MIN_V_RATIO = 1.10
GREEN_MIN_S_RATIO = 1.35
MIN_SOLIDITY = 0.5           # area / convex hull: a star is about 0.7, a winding cable under 0.4


@dataclass
class PieceInfo:
    number: int
    centre_m: tuple[float, float]
    outline_px: np.ndarray
    area_mm2: float
    shape: str | None            # the shape the colour announces (None for an unknown colour)
    colour: str
    conform: bool
    reasons: list[str] = field(default_factory=list)
    saturation: float = 0.0
    solidity: float = 0.0
    fill: float = 0.0
    tip_xy: tuple[float, float] | None = None      # triangle only: the main tip (apex of the isosceles triangle), metres; None if not certain
    grasp_xy: tuple[float, float] | None = None    # where the model is told to go (None: the centre); set by the controller
    orientation_deg: float | None = None           # triangle only: orientation modulo 120 degrees in the mat's frame (x towards y)
    roll_base: float | None = None                 # triangle only, set by the controller: a wrist roll that takes it tip and opposite edge

    @property
    def size_ratio(self) -> float | None:
        return None if self.shape is None else self.area_mm2 / REFERENCE_AREA_MM2[self.shape]

    @property
    def label(self) -> str:
        return f"{SHAPE_LABEL[self.shape]} {self.colour}" if self.shape else "pièce inconnue"

    @property
    def task(self) -> str:
        """The instruction the model was trained with for this piece (the trash one for a non-conform piece)."""
        return TASKS[self.shape] if self.conform else "Trash the defective piece"


def _polygon_area(points: np.ndarray) -> float:
    x, y = points[:, 0], points[:, 1]
    return float(abs(0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)))


def contour_features(outline_px: np.ndarray) -> dict:
    """Size-free shape descriptors of a contour: solidity (area / convex hull), fill (area / smallest enclosing circle)."""
    points = np.asarray(outline_px, np.float32).reshape(-1, 1, 2)
    area = max(cv2.contourArea(points), 1e-6)
    hull = max(cv2.contourArea(cv2.convexHull(points)), 1e-6)
    (_, _), radius = cv2.minEnclosingCircle(points)
    perimeter = cv2.arcLength(points, True)
    corners = len(cv2.approxPolyDP(points, 0.04 * perimeter, True))
    return {"solidity": float(area / hull), "fill": float(area / (np.pi * max(radius, 1e-6) ** 2)), "corners": corners}


# The real triangle (measured with a ruler by Arnaud, 17 Nov 2026): isosceles, two sides of 31 mm and a base of 28 mm; the main tip (apex)
# is the corner opposite the base. The base and the sides differ by 3 mm, which is 2.4 pixels in the top view (7.9 px per cm).
TRIANGLE_SIDE_MM, TRIANGLE_BASE_MM = 31.0, 28.0
def triangle_orientation(outline_px: np.ndarray, top_camera) -> float | None:
    """Orientation of a triangle modulo 120 degrees: the angle of its corners seen from its centroid, in the mat's frame (x towards y).
    The three corners are alike modulo 120, so this does not need to tell the main tip from the others (which the camera cannot do)."""
    points = np.asarray(outline_px, np.float32).reshape(-1, 1, 2)
    if len(points) < 3:
        return None
    _, triangle = cv2.minEnclosingTriangle(points)
    corners = triangle.reshape(-1, 2).astype(float)
    if len(corners) != 3:
        return None
    mat = top_camera.backproject_to_plane(corners, z=PIECE_TOP_Z)[:, :2]
    vectors = mat - mat.mean(0)
    angles = np.degrees(np.arctan2(vectors[:, 1], vectors[:, 0]))
    return float(np.degrees(np.angle(np.mean(np.exp(1j * np.radians(angles * 3))))) / 3.0 % 120.0)


APEX_MIN_GAP = 0.10         # the best corner must beat the next one by this much (distance between normalised side lengths)


def triangle_apex(outline_px: np.ndarray, top_camera) -> tuple[float, float] | None:
    """The MAIN tip of the triangle, in metres on the mat, or None when the camera cannot tell.

    The three corners come from the smallest triangle enclosing the outline (steady even when the outline has 4 noisy corners). The three
    side lengths, divided by their mean (so the enclosing triangle being a little too big does not matter), are compared with the real
    triangle's (31, 31, 28 mm) for each of the three corners taken as the apex; the best fit wins. It is only believed when it beats the
    second best by APEX_MIN_GAP: 3 mm is 2.4 pixels, the measurement noise is of the same order, so on a blurred piece the answer is often
    "not sure" and the aim stays on the centre (measured on the 4 local triangles: sure 2 times out of 4)."""
    points = np.asarray(outline_px, np.float32).reshape(-1, 1, 2)
    if len(points) < 3:
        return None
    _, triangle = cv2.minEnclosingTriangle(points)
    corners = triangle.reshape(-1, 2).astype(float)
    if len(corners) != 3:
        return None
    mat = top_camera.backproject_to_plane(corners, z=PIECE_TOP_Z)[:, :2]
    sides = np.array([np.linalg.norm(mat[i] - mat[(i + 1) % 3]) for i in range(3)])      # side i joins corner i and corner i + 1
    if sides.min() < 1e-6:
        return None
    measured = sides / sides.mean()
    wanted = np.array([TRIANGLE_SIDE_MM, TRIANGLE_SIDE_MM, TRIANGLE_BASE_MM]) / ((2 * TRIANGLE_SIDE_MM + TRIANGLE_BASE_MM) / 3)
    errors = []
    for apex in range(3):                       # corner `apex` sits between sides apex - 1 and apex; the base is the side opposite
        layout = np.empty(3)
        layout[(apex - 1) % 3], layout[apex], layout[(apex + 1) % 3] = wanted
        errors.append(float(np.linalg.norm(measured - layout)))
    best, second = np.argsort(errors)[:2]
    if errors[second] - errors[best] < APEX_MIN_GAP:
        return None
    return float(mat[best][0]), float(mat[best][1])


def geometry_class(features: dict) -> str:
    """round (circle, hexagon), triangle or star, from the outline alone (thresholds between the measured spreads:
    round solidity 0.91-0.96, triangle 0.82-0.90, star 0.58-0.78)."""
    if features["solidity"] >= 0.88 and features["fill"] >= 0.65:
        return "round"
    return "triangle" if features["solidity"] >= 0.80 else "star"


GEOMETRY_OF_SHAPE = {"circle": "round", "hexagon": "round", "triangle": "triangle", "star": "star"}
# Shape filters on the outline, thresholds from the pieces seen in the first frame of each local MULTI dataset (top camera):
# fill (area / enclosing circle) circle 0.87-0.91, hexagon 0.82-0.84; triangle drawn with 3 corners at 4 % of the perimeter.
# Only clear cases are refused: between 0.83 and 0.86 a round piece is accepted as either.
CIRCLE_MIN_FILL = 0.86
HEXAGON_MAX_FILL = 0.83
TRIANGLE_MAX_CORNERS = 4


def shape_filter_fails(shape: str, features: dict) -> bool:
    """True when the outline clearly is not the shape its colour announces (an orange hexagon, a red piece with five corners)."""
    if shape == "circle":
        return features["fill"] < HEXAGON_MAX_FILL
    if shape == "hexagon":
        return features["fill"] > CIRCLE_MIN_FILL
    if shape == "triangle":
        return features.get("corners", 3) > TRIANGLE_MAX_CORNERS
    return False


def refine_outline(image_rgb: np.ndarray, outline_px: np.ndarray, distance: float = COLOUR_DISTANCE, lab=None) -> np.ndarray:
    """The piece's contour from its own colour inside the blob's neighbourhood (never larger than the blob grown by 4 px)."""
    shape = image_rgb.shape[:2]
    blob = np.zeros(shape, np.uint8)
    cv2.fillPoly(blob, [np.round(outline_px).astype(np.int32)], 1)
    core = cv2.erode(blob, np.ones((3, 3), np.uint8), iterations=2)
    if core.sum() < 6:
        core = blob
    if lab is None:
        lab = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    colour = np.median(lab[core.astype(bool)], axis=0)
    near = cv2.dilate(blob, np.ones((9, 9), np.uint8)).astype(bool)
    region = np.zeros(shape, np.uint8)
    region[near] = np.linalg.norm(lab[near] - colour, axis=1) < distance
    region = cv2.morphologyEx(region, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    region = cv2.morphologyEx(region, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    count, labels = cv2.connectedComponents(region)
    best, overlap = None, 0
    for label in range(1, count):
        shared = int(((labels == label) & core.astype(bool)).sum())
        if shared > overlap:
            best, overlap = label, shared
    if best is None:
        return outline_px
    contours, _ = cv2.findContours((labels == best).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    return max(contours, key=cv2.contourArea).reshape(-1, 2).astype(float)


def hue_saturation_of(image_rgb: np.ndarray, outline_px: np.ndarray, hsv=None) -> tuple[float, float]:
    mask = np.zeros(image_rgb.shape[:2], np.uint8)
    cv2.fillPoly(mask, [np.round(outline_px).astype(np.int32)], 1)
    core = cv2.erode(mask, np.ones((3, 3), np.uint8)).astype(bool)
    if core.sum() < 4:
        core = mask.astype(bool)
    hsv = (cv2.cvtColor(image_rgb, cv2.COLOR_RGB2HSV) if hsv is None else hsv)[core]
    return float(np.median(hsv[:, 0])), float(np.median(hsv[:, 1]))


def ring_ratios(image_rgb: np.ndarray, outline_px: np.ndarray, hsv=None) -> tuple[float, float]:
    """(brightness, saturation) of the inside of an outline divided by those of the mat in a ring around it. Lighting cancels out."""
    mask = np.zeros(image_rgb.shape[:2], np.uint8)
    cv2.fillPoly(mask, [np.round(outline_px).astype(np.int32)], 1)
    core = cv2.erode(mask, np.ones((3, 3), np.uint8)).astype(bool)
    if core.sum() < 4:
        core = mask.astype(bool)
    ring = (cv2.dilate(mask, np.ones((29, 29), np.uint8)) > 0) & (cv2.dilate(mask, np.ones((9, 9), np.uint8)) == 0)
    if ring.sum() < 20:
        return 1.0, 1.0
    hsv = (cv2.cvtColor(image_rgb, cv2.COLOR_RGB2HSV) if hsv is None else hsv).astype(float)
    inside, around = np.median(hsv[core], axis=0), np.median(hsv[ring], axis=0)
    return float(inside[2] / max(around[2], 1.0)), float(inside[1] / max(around[1], 1.0))


def star_harmonic(outline_px: np.ndarray, bins: int = 90) -> float:
    """Strength of the 5th harmonic of the outline's radius (relative to its mean) as the angle turns: about 0.1-0.14 for a
    five-pointed star, 0.03 or less for a triangle, hexagon, circle or an irregular blob."""
    points = np.asarray(outline_px, float)
    closed = np.vstack([points, points[:1]])
    dense = np.vstack([np.linspace(a, b, max(2, int(np.linalg.norm(b - a))), endpoint=False) for a, b in zip(closed[:-1], closed[1:])])
    moments = cv2.moments(points.astype(np.float32).reshape(-1, 1, 2))
    if moments["m00"] < 1e-6:
        return 0.0
    offset = dense - np.array([moments["m10"] / moments["m00"], moments["m01"] / moments["m00"]])
    angle = np.arctan2(offset[:, 1], offset[:, 0])
    radius = np.hypot(offset[:, 0], offset[:, 1])
    bin_of = ((angle + np.pi) / (2 * np.pi) * bins).astype(int) % bins
    signature = np.full(bins, np.nan)
    for k in range(bins):
        inside = radius[bin_of == k]
        if len(inside):
            signature[k] = inside.max()
    index = np.arange(bins)
    known = ~np.isnan(signature)
    if known.sum() < bins // 2:
        return 0.0
    signature = np.interp(index, index[known], signature[known], period=bins)
    signature = signature / signature.mean()
    return float(np.abs(np.fft.rfft(signature - signature.mean()))[5] / bins)


def median_value_of(image_rgb: np.ndarray, outline_px: np.ndarray) -> float:
    """Median brightness (HSV value, 0-255) of the inside of an outline."""
    mask = np.zeros(image_rgb.shape[:2], np.uint8)
    cv2.fillPoly(mask, [np.round(outline_px).astype(np.int32)], 1)
    core = cv2.erode(mask, np.ones((3, 3), np.uint8)).astype(bool)
    if core.sum() < 4:
        core = mask.astype(bool)
    return float(np.median(cv2.cvtColor(image_rgb, cv2.COLOR_RGB2HSV)[core][:, 2]))


def is_pale_yellow(hue: float, saturation: float, value: float) -> bool:
    """A yellow piece washed out by light: pale (saturation 20 to 60) but very bright (value 220 or more), hue between 22 and 42."""
    return (PALE_YELLOW_HUE[0] <= hue <= PALE_YELLOW_HUE[1] and PALE_YELLOW_SATURATION[0] <= saturation < PALE_YELLOW_SATURATION[1]
            and value >= PALE_YELLOW_MIN_VALUE)


def colour_family(hue: float, saturation: float) -> str:
    """"orange", "jaune", "vert", "rouge", or "inconnue" for a pale colour or a hue that is none of the four."""
    if saturation < MIN_SATURATION:
        return "inconnue"
    distances = {name: min(abs(hue - ref), 180 - abs(hue - ref)) for name, ref in HUES.items()}
    name = min(distances, key=distances.get)
    return name if distances[name] <= HUE_SPREAD else "inconnue"


def judge(colour: str, area_mm2: float, features: dict, tolerance: float = SIZE_TOLERANCE) -> tuple[str | None, list[str]]:
    """(shape announced by the colour, reasons why the piece is not conform)."""
    shape = SHAPE_OF_COLOUR.get(colour)
    if shape is None:
        return None, ["couleur"]
    reasons = []
    if geometry_class(features) != GEOMETRY_OF_SHAPE[shape] or shape_filter_fails(shape, features):
        reasons.append("forme")
    if abs(area_mm2 / REFERENCE_AREA_MM2[shape] - 1.0) > tolerance:
        reasons.append("taille")
    return shape, reasons


# Where a piece can be taken: the feed zone (the white square on the left) and a margin. The model was trained there and the
# translator learnt there (x 0.04-0.24, y -0.23 to -0.10). Anything else on the mat (cables, the arm, delivered pieces)
# is not a piece to take.
WORK_AREA_M = ((0.0, 0.26), (-0.26, -0.06))
MAT_BOUNDS_M = WORK_AREA_M
SPLIT_MIN_PIXELS = 70      # a hue family must cover this many pixels of a blob to count as a piece of its own
ARM_CLEARANCE_M = 0.05


def hue_families(hsv: np.ndarray) -> np.ndarray:
    """Per pixel: 0 = other, 1..4 = orange, jaune, vert, rouge (nearest reference hue within HUE_SPREAD)."""
    hue = hsv[..., 0].astype(np.float32)
    names = list(HUES)
    distance = np.stack([np.minimum(np.abs(hue - HUES[n]), 180 - np.abs(hue - HUES[n])) for n in names])
    return np.where(distance.min(0) <= HUE_SPREAD, distance.argmin(0) + 1, 0).astype(np.uint8)


def split_by_hue(image_rgb: np.ndarray, outline_px: np.ndarray, hsv=None, families=None) -> list[np.ndarray]:
    """The outlines of the pieces inside a blob: the blob itself, or one outline per hue family when it holds several."""
    mask = np.zeros(image_rgb.shape[:2], np.uint8)
    cv2.fillPoly(mask, [np.round(outline_px).astype(np.int32)], 1)
    hsv = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2HSV) if hsv is None else hsv
    families = hue_families(hsv) if families is None else families
    parts = []
    for index in range(1, len(HUES) + 1):
        part = ((families == index) & (hsv[..., 1] >= MIN_SATURATION) & mask.astype(bool)).astype(np.uint8)
        part = cv2.morphologyEx(part, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
        count, labels, stats, _ = cv2.connectedComponentsWithStats(part)
        for label in range(1, count):
            if stats[label, cv2.CC_STAT_AREA] >= SPLIT_MIN_PIXELS:
                contours, _ = cv2.findContours((labels == label).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
                parts.append(max(contours, key=cv2.contourArea).reshape(-1, 2).astype(float))
    return parts if len(parts) >= 2 else [outline_px]


def analyse(image_rgb: np.ndarray, empty_rgb: np.ndarray, top_camera, base_xy=None, tip_xy=None,
            tolerance: float = SIZE_TOLERANCE, bounds=MAT_BOUNDS_M, ignore_shapes=IGNORED_SHAPES, regions=None,
            rejected: list | None = None) -> list[PieceInfo]:
    """The pieces seen from above, numbered from left to right as the camera shows them, each with its verdict.
    `regions`: the areas (x range, y range, in metres) where a piece counts, instead of `bounds`.
    `rejected`, when given, receives {"x_mm", "y_mm", "reason"} for what was seen but not taken for a piece (to show why a piece is missing)."""
    infos = []

    def inside_work_areas(centre) -> bool:
        if regions is not None:
            return any(a[0][0] < centre[0] < a[0][1] and a[1][0] < centre[1] < a[1][1] for a in regions)
        return bounds is None or (bounds[0][0] < centre[0] < bounds[0][1] and bounds[1][0] < centre[1] < bounds[1][1])

    def reject(centre, reason: str) -> None:
        if rejected is not None:
            rejected.append({"x_mm": round(float(centre[0]) * 1000), "y_mm": round(float(centre[1]) * 1000), "reason": reason})

    image_rgb = match_brightness(image_rgb, empty_rgb)      # lighting different from the empty photo's: shape, size AND colours are read after it
    # Reject unrelated blobs before full-image colour/outline work. Keep the original image
    # and pixel coordinates; no crop changes the illumination map or contour neighbourhood.
    areas = regions if regions is not None else ([] if bounds is None else [bounds])
    boxes = []
    for area in areas:
        xs = np.linspace(*area[0], 9)
        ys = np.linspace(*area[1], 9)
        world = np.array([(x,y,PIECE_TOP_Z) for x in xs for y in ys])
        pixels = top_camera.project(world)
        boxes.append((pixels.min(0)-24, pixels.max(0)+24))
    hsv = lab = families = None
    # Touching pieces make one big, possibly long blob: no size or shape limit here, split_by_hue cuts it.
    for blob in pieces_in_top_view(image_rgb, empty_rgb, top_camera, area=(60, 12000), bounds=None, max_aspect=None):
        if boxes and not any(np.all(blob.outline_px.max(0) >= low) and np.all(blob.outline_px.min(0) <= high) for low,high in boxes):
            continue
        if hsv is None:
            hsv = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2HSV)
            lab = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
            families = hue_families(hsv)
        for part in split_by_hue(image_rgb, blob.outline_px, hsv=hsv, families=families):
            outline = refine_outline(image_rgb, part, lab=lab)
            hue, saturation = hue_saturation_of(image_rgb, outline, hsv=hsv)
            centre = top_camera.backproject_to_plane(outline.mean(0)[None], z=PIECE_TOP_Z)[0, :2]
            pale_yellow = saturation < MIN_SATURATION and is_pale_yellow(hue, saturation, median_value_of(image_rgb, outline))
            if saturation < MIN_SATURATION and not pale_yellow:
                if inside_work_areas(centre):
                    reject(centre, f"couleur trop pâle (saturation {saturation:.0f} sur 60 au moins)")
                continue
            if bounds is not None and not (bounds[0][0] < centre[0] < bounds[0][1] and bounds[1][0] < centre[1] < bounds[1][1]):
                continue
            if regions is not None and not any(area[0][0] < centre[0] < area[0][1] and area[1][0] < centre[1] < area[1][1] for area in regions):
                continue
            if base_xy is not None and tip_xy is not None:
                base, tip = np.asarray(base_xy, float)[:2], np.asarray(tip_xy, float)[:2]
                axis = tip - base
                t = np.clip(np.dot(centre - base, axis) / max(np.dot(axis, axis), 1e-9), 0.0, 1.0)
                if np.linalg.norm(centre - (base + t * axis)) <= ARM_CLEARANCE_M:
                    reject(centre, "trop près du bras")
                    continue                                # along the arm: its cables are saturated too
            area = _polygon_area(top_camera.backproject_to_plane(outline, z=PIECE_TOP_Z)[:, :2]) * 1e6
            if not AREA_RANGE_MM2[0] <= area <= AREA_RANGE_MM2[1]:
                reject(centre, f"surface {area:.0f} mm² hors de 120 à 1500")
                continue
            _, _, width, height = cv2.boundingRect(np.round(outline).astype(np.int32))
            if min(width, height) < MIN_SIDE_PX or max(width, height) > MAX_ELONGATION * min(width, height):
                reject(centre, "trop fin ou trop allongé (ruban, fil)")
                continue                                    # a tape edge or a cable, not a piece
            features = contour_features(outline)
            if features["solidity"] < MIN_SOLIDITY:
                reject(centre, f"trop creux (solidité {features['solidity']:.2f})")
                continue                                    # a winding cable dragged over the mat: no piece is that hollow
            colour = "jaune" if pale_yellow else colour_family(hue, saturation)
            if colour == "vert":                            # the mat is green: only a real star that stands out from it counts
                v_ratio, s_ratio = ring_ratios(image_rgb, outline, hsv=hsv)
                if star_harmonic(outline) < STAR_MIN_HARMONIC or v_ratio < GREEN_MIN_V_RATIO or s_ratio < GREEN_MIN_S_RATIO:
                    reject(centre, "vert sans forme d'étoile ou sans contraste avec le tapis")
                    continue                                # a shadow, a colour fringe or a cable on the mat: not a star, not even a bad one
            shape, reasons = judge(colour, area, features, tolerance)
            if shape in ignore_shapes:
                continue                                    # a shape we do not handle yet: not in the queue
            tip = triangle_apex(outline, top_camera) if shape == "triangle" else None
            orientation = triangle_orientation(outline, top_camera) if shape == "triangle" else None
            infos.append(PieceInfo(0, (float(centre[0]), float(centre[1])), outline, area, shape, colour, not reasons, reasons,
                                   saturation, features["solidity"], features["fill"], tip, orientation_deg=orientation))
    infos.sort(key=lambda info: float(info.outline_px[:, 0].mean()))
    for number, info in enumerate(infos, start=1):
        info.number = number
    return infos
