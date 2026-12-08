"""Simulate the whole Romo exchange on this computer before any real TCP link: Pierre's fake Romo (romo_fake.py) talks
over 127.0.0.1 to our real RomoLink, whose real camera measure reads synthetic top-camera pictures (the calibrated
reference picture with the requested piece drawn at a known place and angle). Each FORME_PRESENTE received by the fake
Romo is compared with the truth: centre in Romo's frame, and the angle Pierre wants (hexagon: a flat side, star: a tip,
triangle: the apex of the isosceles triangle). No robot, no real Romo, no network beyond this computer.

    python scripts/simulate_romo.py [--puzzles 2] [--seed 1]
"""

from __future__ import annotations

import argparse
import itertools
import socket
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

PROJECT = Path(__file__).resolve().parents[1]
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))

from robot_control.auto.session import Bridge
from robot_control.link import camera_pose, romo_fake, romo_zero
from robot_control.link.protocol import SHAPES
from robot_control.link.service import RomoLink, camera_measure
from robot_control.target import live_scene
from robot_control.target.conformity import (
    PIECE_TOP_Z,
    REFERENCE_AREA_MM2,
    TRIANGLE_BASE_MM,
    TRIANGLE_SIDE_MM,
)
from robot_control.twin.store import load_twin_cameras

REFERENCE = PROJECT / "calibration" / "cameras" / "dessus.jpg"
COLOUR_BGR = {"circle": (35, 120, 245), "hexagon": (60, 225, 250), "star": (152, 200, 20), "triangle": (40, 40, 215)}
STAR_INNER = 0.45                                            # hollow radius / tip radius of the drawn star
TOLERANCE_MM, TOLERANCE_DEG = 3.0, 3.0
PERIOD = {"hexagon": 60, "star": 72, "triangle": 360}


@dataclass(frozen=True)
class Placed:
    shape: str                       # our name: circle, hexagon, star, triangle
    centre_mm: tuple[float, float]   # in Romo's frame (from the red dot)
    rotation_deg: float              # hexagon: a vertex, star: a tip, triangle: the apex, in the mat's frame


@dataclass(frozen=True)
class Check:
    piece: str                       # Romo's name
    placed: Placed
    sent: tuple[int, int, int] | None
    expected_angle: int
    ok: bool
    why: str


def outline_mm(placed: Placed) -> np.ndarray:
    """The top face of the piece, real size (areas of conformity.py), centred on its centroid, in Romo millimetres."""
    turn = np.radians(placed.rotation_deg)
    if placed.shape == "circle":
        a = np.linspace(0, 2 * np.pi, 48, endpoint=False)
        r = np.full(48, np.sqrt(REFERENCE_AREA_MM2["circle"] / np.pi))
    elif placed.shape == "hexagon":
        a = turn + np.arange(6) * np.pi / 3
        r = np.full(6, np.sqrt(REFERENCE_AREA_MM2["hexagon"] / (1.5 * np.sqrt(3))))
    elif placed.shape == "star":
        tip = np.sqrt(REFERENCE_AREA_MM2["star"] / (5 * STAR_INNER * np.sin(np.radians(36))))
        a = turn + np.arange(10) * np.pi / 5
        r = np.where(np.arange(10) % 2 == 0, tip, tip * STAR_INNER)
    else:                                                    # isosceles: the apex on the rotation, base opposite
        height = np.sqrt(TRIANGLE_SIDE_MM ** 2 - (TRIANGLE_BASE_MM / 2) ** 2)
        local = np.array([[2 * height / 3, 0], [-height / 3, TRIANGLE_BASE_MM / 2], [-height / 3, -TRIANGLE_BASE_MM / 2]])
        c, s = np.cos(turn), np.sin(turn)
        return local @ np.array([[c, s], [-s, c]]) + placed.centre_mm
    return np.c_[r * np.cos(a), r * np.sin(a)] + placed.centre_mm


def expected_angle(placed: Placed) -> int:
    """What Pierre wants, in the convention of pose_from_detections."""
    if placed.shape == "circle":
        return 0
    if placed.shape == "hexagon":
        return round(placed.rotation_deg + 30) % 60       # a flat side
    if placed.shape == "star":
        return round(placed.rotation_deg) % 72            # a tip
    return (round(placed.rotation_deg) + 180) % 360 - 180  # the apex


def angle_gap(a: float, b: float, period: float) -> float:
    return abs((a - b + period / 2) % period - period / 2)


