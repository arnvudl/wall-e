import importlib.util
from pathlib import Path

import cv2
import numpy as np

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "aruco_sheet.py"
spec = importlib.util.spec_from_file_location("aruco_sheet", SCRIPT)
aruco_sheet = importlib.util.module_from_spec(spec)
spec.loader.exec_module(aruco_sheet)


def detect(image) -> list[int]:
    gray = np.array(image.resize((image.width // 4, image.height // 4)))
    detector = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(aruco_sheet.DICTIONARY))
    _, ids, _ = detector.detectMarkers(gray)
    return [] if ids is None else sorted(ids.ravel().tolist())


def test_every_marker_is_printed_once_and_detectable():
    sheets = aruco_sheet.pages(list(range(8)), 70, 15)
    assert sorted(sum((detect(page) for page in sheets), [])) == list(range(8))


def test_marker_has_the_requested_physical_size():
    tile = aruco_sheet.marker_tile(0, 70, 15)
    assert tile.width == aruco_sheet.mm(100)
    inner = np.array(tile)[aruco_sheet.mm(15):-aruco_sheet.mm(15), aruco_sheet.mm(15):-aruco_sheet.mm(15)]
    assert inner.shape[0] == aruco_sheet.mm(70)
    assert inner[0].max() == 0  # top row of the marker is its black frame


def test_parse_ids():
    assert aruco_sheet.parse_ids("0-3") == [0, 1, 2, 3]
    assert aruco_sheet.parse_ids("4,6") == [4, 6]
