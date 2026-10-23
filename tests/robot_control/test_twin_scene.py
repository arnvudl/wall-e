import cv2
import numpy as np

from robot_control.twin.scene import (
    SCENE_FILE,
    grid_lines,
    grid_area,
    load_scene,
    marker_texture,
    mat_texture,
    write_scene_assets,
)


def test_the_measured_cell_is_described_completely():
    scene = load_scene(SCENE_FILE)
    for key in ("table", "mat", "markers", "tapes", "box", "pieces"):
        assert scene[key]
    assert {m["id"] for m in scene["markers"]} == {0, 1, 2, 3}


def test_everything_that_lies_on_the_mat_is_inside_it():
    scene = load_scene(SCENE_FILE)
    (x0, x1), (y0, y1) = scene["mat"]["x"], scene["mat"]["y"]
    for m in scene["markers"]:
        half = m["size"] / 2 + m["border"]
        assert x0 <= m["x"] - half and m["x"] + half <= x1 and y0 <= m["y"] - half and m["y"] + half <= y1
    for t in scene["tapes"]:
        assert x0 <= t["x"][0] < t["x"][1] <= x1 and y0 <= t["y"][0] < t["y"][1] <= y1
    (bx0, bx1), (by0, by1) = scene["box"]["x"], scene["box"]["y"]
    assert x0 <= bx0 < bx1 <= x1 and y0 <= by0 < by1 <= y1
    assert scene["table"]["x"][0] < x0 and x1 < scene["table"]["x"][1]


def test_grid_lines_follow_the_printed_pitch_with_a_major_line_every_five():
    scene = load_scene(SCENE_FILE)
    xs = grid_lines(scene["mat"], "x")
    steps = np.diff([x for x, _ in xs])
    assert np.allclose(steps, scene["mat"]["grid_minor"], atol=1e-9)
    majors = [x for x, major in xs if major]
    assert np.allclose(np.diff(majors), 5 * scene["mat"]["grid_minor"], atol=1e-9)


def test_the_mat_texture_has_its_lines_where_they_should_be():
    scene = load_scene(SCENE_FILE)
    mat = scene["mat"]
    px_per_mm = 3
    texture = mat_texture(mat, px_per_mm)
    width_mm, height_mm = (mat["x"][1] - mat["x"][0]) * 1000, (mat["y"][1] - mat["y"][0]) * 1000
    assert texture.shape[:2] == (round(height_mm * px_per_mm), round(width_mm * px_per_mm))
    gray = texture.mean(2)
    x_line = next(x for x, major in grid_lines(mat, "x") if not major)
    column = int(round((x_line - mat["x"][0]) * 1000 * px_per_mm))
    on_line = gray[400:800, column - 1:column + 2].mean()
    between = gray[400:800, column + int(5 * px_per_mm) - 1:column + int(5 * px_per_mm) + 2].mean()
    assert on_line > between + 20


def test_a_marker_texture_is_a_readable_aruco_with_its_white_border():
    texture = marker_texture(2, size_mm=48, border_mm=8, px_per_mm=8)
    assert texture.shape[:2] == (64 * 8, 64 * 8)
    border = texture[:60, :].mean()
    assert border > 240                                                     # white border
    detector = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50), cv2.aruco.DetectorParameters())
    _, ids, _ = detector.detectMarkers(texture)
    assert ids is not None and int(ids.ravel()[0]) == 2


def test_the_assets_are_written_for_the_page(tmp_path):
    scene = load_scene(SCENE_FILE)
    write_scene_assets(scene, tmp_path)
    assert (tmp_path / "mat.png").is_file()
    assert all((tmp_path / f"marker_{i}.png").is_file() for i in range(4))


def test_the_grid_stops_at_the_outer_edge_of_the_marker_squares():
    """The markers were glued into the corners of the printed grid: outside them the mat is plain."""
    scene = load_scene(SCENE_FILE)
    area = grid_area(scene)
    for m in scene["markers"]:
        half = m["size"] / 2 + m["border"]
        assert area["x"][0] <= m["x"] - half + 1e-9 and m["x"] + half <= area["x"][1] + 1e-9
        assert area["y"][0] <= m["y"] - half + 1e-9 and m["y"] + half <= area["y"][1] + 1e-9
    assert area["x"][0] == min(m["x"] - m["size"] / 2 - m["border"] for m in scene["markers"])
    assert area["y"][1] == max(m["y"] + m["size"] / 2 + m["border"] for m in scene["markers"])


def test_the_mat_texture_has_a_plain_margin_outside_the_grid_area():
    scene = load_scene(SCENE_FILE)
    mat, area = scene["mat"], grid_area(scene)
    px_per_mm = 3
    texture = mat_texture(mat, px_per_mm, area)
    gray = texture.mean(2)
    margin_columns = int((area["x"][0] - mat["x"][0]) * 1000 * px_per_mm) - 2
    assert margin_columns > 10
    assert gray[200:1000, :margin_columns].std() < 1.0                     # plain: no grid line in the margin
    inside = gray[200:1000, margin_columns + 30:margin_columns + 330]
    assert inside.std() > 5                                                  # grid lines inside


def test_the_zones_are_bounded_by_the_printed_lines_not_by_the_tape():
    scene = load_scene(SCENE_FILE)
    xs = [x for x, major in grid_lines(scene["mat"], "x") if major]
    ys = [y for y, major in grid_lines(scene["mat"], "y") if major]
    for name, zone in scene["zones"].items():
        for edge in zone["x"]:
            assert min(abs(edge - x) for x in xs) < 1e-6, (name, "x", edge)
        for edge in zone["y"]:
            assert min(abs(edge - y) for y in ys) < 1e-6, (name, "y", edge)