class Scene:
    """The top camera of the cell: the reference picture, the current piece drawn on it, a little noise each frame."""

    def __init__(self, seed: int):
        stored = load_twin_cameras(PROJECT / "calibration" / "twin" / "cameras.json")
        reference = cv2.imread(str(REFERENCE))
        if reference is None:
            raise FileNotFoundError(f"photo de référence absente : {REFERENCE}")
        self.empty: np.ndarray = np.asarray(reference, np.uint8)
        self.camera = camera_pose.camera_from_picture(self.empty, stored.cameras["dessus"], stored.layout)
        self.origin = np.asarray(camera_pose.load_origin())
        self.rng = np.random.default_rng(seed)
        self.placed: Placed | None = None
        self._picture: np.ndarray = self.empty

    def place(self, placed: Placed | None) -> None:
        picture = self.empty.copy()
        if placed is not None:
            mat = (outline_mm(placed) + self.origin) / 1000
            pixels = self.camera.project(np.c_[mat, np.full(len(mat), PIECE_TOP_Z)])
            cv2.fillPoly(picture, [np.round(pixels * 16).astype(np.int32)], COLOUR_BGR[placed.shape], cv2.LINE_AA, shift=4)
            picture = cv2.GaussianBlur(picture, (3, 3), 0.6)
        self.placed, self._picture = placed, picture

    def frame_rgb(self) -> np.ndarray:
        noisy = np.clip(self._picture + self.rng.normal(0, 2.0, self._picture.shape), 0, 255).astype(np.uint8)
        return cv2.cvtColor(noisy, cv2.COLOR_BGR2RGB)


@contextmanager
def empty_mat(picture_bgr: np.ndarray):
    """The measure reads the cell's empty-mat picture; here it is the reference picture, only for this simulation."""
    original = live_scene.load_empty_cells
    empty_rgb = cv2.cvtColor(picture_bgr, cv2.COLOR_BGR2RGB)

    def replacement(*_args: object, **_kwargs: object) -> dict[str, np.ndarray]:
        return {"dessus": empty_rgb}

    live_scene.load_empty_cells = replacement  # type: ignore[assignment]
    try:
        yield
    finally:
        live_scene.load_empty_cells = original


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def simulate(puzzles: int = 1, seed: int = 1, log: Callable[[str], None] = print, timeout_s: float = 120.0) -> list[Check]:
    """Run Pierre's script `puzzles` times (4 pieces each, the star of the first puzzle asked for a correction)."""
    scene = Scene(seed)
    rng = np.random.default_rng(seed + 1)
    bridge, stop = Bridge(), threading.Event()
    bridge.arm_at_rest = True

    def camera_loop() -> None:
        while not stop.is_set():
            bridge.push(scene.frame_rgb())
            time.sleep(0.02)

    threading.Thread(target=camera_loop, daemon=True).start()
    checks: list[Check] = []
    received: list[str] = []
    corrections = {"first star"}
    done = threading.Event()
    errors: list[BaseException] = []

    with tempfile.TemporaryDirectory() as folder, empty_mat(scene.empty):
        link = RomoLink(bridge, camera_measure(log=lambda line: log(f"  [mesure] {line}")),
                        config_file=Path(folder) / "config.json", stop_robot=lambda: None, log=lambda line: None)
        sequence = itertools.count(1)

        def do(kind: str, **extra) -> tuple[bool, str]:
            return link.command({"session": link.session, "seq": next(sequence), "kind": kind, **extra})

        port = _free_port()
        ok, why = do("on", host="127.0.0.1", port=port)
        if not ok:
            raise RuntimeError(f"lien non démarré : {why}")
        def romo_log(line: str) -> None:
            log(f"  Romo {line}")
            if line.startswith("reçu : "):
                received.append(line[len("reçu : "):].rstrip("@"))

        def ask(prompt: str) -> str:
            """Pierre's operator: the first star is "not detected" once, to run a correction."""
            announced = [m for m in received if m.startswith("FORME_PRESENTE,")]
            if prompt.startswith("Entrée = pièce prise") and announced and announced[-1].split(",")[1] == "ETOILE" \
                    and corrections:
                corrections.clear()
                return "n"
            return ""

        def romo_side() -> None:
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=timeout_s) as connection:
                    romo_fake.play(connection, puzzles=puzzles, ask=ask, log=romo_log, wait=lambda s: time.sleep(0.05))
            except BaseException as error:  # noqa: BLE001 - reported below
                errors.append(error)
            finally:
                done.set()

        threading.Thread(target=romo_side, daemon=True).start()
        deadline = time.monotonic() + timeout_s
        handled: set[tuple] = set()
        try:
            while not done.is_set() and time.monotonic() < deadline:
                status, state = link.status(), link.state
                phase = status.get("phase")
                if state is None:
                    time.sleep(0.02)
                    continue
                key = (phase, link.demand, state.retries)
                if phase == "DEMANDEE" and key not in handled:
                    handled.add(key)
                    do("available")
                elif phase in ("DEPOSE", "CORRECTION") and key not in handled and state.shape is not None:
                    handled.add(key)
                    piece = state.shape
                    if phase == "DEPOSE":           # our arm has just put the requested piece in Romo's square
                        scene.place(Placed(SHAPES[piece], (float(rng.uniform(25, 75)), float(rng.uniform(25, 75))),
                                           float(rng.uniform(0, 360))))
                        time.sleep(0.1)             # a frame drawn before the piece was placed may still arrive
                    placed = scene.placed
                    if placed is None:
                        raise RuntimeError("aucune pièce posée dans le carré de Romo")
                    before = len(received)
                    ok, why = do("measure")
                    offer = link.status().get("offer")
                    if not ok or offer is None:
                        checks.append(Check(piece, placed, None, 0, False, f"mesure refusée : {why}"))
                        do("fault")
                        break
                    ok, why = do("confirm", offer_id=offer["id"])
                    end = time.monotonic() + 5
                    while len(received) == before and time.monotonic() < end:
                        time.sleep(0.02)
                    checks.append(_judge(piece, placed, received[before:], ok, why))
                elif phase == "LIBRE":
                    scene.place(None)                 # Romo took the piece
                time.sleep(0.02)
        finally:
            do("off")
            stop.set()
    if errors:
        checks.append(Check("-", Placed("circle", (0, 0), 0), None, 0, False, f"faux Romo arrêté : {errors[0]}"))
    elif not done.is_set():
        checks.append(Check("-", Placed("circle", (0, 0), 0), None, 0, False, "simulation trop longue"))
    return checks


