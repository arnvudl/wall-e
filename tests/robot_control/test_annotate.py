from robot_control.modes.annotate import Box, load_boxes, normalize_box, save_boxes, yolo_line


def test_normalize_box_orders_corners_whatever_the_drag_direction():
    assert normalize_box((100, 80), (20, 10)) == (20, 10, 100, 80)


def test_yolo_line_is_normalized_center_and_size():
    line = yolo_line(Box(class_id=2, x1=100, y1=100, x2=300, y2=200), width=400, height=200)
    assert line == "2 0.500000 0.750000 0.500000 0.500000"


def test_save_then_load_round_trip(tmp_path):
    path = tmp_path / "a.txt"
    boxes = [Box(0, 10, 20, 110, 120), Box(3, 200, 50, 260, 130)]
    save_boxes(path, boxes, width=640, height=480)
    loaded = load_boxes(path, width=640, height=480)
    assert [b.class_id for b in loaded] == [0, 3]
    assert abs(loaded[0].x1 - 10) < 0.01 and abs(loaded[1].y2 - 130) < 0.01


def test_load_missing_file_is_empty(tmp_path):
    assert load_boxes(tmp_path / "none.txt", 640, 480) == []


def test_save_empty_writes_empty_file_so_image_counts_as_annotated(tmp_path):
    path = tmp_path / "a.txt"
    save_boxes(path, [], 640, 480)
    assert path.exists() and path.read_text() == ""
