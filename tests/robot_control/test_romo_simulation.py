"""The whole Romo exchange simulated on this computer: Pierre's fake Romo over 127.0.0.1, our real link and our real
camera measure on synthetic top-camera pictures. Every coordinate sent must match where the piece was drawn."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from simulate_romo import Placed, expected_angle, simulate


@pytest.mark.parametrize("placed, angle", [
    (Placed("hexagon", (50, 50), 0.0), 30),          # a vertex to the right: a flat side at 30
    (Placed("hexagon", (50, 50), 40.0), 10),
    (Placed("star", (50, 50), 100.0), 28),           # a tip, modulo 72
    (Placed("triangle", (50, 50), 200.0), -160),     # the apex, over 360
    (Placed("circle", (50, 50), 77.0), 0),
])
def test_the_expected_angle_is_what_pierre_asked_for(placed, angle):
    assert expected_angle(placed) == angle


def test_one_puzzle_with_a_correction_never_sends_a_wrong_pose_to_romo():
    """Star (corrected once), circle and hexagon must be sent right. The triangle's apex is ambiguous (sides 31 mm,
    base 28 mm: 2.4 px apart), so its second measure sometimes disagrees (about 1 time in 10 in this simulation):
    then nothing is sent and the link stops, which is safe. What must never happen is a wrong pose sent."""
    checks = simulate(puzzles=1, seed=3, log=lambda line: None, timeout_s=90)
    details = [(c.piece, c.sent, c.expected_angle, c.why) for c in checks]
    assert [c.piece for c in checks[:4]] == ["ETOILE", "ETOILE", "ROND", "HEXAGONE"], details
    assert all(c.ok for c in checks[:4]), details
    assert all(c.ok or c.sent is None for c in checks), details               # never a wrong pose sent
    assert all(c.ok or c.piece in ("TRIANGLE", "-") for c in checks), details
