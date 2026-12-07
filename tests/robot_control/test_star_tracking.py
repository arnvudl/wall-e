"""Compatibility helper must preserve raw images and unrelated colours."""
import numpy as np
import cv2


def test_normalization_preserves_input_and_unrelated_pixels():
    from robot_control.link.star_tracking import normalize_validated_star
    hsv = np.array([[[89, 42, 210], [0, 200, 190], [82, 90, 100]]], np.uint8)
    raw = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
    saved = raw.copy()
    result = normalize_validated_star(raw)
    assert np.array_equal(raw, saved)
    assert np.array_equal(result[:, 1:], raw[:, 1:])
    fixed = cv2.cvtColor(result, cv2.COLOR_BGR2HSV)[0, 0]
    assert 80 <= fixed[0] <= 84 and fixed[1] >= 175 and fixed[2] <= 171
