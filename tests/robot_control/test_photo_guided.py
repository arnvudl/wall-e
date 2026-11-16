import numpy as np

from robot_control.modes.photo_guided import (
    CONFORMES, DEFAUTS, Guide, case_bounds, case_centre, draw_grid, guide_paths)
from robot_control.modes.photo_guided import FEED_SQUARE_M as WORK_AREA_M
from robot_control.twin.camera import Camera

TOP = Camera(f=640.0, k1=0.0, rvec=np.array([np.pi, 0, 0]), tvec=np.array([0.0, 0.0, 0.8]))


def test_the_nine_cases_tile_the_feed_zone():
    (x0, x1), (y0, y1) = WORK_AREA_M
    boxes = [case_bounds(i) for i in range(9)]
    assert min(b[0][0] for b in boxes) == x0 and max(b[0][1] for b in boxes) == x1
    assert min(b[1][0] for b in boxes) == y0 and max(b[1][1] for b in boxes) == y1
    assert len({b for b in boxes}) == 9
    cx, cy = case_centre(4)                                      # the middle case
    assert abs(cx - (x0 + x1) / 2) < 1e-9 and abs(cy - (y0 + y1) / 2) < 1e-9


def test_a_series_goes_through_nine_cases_then_the_next_series():
    guide = Guide(CONFORMES)
    for _ in range(9):
        assert guide.current.key == "conforme_etoile"
        guide.photo_taken()
    assert guide.current.key == "conforme_triangle" and guide.case == 0
    assert guide.taken["conforme_etoile"] == 9


def test_skipping_a_case_takes_no_photo_and_skipping_a_series_moves_on():
    guide = Guide(DEFAUTS)
    guide.next_case()
    assert guide.case == 1 and guide.taken["defaut_plus_grand"] == 0
    guide.skip_series()
    assert guide.current.key == "defaut_plus_petit" and guide.case == 0


def test_going_back_crosses_series_and_the_guide_ends_after_the_last_one():
    guide = Guide(DEFAUTS)
    guide.skip_series()
    guide.previous_case()
    assert guide.current.key == "defaut_plus_grand" and guide.case == 8
    for _ in range(3):
        guide.skip_series()
    assert guide.done and guide.line() == "TERMINE"


def test_photo_paths_name_the_series_and_the_case(tmp_path):
    paths = guide_paths(tmp_path, CONFORMES[2], 3, "20261116_160000_000001", ["dessus", "pc"])
    assert paths["dessus"] == tmp_path / "guide" / "conforme_hexagone" / "case4_20261116_160000_000001_dessus.jpg"


def test_the_current_case_is_drawn_on_the_top_tile():
    mosaic = np.zeros((360, 960, 3), np.uint8)
    drawn = draw_grid(mosaic.copy(), ["pc", "dessus"], TOP, 4, (640, 360), tile_width=480)
    assert drawn[:, :480].sum() == 0                              # nothing on the other tile
    assert drawn[:, 480:].sum() > 0
    assert draw_grid(mosaic.copy(), ["pc"], TOP, 0, (640, 360)).sum() == 0     # no top camera in view: untouched
