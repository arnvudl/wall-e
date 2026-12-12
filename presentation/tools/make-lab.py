"""Pictures and numbers behind the interactive parts of the technique pages. Reads recordings, logs and calibration only.

    .venv\\Scripts\\python.exe presentation\\tools\\make-lab.py      (from the repository root)
"""

import json
import re
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from robot_control.target import conformity as c  # noqa: E402
from robot_control.target.masking import erase, match_brightness, piece_region  # noqa: E402
from robot_control.target.translator import Translator  # noqa: E402
from robot_control.twin.camera import Camera  # noqa: E402

SESSION = ROOT / "robot_control_data/recordings/20261208-101835"
FRAME, EMPTY = 820, 4680
OUT = ROOT / "presentation/public/steps"
LOGS = ROOT / "entrainements"
# the four pieces of that photo, by their place in the top view: what is really on the mat
TRUTH = {(238, 125): ("orange", "cercle orange"), (273, 213): ("hexa", "hexagone jaune"),
         (312, 126): ("etoile", "étoile verte"), (319, 210): ("triangle", "triangle rouge")}
CROP = (slice(75, 265), slice(190, 370))          # the pieces, rows then columns of the 640 x 360 photo
WIDE = (slice(25, 335), slice(60, 600))           # the mat


def read(view, index):
    return cv2.imread(str(SESSION / f"images/{view}/{index:06d}.jpg"))


def rgb(image):
    return cv2.cvtColor(image, cv2.COLOR_BGR2RGB)


def save(name, image, quality=90):
    cv2.imwrite(str(OUT / name), image, [cv2.IMWRITE_JPEG_QUALITY, quality])


def step(name, image, smooth=True):
    """One picture of the filter chain: the mat and a close-up of the four pieces."""
    mode = cv2.INTER_CUBIC if smooth else cv2.INTER_NEAREST
    save(f"{name}.jpg", cv2.resize(image[WIDE], None, fx=2, fy=2, interpolation=mode))
    save(f"{name}-zoom.jpg", cv2.resize(image[CROP], None, fx=4, fy=4, interpolation=mode))


def bgr(grey):
    return cv2.cvtColor(grey, cv2.COLOR_GRAY2BGR)


