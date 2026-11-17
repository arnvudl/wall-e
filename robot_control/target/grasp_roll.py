"""The wrist roll that takes a triangle the way the demonstrations did: the jaws along the line from a tip to the middle of the opposite edge.

Measured on the 63 demonstrations of `so101_TRIANGLE_V2` (read-only, 17 Nov 2026), with the triangle's orientation read on the first
picture (smallest enclosing triangle, angle of its corners from the centroid, modulo 120 degrees):
 - the horizontal direction of the jaws at the grasp (from the jaw hinge to the gripper tip) follows the triangle: consistency 0.79
   (0.13 for chance), at 1.0 degree from a "tip and opposite edge" line (30 degrees would be parallel to an edge);
 - the wrist roll at the grasp is  roll = theta - azimuth - ALPHA0  (mod 120 degrees), theta being the triangle's orientation and azimuth the
   direction of the piece seen from the arm's foot: consistency 0.88; fitted on half of the episodes, the other half is predicted with a
   median error of 3 degrees (90th percentile 13.5, worst 56).
The roll repeats every 120 degrees because the three tips are alike (the gripper's two jaws are not interchangeable, so not every 60).

The model does not always reproduce this grasp. `snap_roll` moves the roll the model asks for to the nearest of these values, a few degrees
per step, and touches nothing else.
"""

from __future__ import annotations

import numpy as np

ALPHA0_DEG = -8.3                    # offset fitted on all 63 demonstrations (azimuth of the piece, not of the tip)
ROLL_RANGE_DEG = (20.0, 180.0)       # the demonstrations used 32 to 170: stay inside, with a margin
MAX_STEP_DEG = 2.5                   # at most this much change of the roll order per step (75 degrees a second)
PERIOD_DEG = 120.0


def azimuth_deg(centre_xy, base_xy) -> float:
    """Direction of the piece seen from the arm's foot, in the mat's frame (degrees, x towards y)."""
    d = np.asarray(centre_xy, float)[:2] - np.asarray(base_xy, float)[:2]
    return float(np.degrees(np.arctan2(d[1], d[0])))


def roll_base(theta_deg: float, azimuth: float) -> float:
    """One roll value (degrees) that reproduces the demonstrated grasp; the others are 120 degrees apart."""
    return float(theta_deg - azimuth - ALPHA0_DEG)


def roll_candidates(base: float) -> list[float]:
    """Every equivalent roll inside the range the demonstrations used."""
    low, high = ROLL_RANGE_DEG
    first = base + PERIOD_DEG * np.ceil((low - base) / PERIOD_DEG)
    return [float(v) for v in np.arange(first, high + 1e-9, PERIOD_DEG)]


def snap_roll(asked: float, previous: float, candidates: list[float], max_step: float = MAX_STEP_DEG) -> float:
    """The roll to send: the candidate nearest to what the model asked for, reached `max_step` degrees at a time from the previous order."""
    if not candidates:
        return float(asked)
    target = min(candidates, key=lambda c: abs(c - asked))
    return float(previous + np.clip(target - previous, -max_step, max_step))
