"""IKTranslator: same interface as the v2 polynomial, v2 stays the default, the file round-trips (no MuJoCo needed)."""
import numpy as np
import pytest

from robot_control.target import ik_translator as mod
from robot_control.target.translator import Translator


def guess():
    pos = np.random.default_rng(0).uniform([0.05, -0.2], [0.18, -0.1], (20, 2))
    return Translator.fit(pos, np.zeros((20, 4)), 2)


def test_default_is_the_v2_polynomial(monkeypatch):
    monkeypatch.delenv(mod.ENV_VARIABLE, raising=False)
    assert isinstance(mod.load_translator(), Translator)


def test_v3_needs_its_file(monkeypatch, tmp_path):
    monkeypatch.setattr(mod, "V3_FILE", tmp_path / "absent.json")
    with pytest.raises(FileNotFoundError):
        mod.load_translator("v3")


def test_round_trip_and_coverage():
    ik = mod.IKTranslator(np.zeros(11), np.array([0.1, -0.9]), np.array([0.1, -0.15]), np.zeros((3, 4)), guess(), (0.04, 0.18, -0.23, -0.09))
    again = mod.IKTranslator.from_dict(ik.to_dict(), guess())
    assert again.covers((0.1, -0.15)) and not again.covers((0.4, -0.15))
    assert np.allclose(again.pitch, ik.pitch) and again.area == ik.area