def keep(frame, mask):
    return np.where(mask[..., None] > 0, frame, frame // 7).astype(np.uint8)


def filters(top):
    """The chain of conformity.analyse on one photo, a picture after each filter, with the robot's own settings."""
    empty = read("dessus", EMPTY)
    frame = np.median(np.stack([read("dessus", i) for i in range(FRAME - 6, FRAME + 1)]), 0).astype(np.uint8)
    matched = cv2.cvtColor(match_brightness(rgb(frame), rgb(empty)), cv2.COLOR_RGB2BGR)
    difference = np.abs(matched.astype(int) - empty.astype(int)).max(2).astype(np.uint8)
    binary = (difference > 25).astype(np.uint8)
    opened = cv2.morphologyEx(binary, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    closed = cv2.morphologyEx(opened, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    hsv = cv2.cvtColor(matched, cv2.COLOR_BGR2HSV)
    saturated = closed & (hsv[..., 1] >= c.MIN_SATURATION).astype(np.uint8)
    families = c.hue_families(hsv) * saturated
    paint = np.array([[0, 0, 0], [0, 140, 255], [0, 230, 255], [90, 200, 60], [60, 60, 230]], np.uint8)
    step("f1", frame)
    step("f2", matched)
    step("f3", bgr(np.clip(difference.astype(int) * 3, 0, 255).astype(np.uint8)))
    step("f4", bgr(binary * 255), False)
    step("f5", bgr(opened * 255), False)
    step("f6", bgr(closed * 255), False)
    step("f7", keep(matched, saturated))
    step("f8", np.where(families[..., None] > 0, paint[families], matched // 7).astype(np.uint8), False)

    pieces = c.analyse(rgb(frame), rgb(empty), top, ignore_shapes=frozenset())
    contour, shape = matched.copy(), matched // 2
    found = []
    for p in pieces:
        outline = p.outline_px.round().astype(np.int32)
        cv2.polylines(contour, [outline], True, (255, 255, 255), 1, cv2.LINE_AA)
        cv2.polylines(shape, [cv2.convexHull(outline)], True, (0, 230, 255), 1, cv2.LINE_AA)
        cv2.polylines(shape, [outline], True, (255, 255, 255), 1, cv2.LINE_AA)
        (x, y), radius = cv2.minEnclosingCircle(outline)
        cv2.circle(shape, (round(x), round(y)), round(radius), (0, 140, 255), 1, cv2.LINE_AA)
        middle = p.outline_px.mean(0)
        key, truth = TRUTH[min(TRUTH, key=lambda k: np.hypot(*(middle - k)))]
        hue, saturation = c.hue_saturation_of(rgb(matched), p.outline_px)
        features = c.contour_features(p.outline_px)
        x0, y0 = middle.round().astype(int) - 18
        save(f"piece-{key}.jpg", cv2.resize(matched[y0:y0 + 36, x0:x0 + 36], None, fx=8, fy=8, interpolation=cv2.INTER_CUBIC))
        found.append({"key": key, "truth": truth, "seen": p.label, "conform": p.conform, "hue": round(hue),
                      "fill": round(features["fill"], 2), "area": round(p.area_mm2)})
    step("f9", contour)
    step("f10", shape)
    verdict = matched.copy()
    for p in pieces:
        cv2.polylines(verdict, [p.outline_px.round().astype(np.int32)], True, (255, 255, 255), 2, cv2.LINE_AA)
    step("f11", verdict)
    dark = (frame * 0.6).astype(np.uint8)                       # darkened by us, to show what the light correction does
    step("sombre", dark)
    step("sombre-corrige", cv2.cvtColor(match_brightness(rgb(dark), rgb(empty)), cv2.COLOR_RGB2BGR))
    return pieces, found


def erasures(pieces, top, cameras):
    """What the model receives, one picture for each piece it can be asked for."""
    frame, empty = read("paysage", FRAME), read("paysage", EMPTY)
    top_frame, top_empty = read("dessus", FRAME), read("dessus", EMPTY)
    save("efface-tout.jpg", top_frame)
    save("efface-cote-tout.jpg", frame)
    for p in pieces:
        middle = p.outline_px.mean(0)
        key = TRUTH[min(TRUTH, key=lambda k: np.hypot(*(middle - k)))][0]
        for name, view, base, back in (("efface", "dessus", top_frame, top_empty), ("efface-cote", "paysage", frame, empty)):
            out = base.copy()
            for other in pieces:
                if other is not p:
                    out = erase(out, piece_region(other, top, cameras[view], base.shape[:2]), base, back)
            save(f"{name}-{key}.jpg", out)


def replay():
    """Twelve moments of one real pick: the three pictures and the six motor readings recorded with them."""
    rows = json.loads((SESSION / "episode.json").read_text(encoding="utf-8"))["rows"]
    by_tick = {r["tick"]: r for r in rows}
    first, last = 2950, 3215                          # the second try on the star: approach, grasp, carry, put down
    moments, ticks = [], np.linspace(first, last, 12).round().astype(int)
    for n, tick in enumerate(ticks, 1):
        t = int(tick)
        while by_tick[t].get("image") is None:
            t -= 1
        for view in ("dessus", "paysage", "pc"):
            save(f"geste-{view}-{n}.jpg", cv2.resize(read(view, by_tick[t]["image"]), (480, 270), interpolation=cv2.INTER_AREA), 85)
        moments.append([round(v, 1) for v in by_tick[t]["state"]])
    # a real movement of 50 orders (shoulder), for the drawing that explains flow matching
    action = [round(by_tick[t]["action"][1], 2) for t in range(2900, 2950)]
    noise = np.random.default_rng(7).standard_normal(50)
    mean, spread = float(np.mean(action)), float(np.std(action)) or 1.0
    return moments, gesture(by_tick, first, last, [int(t) for t in ticks]), {"action": action, "noise": [round(mean + spread * float(v), 2) for v in noise]}


def gesture(by_tick, first, last, moments):
    """The same pick as angles for the 3D arm: offsets of arm_base.json added, radians, gripper 0..100 -> jaw angle."""
    base = json.loads((ROOT / "calibration/twin/arm_base.json").read_text(encoding="utf-8"))
    names = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll")
    offsets = [base["joint_offsets_deg"].get(n, 0) for n in names]
    ticks = [t for t in range(first, last + 1, 2) if t in by_tick]
    frames = []
    for t in ticks:
        state = by_tick[t]["state"]
        angles = [float(np.radians(v + o)) for v, o in zip(state, offsets)]
        frames.append([round(v, 4) for v in angles] + [round(-0.174533 + state[5] / 100 * 1.919863, 4)])
    grasp = next(t for t in range(3000, last) if by_tick[t]["phase"] == "fin")
    release = next(t for t in range(3104, last) if by_tick[t]["phase"] == "depose" and by_tick[t]["state"][5] > 14)
    return {"ticks": ticks, "frames": frames, "grasp": grasp, "release": release, "moments": moments,
            "offsets": offsets, "star": [0.1372, -0.1466]}


def training():
    runs = []
    for name in ("smolvla_formes_v2_cible", "smolvla_formes_v2_cible_reg"):
        log = (LOGS / name / f"train_{name}.log").read_text(encoding="utf-8", errors="replace")
        loss, test = {}, {}
        for number, value in re.findall(r"step:([0-9.]+K?) smpl[^\r\n]*? loss:([0-9.]+)", log):
            loss.setdefault(len(loss) * 100 + 100, float(value))
        for number, value in re.findall(r"step (\d+): eval_loss=([0-9.]+)", log):
            test[int(number)] = float(value)
        runs.append({"name": name, "loss": sorted(loss.items()), "eval": sorted(test.items())})
    models = []
    pattern = r"^(\S+)\s+perte test ([0-9.]+) \| 0,5 s : base ([0-9.]+)°, épaule ([0-9.]+)°, coude ([0-9.]+)°"
    for m in re.finditer(pattern, (LOGS / "eval_test_7_modeles.txt").read_text(encoding="utf-8"), re.M):
        models.append({"name": m[1], "loss": float(m[2]), "base": float(m[3]), "epaule": float(m[4]), "coude": float(m[5])})
    return {"runs": runs, "models": models}


def translator():
    stored = json.loads((ROOT / "calibration/traducteur_v2.json").read_text(encoding="utf-8"))
    model = Translator.from_dict(stored)
    out = {k: stored[k] for k in ("centre_m", "scale_m", "coefficients", "zone_m", "saisies")}
    out["check"] = [{"at": at, "angles": model.predict(at)[0].round(5).tolist()} for at in ([0.06, -0.20], [0.11, -0.16], [0.17, -0.10])]
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    stored = json.loads((ROOT / "calibration/twin/cameras.json").read_text(encoding="utf-8"))["cameras"]
    cameras = {v: Camera.from_dict(stored[v]) for v in ("dessus", "paysage")}
    pieces, found = filters(cameras["dessus"])
    erasures(pieces, cameras["dessus"], cameras)
    moments, arm, flow = replay()
    data = {"source": f"séance {SESSION.name}", "pieces": found, "translator": translator(), "train": training(),
            "replay": moments, "gesture": arm, "flow": flow}
    (ROOT / "presentation/src/site/lab-data.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    for p in found:
        print(p)
    print([(len(r["loss"]), len(r["eval"])) for r in data["train"]["runs"]], len(data["train"]["models"]))
    print(moments[0], moments[-1])


if __name__ == "__main__":
    main()
