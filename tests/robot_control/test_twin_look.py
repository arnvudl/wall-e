import json

import cv2
import numpy as np
import pytest

from robot_control.twin.look import Look, fit_gain, load_looks, save_looks


def test_a_neutral_look_changes_nothing():
    image = np.random.default_rng(0).integers(0, 255, (40, 60, 3), dtype=np.uint8)
    assert np.array_equal(Look().apply(image), image)


def test_the_gain_scales_each_channel_and_stays_in_range():
    image = np.full((10, 10, 3), (100, 100, 100), np.uint8)
    out = Look(gain=(0.5, 1.0, 3.0)).apply(image)
    assert out[0, 0].tolist() == [50, 100, 255]


def test_the_blur_softens_edges():
    image = np.zeros((40, 40, 3), np.uint8)
    image[:, 20:] = 255
    sharp = np.abs(np.diff(image[..., 0].astype(int), axis=1)).max()
    soft = np.abs(np.diff(Look(blur_sigma=1.5).apply(image)[..., 0].astype(int), axis=1)).max()
    assert soft < sharp / 2


def test_the_gain_is_the_ratio_of_the_real_to_the_simulated_arm_colour():
    real, simulated = np.array([166.0, 164.0, 167.0]), np.array([188.0, 189.0, 189.0])
    gain = fit_gain(real, simulated)
    assert np.allclose(gain * simulated, real)
    assert fit_gain(np.array([10.0, 10, 10]), np.array([200.0, 200, 200])).min() >= 0.7      # never a wild correction


def test_the_looks_survive_a_round_trip_through_json(tmp_path):
    looks = {"dessus": Look(gain=(0.9, 0.88, 0.87), blur_sigma=0.8), "paysage": Look()}
    save_looks(tmp_path / "look.json", looks)
    again = load_looks(tmp_path / "look.json")
    assert again["dessus"].blur_sigma == pytest.approx(0.8) and again["dessus"].gain == pytest.approx((0.9, 0.88, 0.87))
    assert again["paysage"] == Look()
    assert load_looks(tmp_path / "missing.json") == {}
