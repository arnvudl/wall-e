import numpy as np
import pytest

from robot_control.twin.camera import Camera
from robot_control.twin.store import load_twin_cameras, save_twin_cameras


def camera(f):
    return Camera(f=f, k1=0.05, rvec=np.array([3.1, 0.0, 0.01]), tvec=np.array([0.1, -0.2, 0.8]))


def test_cameras_and_layout_survive_a_save_and_load(tmp_path):
    path = tmp_path / "cameras.json"
    layout = {0: (0.0, 0.0, 0.0), 1: (0.553, 0.0, 3.14)}
    save_twin_cameras(path, {"dessus": camera(635.0), "paysage": camera(710.0)}, layout, extra={"note": "test"})

    loaded = load_twin_cameras(path)

    assert set(loaded.cameras) == {"dessus", "paysage"}
    point = np.array([[0.2, -0.1, 0.0]])
    assert np.allclose(loaded.cameras["paysage"].project(point), camera(710.0).project(point))
    assert loaded.layout[1] == pytest.approx((0.553, 0.0, 3.14))
    assert loaded.extra["note"] == "test"


def test_the_pose_of_the_moved_camera_is_the_one_of_the_nearest_earlier_sample(tmp_path):
    path = tmp_path / "cameras.json"
    poses = [
        {"dataset": "CERCLE_V2", "episode": 0, "camera": camera(550.0).to_dict()},
        {"dataset": "CERCLE_V2", "episode": 10, "camera": camera(551.0).to_dict()},
        {"dataset": "HEX_V2", "episode": 0, "camera": camera(552.0).to_dict()},
    ]
    save_twin_cameras(path, {"dessus": camera(635.0)}, {0: (0.0, 0.0, 0.0)}, moved_poses=poses)

    twin = load_twin_cameras(path)

    assert twin.moved_camera("CERCLE_V2", 14).f == pytest.approx(551.0)
    assert twin.moved_camera("CERCLE_V2", 3).f == pytest.approx(550.0)
    assert twin.moved_camera("HEX_V2", 59).f == pytest.approx(552.0)
    with pytest.raises(KeyError):
        twin.moved_camera("STAR_V2", 0)
