"""Calibrate the cameras of the cell from the four ArUco markers and the mat, without a checkerboard.

1. The top camera sees the four markers (known size, coplanar on the mat). The markers' layout on the mat is
   not known in advance: it is fitted together with the camera (focal, one distortion term, pose). The camera
   height above the table, measured by hand, fixes the metric scale of the focal length.
2. A metric top view of the mat (1 px = 1 mm) is built from the top camera.
3. A side camera starts from the pose that its visible markers give, then is refined on thousands of mat
   points: the metric top view is warped into the side image with the current guess, SIFT matches that stay
   close to where they should be give correspondences (world point, pixel), and the focal, distortion and
   pose are re-fitted with a robust loss. Things that rise above the mat (arm, pieces, box) do not match and
   are rejected.

World frame: see camera.py.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np
from scipy.optimize import least_squares

from robot_control.twin.camera import IMAGE_HEIGHT, IMAGE_WIDTH, Camera

# The markers were printed from a 50 mm PDF but measure 48 mm on paper (printer scaling): the grid of the mat, printed to
# the millimetre (a big square is 5 cm), reads 10.4 mm on a 50 mm marker scale, i.e. the markers are 4 % smaller.
MARKER_SIDE_M = 0.048
_DICTIONARY = cv2.aruco.DICT_4X4_50
# Corners of a marker in its own frame, in the order OpenCV reports them (top-left, top-right, ...).
_MARKER_CORNERS = np.array([[-1, 1], [1, 1], [1, -1], [-1, -1]], float) / 2


@dataclass(frozen=True)
class MatExtent:
    """The part of the table plane shown by a metric top view, and its resolution."""

    x0: float = -0.115
    x1: float = 0.65
    y0: float = -0.48
    y1: float = 0.115
    mm_per_px: float = 1.0

    @property
    def shape(self) -> tuple[int, int]:
        step = self.mm_per_px / 1000
        return round((self.y1 - self.y0) / step), round((self.x1 - self.x0) / step)

    def pixel_to_world(self, columns, rows):
        step = self.mm_per_px / 1000
        return self.x0 + (np.asarray(columns, float) + 0.5) * step, self.y1 - (np.asarray(rows, float) + 0.5) * step

    def world_to_pixel(self, x, y):
        step = self.mm_per_px / 1000
        return (np.asarray(x, float) - self.x0) / step - 0.5, (self.y1 - np.asarray(y, float)) / step - 0.5


def marker_corners_world(layout: dict[int, tuple[float, float, float]], side: float = MARKER_SIDE_M) -> dict[int, np.ndarray]:
    """`layout`: marker id -> (x, y, yaw) of its centre on the mat. Returns id -> 4 x 3 corners (z = 0)."""
    corners = {}
    for marker, (x, y, yaw) in layout.items():
        rotation = np.array([[np.cos(yaw), -np.sin(yaw)], [np.sin(yaw), np.cos(yaw)]])
        xy = side * _MARKER_CORNERS @ rotation.T + [x, y]
        corners[marker] = np.c_[xy, np.zeros(4)]
    return corners


def detect_markers(image: np.ndarray) -> dict[int, np.ndarray]:
    """ArUco id -> 4 x 2 corner pixels (sub-pixel), for the markers found in the image."""
    parameters = cv2.aruco.DetectorParameters()
    parameters.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    detector = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(_DICTIONARY), parameters)
    corners, ids, _ = detector.detectMarkers(image)
    if ids is None:
        return {}
    return {int(i): c.reshape(4, 2) for c, i in zip(corners, ids.ravel())}


@dataclass(frozen=True)
class TopFit:
    camera: Camera
    layout: dict[int, tuple[float, float, float]]
    rms_px: float


def fit_top_camera(
    observed: dict[int, np.ndarray],
    height: float,
    side: float = MARKER_SIDE_M,
    size: tuple[int, int] = (IMAGE_WIDTH, IMAGE_HEIGHT),
    reference_marker: int = 0,
) -> TopFit:
    """Camera looking down at the mat, from the corner pixels of the markers it sees (id -> 4 x 2).

    Marker `reference_marker` is the origin of the world. `height` is the measured height of the camera above
    the table (m): it turns the apparent size of the markers into a focal length."""
    width, image_height = size
    others = sorted(set(observed) - {reference_marker})
    centres = {m: np.asarray(observed[m], float).mean(0) for m in observed}
    edge = np.mean([np.linalg.norm(observed[m][0] - observed[m][1]) for m in observed])
    f0 = edge * height / side

    def layout_from(params):
        layout = {reference_marker: (0.0, 0.0, 0.0)}
        for index, marker in enumerate(others):
            layout[marker] = tuple(params[8 + 3 * index: 11 + 3 * index])
        return layout

    start = np.zeros(8 + 3 * len(others))
    start[0], start[2:5] = f0, [np.pi, 0.0, 0.0]  # looking straight down: image x = world x, image y = -world y
    u, v = (centres[reference_marker] - [width / 2, image_height / 2]) / f0
    start[5:8] = [u * height, v * height, height]
    for index, marker in enumerate(others):
        delta = (centres[marker] - centres[reference_marker]) / f0 * height
        edge_vector = observed[marker][1] - observed[marker][0]
        start[8 + 3 * index: 11 + 3 * index] = [delta[0], -delta[1], np.arctan2(-edge_vector[1], edge_vector[0])]

    ids = [reference_marker, *others]
    pixels = np.concatenate([np.asarray(observed[m], float) for m in ids])

    def camera_from(params):
        return Camera(f=params[0], k1=params[1], rvec=params[2:5], tvec=params[5:8], width=width, height=image_height)

    def residual(params):
        camera = camera_from(params)
        world = marker_corners_world(layout_from(params), side)
        errors = (camera.project(np.concatenate([world[m] for m in ids])) - pixels).ravel()
        return np.concatenate([errors, [(camera.centre[2] - height) * 500.0]])  # 1 mm of height ~ 0.5 px

    solution = least_squares(residual, start, method="lm", x_scale="jac")
    errors = residual(solution.x)[:-1]
    return TopFit(camera_from(solution.x), layout_from(solution.x), float(np.sqrt((errors**2).mean())))


def pose_from_markers(
    observed: dict[int, np.ndarray],
    layout: dict[int, tuple[float, float, float]],
    f: float,
    size: tuple[int, int] = (IMAGE_WIDTH, IMAGE_HEIGHT),
) -> Camera:
    """First guess of a camera from the markers it sees, with an assumed focal length and no distortion."""
    world = marker_corners_world(layout)
    object_points = np.concatenate([world[m] for m in observed])
    image_points = np.concatenate([np.asarray(observed[m], float) for m in observed])
    matrix = np.array([[f, 0, size[0] / 2], [0, f, size[1] / 2], [0, 0, 1.0]])
    flags = cv2.SOLVEPNP_IPPE if len(observed) == 1 else cv2.SOLVEPNP_ITERATIVE
    ok, rvec, tvec = cv2.solvePnP(object_points, image_points, matrix, None, flags=flags)
    if not ok:
        raise ValueError("Pose impossible à partir des marqueurs visibles.")
    return Camera(f=f, k1=0.0, rvec=rvec.ravel(), tvec=tvec.ravel(), width=size[0], height=size[1])


def orthophoto(image: np.ndarray, camera: Camera, extent: MatExtent) -> np.ndarray:
    """Metric top view of the mat plane (z = 0) built from the image of a camera."""
    height, width = extent.shape
    columns, rows = np.meshgrid(np.arange(width), np.arange(height))
    x, y = extent.pixel_to_world(columns, rows)
    pixels = camera.project(np.stack([x.ravel(), y.ravel(), np.zeros(x.size)], 1))
    map_x = pixels[:, 0].reshape(height, width).astype(np.float32)
    map_y = pixels[:, 1].reshape(height, width).astype(np.float32)
    return cv2.remap(image, map_x, map_y, cv2.INTER_LINEAR, borderValue=0)


def warp_plane_to_camera(plane: np.ndarray, extent: MatExtent, camera: Camera) -> np.ndarray:
    """What `camera` would see of a metric top view of the mat (black outside it)."""
    columns, rows = np.meshgrid(np.arange(camera.width), np.arange(camera.height))
    pixels = np.stack([columns.ravel(), rows.ravel()], 1).astype(float)
    world = camera.backproject_to_plane(pixels)
    plane_x, plane_y = extent.world_to_pixel(world[:, 0], world[:, 1])
    map_x = plane_x.reshape(camera.height, camera.width).astype(np.float32)
    map_y = plane_y.reshape(camera.height, camera.width).astype(np.float32)
    return cv2.remap(plane, map_x, map_y, cv2.INTER_LINEAR, borderValue=0)


@dataclass(frozen=True)
class SideFit:
    camera: Camera
    median_px: float
    inliers: int


def _matches(image, plane, extent, camera, gate):
    """Mat points (world) and the pixels of the image where they really are, near where `camera` expects them."""
    sift = cv2.SIFT_create(8000)
    warped = warp_plane_to_camera(plane, extent, camera)
    mask = (warped.sum(2) > 0).astype(np.uint8) * 255 if warped.ndim == 3 else (warped > 0).astype(np.uint8) * 255
    gray = lambda im: cv2.cvtColor(im, cv2.COLOR_BGR2GRAY) if im.ndim == 3 else im  # noqa: E731
    key_warped, desc_warped = sift.detectAndCompute(gray(warped), mask)
    key_real, desc_real = sift.detectAndCompute(gray(image), None)
    if desc_warped is None or desc_real is None or len(key_warped) < 8 or len(key_real) < 8:
        return np.zeros((0, 3)), np.zeros((0, 2))
    expected, found = [], []
    for pair in cv2.BFMatcher().knnMatch(desc_warped, desc_real, k=2):
        if len(pair) < 2:
            continue
        best, second = pair
        a, b = np.array(key_warped[best.queryIdx].pt), np.array(key_real[best.trainIdx].pt)
        if best.distance < 0.85 * second.distance and np.linalg.norm(a - b) < gate:
            expected.append(a)
            found.append(b)
    if not expected:
        return np.zeros((0, 3)), np.zeros((0, 2))
    return camera.backproject_to_plane(np.array(expected)), np.array(found)


def refine_side_camera(
    image: np.ndarray,
    ortho: np.ndarray,
    extent: MatExtent,
    camera: Camera,
    markers: tuple[dict[int, tuple[float, float, float]], dict[int, np.ndarray]] | None = None,
    iterations: int = 4,
    fix_focal: bool = False,
) -> SideFit:
    """Refine focal, distortion and pose of a side camera on the mat. `markers`: (layout, observed corners) to
    add the ArUco corners (very precise) to the mat points."""
    marker_world, marker_pixels = np.zeros((0, 3)), np.zeros((0, 2))
    if markers:
        layout, observed = markers
        world = marker_corners_world(layout)
        ids = [m for m in observed if m in world]
        if ids:
            marker_world = np.repeat(np.concatenate([world[m] for m in ids]), 6, 0)
            marker_pixels = np.repeat(np.concatenate([np.asarray(observed[m], float) for m in ids]), 6, 0)

    current = camera
    gate = 14.0
    median, inliers = float("inf"), 0
    for _ in range(iterations):
        world, pixels = _matches(image, ortho, extent, current, gate)
        world, pixels = np.vstack([world, marker_world]), np.vstack([pixels, marker_pixels])
        if len(world) < 8:
            break

        def build(params, base=current):
            return Camera(
                f=base.f if fix_focal else params[0],
                k1=params[1],
                rvec=params[2:5],
                tvec=params[5:8],
                width=base.width,
                height=base.height,
            )

        def residual(params):
            return (build(params).project(world) - pixels).ravel()

        start = np.r_[current.f, current.k1, np.asarray(current.rvec, float), np.asarray(current.tvec, float)]
        solution = least_squares(residual, start, loss="soft_l1", f_scale=1.5, x_scale="jac")
        current = build(solution.x)
        errors = np.linalg.norm(residual(solution.x).reshape(-1, 2), axis=1)
        median, inliers = float(np.median(errors)), int((errors < 2.0).sum())
        gate = max(4.0, gate * 0.6)
    return SideFit(current, median, inliers)


def grid_pitch_mm(top_view: np.ndarray, mm_per_px: float = 1.0) -> float:
    """Spacing of the fine grid of the mat (mm), from a metric top view: a check of the metric scale (the grid of a
    cutting mat is printed to the millimetre, an ArUco marker is printed at whatever scale the printer applied)."""
    gray = cv2.cvtColor(top_view, cv2.COLOR_BGR2GRAY).astype(float) if top_view.ndim == 3 else top_view.astype(float)

    def fundamental(profile: np.ndarray) -> tuple[float, float]:
        profile = profile - np.convolve(profile, np.ones(41) / 41, "same")
        profile = profile[20:-20] * np.hanning(len(profile) - 40)
        size = 1 << 16
        spectrum = np.abs(np.fft.rfft(profile, size))
        frequencies = np.fft.rfftfreq(size)
        low, high = 1 / (15.0 / mm_per_px), 1 / (7.0 / mm_per_px)       # a fine grid of 7 to 15 mm (not its harmonics)
        band = (frequencies > low) & (frequencies < high)
        peak = np.argmax(np.where(band, spectrum, 0))
        return 1 / frequencies[peak] * mm_per_px, spectrum[peak]

    across = fundamental(gray.mean(0))
    down = fundamental(gray.mean(1))
    return across[0] if across[1] >= down[1] else down[0]
