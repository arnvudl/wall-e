import numpy as np
import pytest

from robot_control.twin.camera import Camera, triangulate


def look_at(position, target, up=(0.0, 0.0, 1.0)):
    """rvec/tvec of a camera at `position` looking at `target` (world z up)."""
    import cv2

    position, target, up = (np.asarray(v, float) for v in (position, target, up))
    z = target - position
    z /= np.linalg.norm(z)
    x = np.cross(z, up)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    rotation = np.stack([x, y, z])
    return cv2.Rodrigues(rotation)[0].ravel(), -rotation @ position


def make_camera(position, target, f=600.0, k1=0.0):
    rvec, tvec = look_at(position, target)
    return Camera(f=f, k1=k1, rvec=rvec, tvec=tvec)


def test_the_centre_is_where_the_camera_was_put():
    camera = make_camera((0.2, -0.5, 0.3), (0.2, 0.0, 0.0))
    assert np.allclose(camera.centre, (0.2, -0.5, 0.3))


def test_the_look_at_target_projects_to_the_image_centre():
    camera = make_camera((0.2, -0.5, 0.3), (0.1, 0.0, 0.0))
    assert np.allclose(camera.project(np.array([[0.1, 0.0, 0.0]])), [[320.0, 180.0]], atol=1e-6)


@pytest.mark.parametrize("k1", [0.0, 0.06, -0.04])
def test_a_pixel_goes_back_to_the_table_point_it_came_from(k1):
    camera = make_camera((0.1, -0.6, 0.27), (0.2, 0.0, 0.0), f=700.0, k1=k1)
    points = np.array([[0.0, 0.0, 0.0], [0.3, 0.1, 0.0], [0.5, -0.2, 0.0], [0.15, 0.25, 0.0]])
    assert np.allclose(camera.backproject_to_plane(camera.project(points)), points, atol=1e-7)


def test_back_projection_can_target_a_plane_above_the_table():
    camera = make_camera((0.1, -0.6, 0.5), (0.2, 0.0, 0.0))
    points = np.array([[0.2, 0.05, 0.03], [0.25, 0.0, 0.03]])
    assert np.allclose(camera.backproject_to_plane(camera.project(points), z=0.03), points, atol=1e-7)


def test_three_views_find_a_point_in_the_air():
    cameras = [
        make_camera((0.2, -0.1, 0.86), (0.2, 0.0, 0.0), f=635.0, k1=0.02),
        make_camera((-0.14, -0.33, 0.20), (0.2, 0.0, 0.0), f=551.0, k1=0.05),
        make_camera((0.09, -0.67, 0.27), (0.2, 0.0, 0.0), f=710.0, k1=0.07),
    ]
    point = np.array([0.22, -0.08, 0.06])
    found = triangulate([(camera, camera.project(point[None])[0]) for camera in cameras])
    assert np.allclose(found, point, atol=1e-7)


def test_triangulation_needs_two_views():
    camera = make_camera((0.2, -0.1, 0.86), (0.2, 0.0, 0.0))
    with pytest.raises(ValueError):
        triangulate([(camera, np.array([320.0, 180.0]))])


def test_a_camera_survives_a_round_trip_through_json_data():
    camera = make_camera((0.1, -0.6, 0.27), (0.2, 0.0, 0.0), f=710.0, k1=0.07)
    again = Camera.from_dict(camera.to_dict())
    point = np.array([[0.3, -0.1, 0.0]])
    assert np.allclose(again.project(point), camera.project(point))
