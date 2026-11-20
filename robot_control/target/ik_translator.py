"""Translator v3: piece position -> grasp posture by inverse kinematics on the calibrated twin arm.

Same interface as `Translator` (predict, covers, area), so `read_scene` takes either. Off by default: `load_translator()`
returns the v2 polynomial unless the environment variable SO101_TRANSLATOR is "v3" (and calibration/traducteur_v3.json exists).

Method: pan from the geometry; lift, elbow and wrist flex found with MuJoCo (the SO-101 model, base pose, joint zeros and tool point
of the arm calibration `theta`) so that the tool point is on the piece with a tool pitch that is a linear function of the reach
(learnt on the demonstrations); a linear correction in (x, y) learnt on the same demonstrations is added.
Wrist roll is left out like in v2. Needs MuJoCo and robot_control_data/so101_model_src (like the twin).
"""

from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from robot_control.target.translator import TARGET_JOINTS, Translator

PROJECT = Path(__file__).resolve().parents[2]
MODEL_XML = PROJECT / "robot_control_data" / "so101_model_src" / "SO-ARM100" / "Simulation" / "SO101" / "so101_new_calib.xml"
V2_FILE = PROJECT / "calibration" / "traducteur_v2.json"
V3_FILE = PROJECT / "calibration" / "traducteur_v3.json"
ENV_VARIABLE = "SO101_TRANSLATOR"
_JOINTS = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper")
PIECE_CENTRE_Z = 0.0067


class ArmModel:
    """Forward kinematics of the SO-101 in the twin's frame. theta = [x, y, yaw_deg, 5 joint offsets (deg), tool xyz (m)]."""

    def __init__(self, xml: Path = MODEL_XML):
        import mujoco

        self._mj = mujoco
        self.model = mujoco.MjModel.from_xml_path(str(xml))
        self.data = mujoco.MjData(self.model)
        self.base = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_BODY, "base")
        self.site = mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_SITE, "gripperframe")
        self.addr = [self.model.jnt_qposadr[mujoco.mj_name2id(self.model, mujoco.mjtObj.mjOBJ_JOINT, n)] for n in _JOINTS]

    def forward(self, theta, state):
        """-> (tool point xyz, tool pitch = z of the tool axis; -1 is straight down)."""
        theta = np.asarray(theta, float)
        model, data = self.model, self.data
        model.body_pos[self.base] = (theta[0], theta[1], 0.0)
        half = math.radians(theta[2]) / 2
        model.body_quat[self.base] = (math.cos(half), 0, 0, math.sin(half))
        for address, value in zip(self.addr[:5], np.radians(np.asarray(state[:5], float) + theta[3:8])):
            data.qpos[address] = value
        data.qpos[self.addr[5]] = math.radians(-8.0 + 1.322 * float(state[5]))
        self._mj.mj_forward(model, data)
        xmat = data.site_xmat[self.site].reshape(3, 3)
        return data.site_xpos[self.site] + xmat @ theta[8:11], float(xmat[2, 0])

    def inverse(self, theta, target, pitch, guess) -> np.ndarray:
        """(pan, lift, elbow, wrist flex) in LeRobot degrees whose tool point is `target` at tool pitch `pitch`."""
        from scipy.optimize import least_squares

        target = np.asarray(target, float)

        def residual(q):
            tip, p = self.forward(theta, [q[0], q[1], q[2], q[3], 0.0, 30.0])
            return np.concatenate([(tip - target) / 0.002, [(p - pitch) / 0.02]])

        return least_squares(residual, np.asarray(guess, float)[:4], x_scale=10.0).x


def reach(theta, xy) -> float:
    return float(np.hypot(xy[0] - theta[0], xy[1] - theta[1]))


@dataclass
class IKTranslator:
    theta: np.ndarray            # arm calibration (11 values, see ArmModel)
    pitch: np.ndarray            # polyfit coefficients: tool pitch vs reach
    centre: np.ndarray           # centre of the training positions
    correction: np.ndarray       # (3, 4): constant and linear terms in (x - cx, y - cy) added to the IK posture
    guess: Translator            # the v2 polynomial, only to start the solver
    area: tuple[float, float, float, float] | None = None
    arm: ArmModel | None = None

    def _arm(self) -> ArmModel:
        if self.arm is None:
            self.arm = ArmModel()
        return self.arm

    def covers(self, xy, margin: float = 0.02) -> bool:
        if self.area is None:
            return True
        x, y = np.asarray(xy, float)[:2]
        x0, x1, y0, y1 = self.area
        return x0 - margin <= x <= x1 + margin and y0 - margin <= y <= y1 + margin

    def predict(self, positions) -> np.ndarray:
        positions = np.atleast_2d(np.asarray(positions, float))
        out = []
        for xy in positions:
            target = np.array([xy[0], xy[1], PIECE_CENTRE_Z])
            q = self._arm().inverse(self.theta, target, np.polyval(self.pitch, reach(self.theta, xy)), self.guess.predict(xy)[0])
            out.append(q + np.concatenate([[1.0], xy[:2] - self.centre]) @ self.correction)
        return np.array(out)

    def to_dict(self) -> dict:
        return {"method": "ik-v3", "joints": list(TARGET_JOINTS), "theta": self.theta.tolist(), "pitch": self.pitch.tolist(),
                "centre_m": self.centre.tolist(), "correction": self.correction.tolist(),
                "zone_m": None if self.area is None else [round(v, 4) for v in self.area]}

    @classmethod
    def from_dict(cls, data: dict, guess: Translator) -> "IKTranslator":
        area = tuple(data["zone_m"]) if data.get("zone_m") else None
        return cls(np.array(data["theta"], float), np.array(data["pitch"], float), np.array(data["centre_m"], float),
                   np.array(data["correction"], float), guess, area)

    def save(self, path: Path, extra: dict | None = None) -> None:
        Path(path).write_text(json.dumps({**(extra or {}), **self.to_dict()}, indent=2, ensure_ascii=False), encoding="utf-8")


def fit_ik_translator(points, theta, guess: Translator, arm: ArmModel | None = None, area=None) -> IKTranslator:
    """`points`: objects with `.state` (6 joint values) and `.target` (xyz of the piece centre, metres). `theta`: the arm calibration."""
    arm = arm or ArmModel()
    theta = np.asarray(theta, float)[:11]
    xy = np.array([p.target[:2] for p in points])
    reaches = np.array([reach(theta, p) for p in xy])
    pitch = np.polyfit(reaches, [arm.forward(theta, p.state)[1] for p in points], 1)
    centre = xy.mean(0)
    ik = np.array([arm.inverse(theta, p.target, np.polyval(pitch, r), guess.predict(p.target[:2])[0]) for p, r in zip(points, reaches)])
    states = np.array([p.state[:4] for p in points])
    correction = np.linalg.lstsq(np.column_stack([np.ones(len(xy)), xy - centre]), states - ik, rcond=None)[0]
    return IKTranslator(theta, pitch, centre, correction, guess, area, arm)


def load_translator(kind: str | None = None):
    """The translator the session uses: v2 polynomial by default, v3 (IK) when SO101_TRANSLATOR=v3."""
    kind = (kind or os.environ.get(ENV_VARIABLE, "v2")).lower()
    v2 = Translator.load(V2_FILE)
    if kind != "v3":
        return v2
    if not V3_FILE.is_file():
        raise FileNotFoundError(f"{V3_FILE.name} manque : lancez scripts/translator_v3.py --export.")
    return IKTranslator.from_dict(json.loads(V3_FILE.read_text(encoding="utf-8")), v2)