def _judge(piece: str, placed: Placed | None, messages: list[str], confirmed: bool, why: str) -> Check:
    assert placed is not None
    measured = expected_angle(placed)
    # ADR-005: Pierre receives the pose converted to his zero (triangle: θ - 90°, centre 4.6 mm toward the tip).
    truth = romo_zero.to_pierre(piece, (round(placed.centre_mm[0]), round(placed.centre_mm[1]), measured))
    want = truth[2]
    centre = np.asarray(placed.centre_mm, float) + np.subtract(truth[:2], (round(placed.centre_mm[0]), round(placed.centre_mm[1])))
    sent = [m for m in messages if m.startswith("FORME_PRESENTE,")]
    if not confirmed or not sent:
        return Check(piece, placed, None, want, False, f"rien envoyé : {why}")
    _, name, x, y, angle = sent[0].split(",")
    pose = (int(x), int(y), int(angle))
    off_mm = float(np.hypot(pose[0] - centre[0], pose[1] - centre[1]))
    off_deg = angle_gap(pose[2], want, PERIOD.get(SHAPES[piece], 360)) if SHAPES[piece] != "circle" else 0.0
    ok = name == piece and off_mm <= TOLERANCE_MM and (SHAPES[piece] == "circle" or off_deg <= TOLERANCE_DEG)
    return Check(piece, placed, pose, want, ok, f"écart {off_mm:.1f} mm, {off_deg:.0f}°")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--puzzles", type=int, default=2)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--quiet", action="store_true", help="only the summary")
    args = parser.parse_args()
    checks = simulate(args.puzzles, args.seed, log=(lambda line: None) if args.quiet else print)
    print("\nRésumé (vérité -> envoyé à Romo) :")
    for c in checks:
        truth = f"X={c.placed.centre_mm[0]:.0f} Y={c.placed.centre_mm[1]:.0f} angle attendu {c.expected_angle}"
        print(f"  {'OK ' if c.ok else 'NON'} {c.piece:9s} {truth:34s} -> {c.sent}  ({c.why})")
    good = sum(c.ok for c in checks)
    print(f"{good}/{len(checks)} envois justes.")
    return 0 if checks and good == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
