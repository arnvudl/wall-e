"""The MuJoCo twin must put things where the calibration says, as seen by each camera. Needs MuJoCo and the SO-101 model
(robot_control_data/so101_model_src, see CHANGELOG): the tests are skipped on a PC that does not have them."""

import json

import numpy as np
import pytest

mujoco = pytest.importorskip("mujoco")

from robot_control.twin.calibration import detect_markers, marker_corners_world  # noqa: E402
from robot_control.twin.scene import SCENE_FILE, load_scene  # noqa: E402
from robot_control.twin.sim import ARM_FILE, CAMERAS_FILE, MODEL_DIR, TwinSim  # noqa: E402
from robot_control.twin.store import load_twin_cameras  # noqa: E402

pytestmark = pytest.mark.skipif(not (MODEL_DIR / "so101_new_calib.xml").is_file(), reason="modèle du SO-101 absent")


@pytest.fixture(scope="module")
def sim(tmp_path_factory):
    return TwinSim(work_dir=tmp_path_factory.mktemp("twin_sim"))


def test_the_markers_are_seen_where_the_calibration_puts_them(sim):
    scene, cameras = load_scene(SCENE_FILE), load_twin_cameras(CAMERAS_FILE).cameras
    layout = {m["id"]: (m["x"], m["y"], m["yaw"]) for m in scene["markers"]}
    expected = {i: cameras["dessus"].project(c) for i, c in marker_corners_world(layout, side=scene["markers"][0]["size"]).items()}
    found = detect_markers(sim.render()["dessus"])
    assert set(found) == {0, 1, 2, 3}
    for marker, corners in found.items():
        assert np.abs(corners - expected[marker]).max() < 2.0, marker


def test_the_low_camera_sees_its_markers_where_the_calibration_puts_them(sim):
    scene, cameras = load_scene(SCENE_FILE), load_twin_cameras(CAMERAS_FILE).cameras
    layout = {m["id"]: (m["x"], m["y"], m["yaw"]) for m in scene["markers"]}
    corners = marker_corners_world(layout, side=scene["markers"][0]["size"])
    found = detect_markers(sim.render()["paysage"])
    assert {0, 2} <= set(found)
    for marker, seen in found.items():
        assert np.abs(seen - cameras["paysage"].project(corners[marker])).max() < 3.0, marker


def test_the_pc_camera_has_a_marker_where_the_calibration_says(sim):
    """In the PC camera the marker 0 is cut by the edge of the image, which the detector refuses: check the pixels."""
    scene, cameras = load_scene(SCENE_FILE), load_twin_cameras(CAMERAS_FILE).cameras
    marker = next(m for m in scene["markers"] if m["id"] == 0)
    centre = cameras["pc"].project(np.array([[marker["x"], marker["y"], 0.0]]))[0]
    image = sim.render()["pc"]
    column, row = int(round(centre[0])), int(round(centre[1]))
    around = image[row - 4:row + 5, column - 4:column + 5].astype(float).mean()
    plain_mat = image[row - 60:row - 40, column + 80:column + 100].astype(float).mean()
    assert around < 200 and abs(around - plain_mat) > 5                       # not the white table, not the plain mat: the marker


def test_the_tool_point_is_where_the_page_and_the_fit_put_it(sim):
    arm = json.loads(ARM_FILE.read_text(encoding="utf-8"))
    sim.set_state([0, 0, 0, 0, 0, 0])
    at_zero = sim.tool_point()
    sim.set_state([20, 10, -15, 30, 0, 5])
    assert np.linalg.norm(sim.tool_point() - at_zero) > 0.05            # moving the joints moves the tool
    sim.set_state([0, 0, 0, 0, 0, 0])
    assert np.allclose(sim.tool_point(), at_zero)
    assert arm["x_m"] - 0.4 < sim.tool_point()[0] < arm["x_m"] + 0.4


def test_the_joint_values_read_back_are_the_ones_that_were_set(sim):
    values = [12.0, -30.0, 25.0, 40.0, -10.0, 20.0]
    sim.set_state(values)
    assert np.allclose(sim.state(), values, atol=1e-6)


def test_every_camera_gives_a_640_by_360_colour_image(sim):
    for name, image in sim.render().items():
        assert image.shape == (360, 640, 3) and image.dtype == np.uint8, name
