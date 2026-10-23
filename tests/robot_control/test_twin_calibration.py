import cv2
import numpy as np

from robot_control.twin.calibration import (
    MatExtent,
    fit_top_camera,
    marker_corners_world,
    orthophoto,
    pose_from_markers,
    refine_side_camera,
    warp_plane_to_camera,
)
from robot_control.twin.camera import Camera
from tests.robot_control.test_twin_camera import look_at

LAYOUT = {0: (0.0, 0.0, 0.0), 1: (0.553, 0.0, np.pi), 2: (0.002, -0.375, 0.007), 3: (0.556, -0.377, 1.586)}
EXTENT = MatExtent(x0=-0.12, x1=0.68, y0=-0.50, y1=0.12)


def top_camera(tilt_deg=0.3):
    rvec, tvec = look_at((0.18, -0.19, 0.86), (0.18, -0.19, 0.0), up=(0.0, 1.0, 0.0))
    camera = Camera(f=635.0, k1=0.02, rvec=rvec, tvec=tvec)
    rotation = cv2.Rodrigues(np.array([np.radians(tilt_deg), 0.0, 0.0]))[0] @ camera.rotation
    return Camera(f=635.0, k1=0.02, rvec=cv2.Rodrigues(rotation)[0].ravel(), tvec=camera.tvec)


def observed_corners(camera, layout=LAYOUT):
    return {i: camera.project(corners) for i, corners in marker_corners_world(layout).items()}


def texture(extent, seed=3):
    """A mat-like random texture, one pixel per millimetre."""
    rng = np.random.default_rng(seed)
    height, width = extent.shape
    base = rng.random((height // 6 + 1, width // 6 + 1)).astype(np.float32)
    big = cv2.resize(base, (width, height), interpolation=cv2.INTER_CUBIC)
    fine = cv2.GaussianBlur(rng.random((height, width)).astype(np.float32), (0, 0), 2.5)
    image = (255 * (0.6 * big + 0.8 * (fine - fine.mean()) / fine.std() * 0.15 + 0.2)).clip(0, 255).astype(np.uint8)
    for x in range(0, width, 50):
        cv2.line(image, (x, 0), (x, height), 255, 2)
    for y in range(0, height, 50):
        cv2.line(image, (0, y), (width, y), 0, 2)
    return cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)


def test_the_marker_corners_have_the_printed_size():
    corners = marker_corners_world(LAYOUT, side=0.05)
    assert np.allclose(np.linalg.norm(corners[2][0] - corners[2][1]), 0.05)
    assert np.allclose(corners[0][:, 2], 0.0)


def test_the_top_camera_is_recovered_from_the_marker_corners():
    truth = top_camera()
    result = fit_top_camera(observed_corners(truth), height=0.86)
    assert abs(result.camera.f - truth.f) / truth.f < 0.005
    assert np.allclose(result.camera.centre, truth.centre, atol=0.002)
    for marker, (x, y, _) in LAYOUT.items():
        assert np.allclose(result.layout[marker][:2], (x, y), atol=0.001)
    assert result.rms_px < 0.05


def test_the_fit_is_not_thrown_off_by_pixel_noise():
    truth = top_camera()
    rng = np.random.default_rng(0)
    noisy = {i: pts + rng.normal(0, 0.3, pts.shape) for i, pts in observed_corners(truth).items()}
    result = fit_top_camera(noisy, height=0.86)
    assert abs(result.camera.f - truth.f) / truth.f < 0.03
    assert np.allclose(result.camera.centre[:2], truth.centre[:2], atol=0.006)


def test_the_top_view_of_a_plane_reproduces_the_plane():
    camera = top_camera()
    plane = texture(EXTENT)
    seen = warp_plane_to_camera(plane, EXTENT, camera)             # what the top camera sees
    back = orthophoto(seen, camera, EXTENT)                         # and the metric view built from it
    inner = (slice(60, -60), slice(60, -60))
    a = cv2.cvtColor(back, cv2.COLOR_BGR2GRAY)[inner].astype(float)
    b = cv2.cvtColor(plane, cv2.COLOR_BGR2GRAY)[inner].astype(float)
    mask = a > 0
    assert np.corrcoef(a[mask], b[mask])[0, 1] > 0.9


def test_a_side_camera_is_found_from_one_marker_then_refined_on_the_mat():
    top = top_camera()
    plane = texture(EXTENT)
    rvec, tvec = look_at((0.09, -0.67, 0.27), (0.2, -0.1, 0.0))
    truth = Camera(f=710.0, k1=0.07, rvec=rvec, tvec=tvec)
    side_image = warp_plane_to_camera(plane, EXTENT, truth)
    ortho = orthophoto(warp_plane_to_camera(plane, EXTENT, top), top, EXTENT)

    start = Camera(f=635.0, k1=0.0, rvec=truth.rvec + [0.006, -0.004, 0.003], tvec=truth.tvec + [0.012, -0.01, 0.008])
    refined = refine_side_camera(side_image, ortho, EXTENT, start)

    assert abs(refined.camera.f - truth.f) / truth.f < 0.02
    assert np.linalg.norm(refined.camera.centre - truth.centre) < 0.004
    assert refined.median_px < 1.0 and refined.inliers > 60


def test_the_pose_from_markers_uses_every_visible_corner():
    rvec, tvec = look_at((0.09, -0.67, 0.27), (0.2, -0.1, 0.0))
    truth = Camera(f=635.0, k1=0.0, rvec=rvec, tvec=tvec)
    corners = {i: pts for i, pts in observed_corners(truth).items() if i in (0, 2)}
    camera = pose_from_markers(corners, LAYOUT, f=635.0)
    assert np.linalg.norm(camera.centre - truth.centre) < 1e-4


def test_the_grid_pitch_of_a_metric_top_view_is_measured():
    from robot_control.twin.calibration import grid_pitch_mm

    for mm_per_px, lines_every_px in ((1.0, 10), (0.5, 20), (1.0, 10.4)):
        plane = np.full((300, 400, 3), (70, 100, 40), np.uint8)
        for k in range(int(400 / lines_every_px)):
            plane[:, int(round(k * lines_every_px))] = (160, 200, 190)
        for k in range(int(300 / lines_every_px)):
            plane[int(round(k * lines_every_px)), :] = (160, 200, 190)
        expected = lines_every_px * mm_per_px
        assert abs(grid_pitch_mm(plane, mm_per_px) - expected) < 0.1 * expected / 10 + 0.05
