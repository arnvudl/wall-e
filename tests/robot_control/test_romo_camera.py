"""The top camera displays a command for Romo; nothing is sent and no real camera is opened."""

import json
import socket
from pathlib import Path

import cv2
import numpy as np
import pytest

from robot_control.link.camera_pose import (
    Detection,
    MeasureRefused,
    camera_from_picture,
    check_resolution,
    command_line,
    detect_pieces,
    grab,
    load_origin,
    pose_from_detections,
)
from robot_control.target.conformity import PIECE_TOP_Z
from robot_control.twin.store import load_twin_cameras

ROOT = Path(__file__).resolve().parents[2]

ORIGIN = (438.8, -172.8)


def seen(x=488.8, y=-122.8, shape="circle", angle=None, count=7):
    return [[Detection(shape, (x, y), angle)] for _ in range(count)]


def with_angles(shape, angles):
    return [[Detection(shape, (488.8, -122.8), a)] for a in angles]


def test_the_origin_is_the_red_dot_and_the_result_is_in_whole_millimetres():
    assert pose_from_detections(seen(458.6, -142.9), "ROND", ORIGIN).pose == (20, 30, 0)


@pytest.mark.parametrize("name, shape, angles, expected", [
    ("TRIANGLE", "triangle", [359, 1, 0, 358, 2, 0, 0], 0),          # around 0/360
    ("TRIANGLE", "triangle", [179, -179, 180, 178, -178, 180, 180], -180),
    ("TRIANGLE", "triangle", [90.2] * 7, 90),
    ("HEXAGONE", "hexagon", [59, 1, 0, 58, 2, 0, 0], 30),            # a vertex around 0/60: a flat side at 30
    ("HEXAGONE", "hexagon", [130] * 7, 40),                          # a vertex at 10: a flat side at 40
    ("HEXAGONE", "hexagon", [29.7] * 7, 0),                          # a flat side at 59.7: rounds to the period, 0
    ("HEXAGONE", "hexagon", [30] * 7, 0),                            # a vertex up and right: a flat side faces right
    ("HEXAGONE", "hexagon", [0] * 7, 30),
    ("ETOILE", "star", [71, 1, 0, 70, 2, 0, 0], 0),                  # around 0/72
    ("ETOILE", "star", [-10] * 7, 62),
])
def test_angles_are_averaged_on_the_circle_of_their_symmetry(name, shape, angles, expected):
    assert pose_from_detections(with_angles(shape, angles), name, ORIGIN).pose[2] == expected


def test_pictures_that_disagree_on_the_angle_are_refused():
    with pytest.raises(MeasureRefused):
        pose_from_detections(with_angles("triangle", [0, 0, 0, 0, 0, 0, 12]), "TRIANGLE", ORIGIN)


def one_bad(frame):
    return seen(count=6) + [frame]


@pytest.mark.parametrize("frames", [
    [[] for _ in range(7)],                                          # nothing seen
    seen(shape="star"),                                              # another shape
    one_bad([]),                                                     # a single empty picture among 7
    one_bad(seen()[0] * 2),                                          # a single double among 7
    seen(count=6),                                                   # too few pictures
    seen()[:4] + seen(492.0, -122.8, count=3),                       # positions disagree by more than 2 mm
    seen(545.0, -122.8),                                             # outside the square
])
def test_a_doubtful_measure_is_refused(frames):
    with pytest.raises(MeasureRefused):
        pose_from_detections(frames, "ROND", ORIGIN)


def test_a_triangle_without_a_clear_apex_is_refused():
    with pytest.raises(MeasureRefused):
        pose_from_detections(seen(shape="triangle", angle=None), "TRIANGLE", ORIGIN)


def test_the_pictures_must_have_the_calibrated_resolution():
    check_resolution((640, 360), (640, 360))
    with pytest.raises(MeasureRefused):
        check_resolution((1280, 720), (640, 360))


@pytest.mark.parametrize("content", [None, "", "{}", json.dumps({"origin_mat_mm": [1]}),
                                     json.dumps({"origin_mat_mm": ["a", 2]})])
def test_without_a_valid_origin_file_there_is_no_fallback(tmp_path, content):
    path = tmp_path / "romo_frame.json"
    if content is not None:
        path.write_text(content, encoding="utf-8")
    with pytest.raises(MeasureRefused):
        load_origin(path)


