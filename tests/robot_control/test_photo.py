import numpy as np

from robot_control.modes.photo import build_mosaic, next_value, photo_paths


def test_photo_paths_one_file_per_camera_in_label_folder(tmp_path):
    paths = photo_paths(tmp_path, "triangle", "conforme", "20260926_101500", ["statif", "boite"])
    assert paths["statif"] == tmp_path / "triangle_conforme" / "20260926_101500_statif.jpg"
    assert paths["boite"] == tmp_path / "triangle_conforme" / "20260926_101500_boite.jpg"


def test_next_value_cycles():
    values = ["a", "b", "c"]
    assert next_value(values, "a") == "b"
    assert next_value(values, "c") == "a"


def test_mosaic_puts_frames_side_by_side_with_same_height():
    frames = {
        "a": np.zeros((480, 640, 3), dtype=np.uint8),
        "b": np.zeros((240, 320, 3), dtype=np.uint8),
    }
    mosaic = build_mosaic(frames, tile_width=320)
    assert mosaic.shape[0] == 240
    assert mosaic.shape[1] == 640


def test_mosaic_marks_missing_frame_as_black_tile():
    mosaic = build_mosaic({"a": None, "b": np.full((480, 640, 3), 255, dtype=np.uint8)}, tile_width=320)
    assert mosaic.shape[1] == 640


def test_scene_paths_go_in_scene_folder(tmp_path):
    from robot_control.modes.photo import scene_paths

    paths = scene_paths(tmp_path, "20260926_101500", ["statif"])
    assert paths["statif"] == tmp_path / "scene" / "20260926_101500_statif.jpg"
