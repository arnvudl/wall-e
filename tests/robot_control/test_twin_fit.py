import cv2
import numpy as np

from robot_control.twin.camera import Camera
from robot_control.twin.fit import silhouette_loss, undistort, white_mask
from tests.robot_control.test_twin_camera import look_at


def test_the_loss_is_zero_for_identical_silhouettes_and_one_for_disjoint_ones():
    a = np.zeros((10, 10), bool); a[2:5, 2:5] = True
    b = np.zeros((10, 10), bool); b[6:9, 6:9] = True
    none = np.zeros((10, 10), bool)
    assert silhouette_loss(a, a, none) == 0.0
    assert silhouette_loss(a, b, none) == 1.0


def test_pixels_that_are_excluded_do_not_count():
    a = np.zeros((10, 10), bool); a[2:5, 2:5] = True
    b = a.copy(); b[2:5, 4] = False; b[8, 8] = True        # differs only on column 4 and on one far pixel
    exclude = np.zeros((10, 10), bool); exclude[:, 4] = True; exclude[8, 8] = True
    assert silhouette_loss(a, b, exclude) == 0.0


def test_white_pixels_are_found_and_green_ones_are_not():
    image = np.zeros((4, 4, 3), np.uint8); image[...] = (40, 90, 30)       # dark green mat (BGR)
    image[1, 1] = (235, 235, 235)                                          # white
    mask = white_mask(image)
    assert mask[1, 1] and mask.sum() == 1


def test_undistorting_brings_a_point_to_its_ideal_pinhole_pixel():
    rvec, tvec = look_at((0.1, -0.6, 0.27), (0.2, -0.05, 0.0))
    camera = Camera(f=700.0, k1=0.08, rvec=rvec, tvec=tvec)
    point = np.array([[0.45, 0.02, 0.0]])
    distorted = camera.project(point)[0]
    image = np.zeros((360, 640), np.uint8)
    cv2.circle(image, tuple(int(round(v)) for v in distorted), 2, 255, -1)

    flat = undistort(image, camera)

    ys, xs = np.nonzero(flat)
    camera_point = point @ camera.rotation.T + camera.tvec
    ideal = np.array([700.0 * camera_point[0, 0] / camera_point[0, 2] + 320, 700.0 * camera_point[0, 1] / camera_point[0, 2] + 180])
    assert np.allclose([xs.mean(), ys.mean()], ideal, atol=1.0)


def test_distorting_then_undistorting_gives_the_picture_back():
    from robot_control.twin.fit import distort

    rvec, tvec = look_at((0.1, -0.6, 0.27), (0.2, -0.05, 0.0))
    camera = Camera(f=700.0, k1=0.08, rvec=rvec, tvec=tvec)
    rng = np.random.default_rng(0)
    ideal = cv2.GaussianBlur(rng.integers(0, 255, (360, 640, 3), dtype=np.uint8), (0, 0), 3)
    back = undistort(distort(ideal, camera), camera)
    inner = (slice(60, -60), slice(80, -80))
    assert np.abs(back[inner].astype(int) - ideal[inner].astype(int)).mean() < 2.0


def test_a_point_ends_up_at_its_distorted_pixel_in_a_rendered_pinhole_picture():
    from robot_control.twin.fit import distort

    rvec, tvec = look_at((0.1, -0.6, 0.27), (0.2, -0.05, 0.0))
    camera = Camera(f=700.0, k1=0.08, rvec=rvec, tvec=tvec)
    point = np.array([[0.45, 0.02, 0.0]])
    camera_point = point @ camera.rotation.T + camera.tvec
    ideal_pixel = 700.0 * camera_point[0, :2] / camera_point[0, 2] + [320, 180]
    ideal = np.zeros((360, 640), np.uint8)
    cv2.circle(ideal, tuple(int(round(v)) for v in ideal_pixel), 2, 255, -1)

    ys, xs = np.nonzero(distort(ideal, camera))

    assert np.allclose([xs.mean(), ys.mean()], camera.project(point)[0], atol=1.0)