def test_the_command_is_only_a_line_of_text_and_nothing_goes_on_the_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("the camera tool must not use the network")

    monkeypatch.setattr(socket, "socket", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    proposal = pose_from_detections(seen(458.6, -142.9), "ROND", ORIGIN)
    assert command_line(proposal) == "posee 20 30 0"
    assert command_line(proposal, corrected=True) == "corrigee 20 30 0"


# --- on a real picture of the top camera (the versioned reference), with a piece drawn at a known place ----------------

REFERENCE = ROOT / "calibration" / "cameras" / "dessus.jpg"


def calibrated():
    stored = load_twin_cameras(ROOT / "calibration" / "twin" / "cameras.json")
    return stored.cameras["dessus"], stored.layout


def test_the_camera_pose_from_the_markers_puts_the_tape_corner_on_the_red_dot():
    nominal, layout = calibrated()
    camera = camera_from_picture(cv2.imread(str(REFERENCE)), nominal, layout)
    corner = camera.backproject_to_plane(np.array([[526.2, 174.0]]))[0, :2] * 1000     # the taped inner corner, in pixels
    assert np.linalg.norm(corner - ORIGIN) < 4.0


def test_a_picture_without_enough_markers_is_refused():
    nominal, layout = calibrated()
    with pytest.raises(MeasureRefused):
        camera_from_picture(np.zeros((360, 640, 3), np.uint8), nominal, layout)


@pytest.mark.parametrize("wanted", [(20, 30), (50, 50), (75, 70)])
def test_a_piece_drawn_at_a_known_place_is_measured_within_2_5_mm(wanted):
    nominal, layout = calibrated()
    empty = cv2.imread(str(REFERENCE))
    camera = camera_from_picture(empty, nominal, layout)
    centre = (np.array(ORIGIN) + wanted) / 1000
    angles = np.linspace(0, 2 * np.pi, 7)[:-1]
    outline = np.c_[centre + 0.0131 * np.c_[np.cos(angles), np.sin(angles)], np.full(6, PIECE_TOP_Z)]
    picture = empty.copy()
    pixels = np.round(camera.project(outline) * 16).astype(np.int32)
    cv2.fillPoly(picture, [pixels], (60, 225, 250), cv2.LINE_AA, shift=4)            # a yellow hexagon
    found = detect_pieces(picture, cv2.cvtColor(empty, cv2.COLOR_BGR2RGB), camera, ORIGIN)
    assert [d.shape for d in found] == ["hexagon"]
    assert np.linalg.norm(np.array(found[0].centre_mat_mm) - ORIGIN - wanted) < 2.5    # measured on 49 places: 2.3 mm at most


class FakeCapture:
    def __init__(self, good_reads):
        self.good_reads, self.released = good_reads, False

    def read(self):
        self.good_reads -= 1
        return (True, np.full((360, 640, 3), 9, np.uint8)) if self.good_reads >= 0 else (False, None)

    def release(self):
        self.released = True


def test_seven_new_pictures_are_taken_after_the_old_ones_and_the_camera_is_released():
    capture = FakeCapture(good_reads=100)
    assert len(grab(1, open_capture=lambda index: capture, wait=lambda s: None)) == 7
    assert capture.released and 100 - capture.good_reads > 7


def test_a_failed_read_is_refused_and_the_camera_is_released():
    capture = FakeCapture(good_reads=12)
    with pytest.raises(MeasureRefused):
        grab(1, open_capture=lambda index: capture, wait=lambda s: None)
    assert capture.released


def test_count_refusal_identifies_only_local_candidates():
    frame = [Detection('triangle', (458.8, -142.8), 90), Detection('hexagon', (488.8, -122.8), 0)]
    with pytest.raises(MeasureRefused, match='triangle.*X=20.*Y=30.*hexagone.*X=50.*Y=50'):
        pose_from_detections([frame] * 7, 'TRIANGLE', ORIGIN)


def test_service_stops_processing_after_first_invalid_picture(monkeypatch):
    from robot_control.link.service import camera_measure
    monkeypatch.setattr('robot_control.target.live_scene.load_empty_cells', lambda: {'dessus': np.zeros((2, 2, 3), np.uint8)})
    monkeypatch.setattr('robot_control.link.camera_pose.check_resolution', lambda *args: None)
    monkeypatch.setattr('robot_control.link.camera_pose.camera_from_picture', lambda *args: None)
    calls = []
    monkeypatch.setattr('robot_control.link.camera_pose.detect_pieces', lambda *args: calls.append(True) or [])
    measure = camera_measure()
    with pytest.raises(MeasureRefused):
        measure('TRIANGLE', [np.zeros((2, 2, 3), np.uint8)] * 7)
    assert len(calls) == 1
