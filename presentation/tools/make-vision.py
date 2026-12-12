"""Pictures and numbers of page B, computed with the project's own code on one real session. Read-only on the recordings.

    .venv\\Scripts\\python.exe presentation\\tools\\make-vision.py      (from the repository root)
"""

import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from robot_control.target import crosscheck  # noqa: E402
from robot_control.target.conformity import MIN_SATURATION, analyse  # noqa: E402
from robot_control.target.masking import match_brightness  # noqa: E402
from robot_control.twin.calibration import detect_markers, marker_corners_world  # noqa: E402
from robot_control.twin.camera import Camera  # noqa: E402

SESSION = ROOT / "robot_control_data/recordings/20261208-101835"
FRAME, EMPTY = 820, 4680          # four pieces in the pick zone / same session, pick zone empty and arm parked
OUT = ROOT / "presentation/public/vision"
VIEWS = ("dessus", "paysage", "pc")
MAT = ((-0.04, 0.57), (-0.405, 0.043))
NAMES = {(238, 125): "orange", (273, 213): "hexa", (312, 126): "etoile", (319, 210): "triangle"}


def read(view, index):
    return cv2.imread(str(SESSION / f"images/{view}/{index:06d}.jpg"))


def save(name, image, quality=90):
    cv2.imwrite(str(OUT / name), image, [cv2.IMWRITE_JPEG_QUALITY, quality])


def rgb(image):
    return cv2.cvtColor(image, cv2.COLOR_BGR2RGB)


def errors(camera, world, seen):
    return float(np.mean([np.linalg.norm(camera.project(world[m]) - seen[m], axis=1).mean() for m in seen]))


def mat_texture(camera, image):
    """The mat seen straight from above (2 px per mm), the parked arm covered by the mat just below it, mirrored."""
    (x0, x1), (y0, y1) = MAT
    xs, ys = np.meshgrid(np.arange(x0, x1, 0.0005), np.arange(y1, y0, -0.0005))
    pixels = camera.project(np.c_[xs.ravel(), ys.ravel(), np.zeros(xs.size)]).astype(np.float32)
    flat = cv2.remap(image, pixels[:, 0].reshape(xs.shape), pixels[:, 1].reshape(xs.shape), cv2.INTER_CUBIC)
    col = lambda x: int((x - x0) / 0.0005)
    row = lambda y: int((y1 - y) / 0.0005)
    a, b, c, d = col(0.202), col(0.345), row(0.043), row(-0.175)
    clean = flat[d:row(-0.285), a:b][::-1]
    flat[c:d, a:b] = np.pad(clean, ((d - c - len(clean), 0), (0, 0), (0, 0)), mode="reflect")
    return flat


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    stored = json.loads((ROOT / "calibration/twin/cameras.json").read_text(encoding="utf-8"))
    layout = {int(k): tuple(v) for k, v in stored["layout"].items()}
    world = marker_corners_world(layout)
    data = {"source": f"séance {SESSION.name}, image {FRAME}", "cameras": {}, "markers": [], "recal": {}, "pieces": []}
    cameras, frames = {}, {v: read(v, FRAME) for v in VIEWS}

    for view in VIEWS:
        frame = frames[view]
        seen = {m: c for m, c in detect_markers(rgb(frame)).items() if m in layout}
        old = Camera.from_dict(stored["cameras"][view])
        points = np.concatenate([world[m] for m in seen])
        pixels = np.concatenate([np.asarray(seen[m], float) for m in seen])
        matrix = np.array([[old.f, 0, 320], [0, old.f, 180], [0, 0, 1.0]])
        distortion = np.array([old.k1, 0, 0, 0.0])
        _, rvec, tvec = cv2.solvePnP(points, pixels, matrix, distortion, old.rvec.reshape(3, 1).copy(),
                                     old.tvec.reshape(3, 1).copy(), True)
        camera = cameras[view] = Camera(old.f, old.k1, rvec.ravel(), tvec.ravel())
        data["cameras"][view] = {"f": camera.f, "k1": camera.k1, "R": camera.rotation.tolist(), "C": camera.centre.tolist()}
        data["markers"] += [{"view": view, "id": m, "world": world[m].tolist(), "pixels": np.asarray(seen[m]).tolist()} for m in seen]
        data["recal"][view] = {"before": round(errors(old, world, seen), 1), "after": round(errors(camera, world, seen), 1)}
        save(f"pov-{view}.jpg", cv2.undistort(frame, matrix, distortion), 92)
        save(f"cam-{view}.jpg", frame, 92)

        # close-up of one marker: where the stored calibration expects it (orange) and where it is (white)
        first = min(seen)
        centre = np.asarray(seen[first]).mean(0)
        x, y = (centre - 45).astype(int)
        x, y = max(x, 0), max(y, 0)
        crop = cv2.resize(frame[y:y + 90, x:x + 90], None, fx=6, fy=6, interpolation=cv2.INTER_CUBIC)
        for cam, colour, name in ((old, (0, 140, 255), "avant"), (camera, (255, 255, 255), "apres")):
            picture = crop.copy()
            outline = ((cam.project(world[first]) - [x, y]) * 6).round().astype(np.int32)
            cv2.polylines(picture, [outline], True, colour, 5, cv2.LINE_AA)
            save(f"aruco-{view}-{name}.jpg", picture)

    top, frame = cameras["dessus"], frames["dessus"]
    empty = read("dessus", EMPTY)
    pieces = analyse(rgb(frame), rgb(empty), top, ignore_shapes=frozenset())

    # the five steps of the detection, on the mat only
    u, v = top.project(np.array([[x, y, 0] for x in MAT[0] for y in MAT[1]])).T
    box = (slice(max(int(v.min()), 0), min(int(v.max()), 360)), slice(int(u.min()), min(int(u.max()), 640)))
    big = lambda image: cv2.resize(image[box], None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
    matched = cv2.cvtColor(match_brightness(rgb(frame), rgb(empty)), cv2.COLOR_RGB2BGR)
    changed = (np.abs(matched.astype(int) - empty.astype(int)).max(2) > 25).astype(np.uint8)
    changed = cv2.morphologyEx(changed, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    coloured = changed & (cv2.cvtColor(matched, cv2.COLOR_BGR2HSV)[..., 1] >= MIN_SATURATION)
    save("etape-1.jpg", big(frame))
    save("etape-2.jpg", big(empty))
    save("etape-3.jpg", big(cv2.cvtColor(changed * 255, cv2.COLOR_GRAY2BGR)))
    save("etape-4.jpg", big(np.where(coloured[..., None] > 0, frame, frame // 6).astype(np.uint8)))
    drawn = big(frame)
    for p in pieces:
        outline = ((p.outline_px - [box[1].start, box[0].start]) * 3).round().astype(np.int32)
        cv2.polylines(drawn, [outline], True, (255, 255, 255), 3, cv2.LINE_AA)
    save("etape-5.jpg", drawn)

    side_empty = rgb(read("paysage", EMPTY))
    side = rgb(frames["paysage"])
    for p in pieces:
        middle = p.outline_px.mean(0)
        key = NAMES[min(NAMES, key=lambda k: np.hypot(*(middle - k)))]
        x, y = middle.round().astype(int)
        save(f"px-{key}.png", frame[y - 14:y + 14, x - 14:x + 14])
        mask = np.zeros(frame.shape[:2], np.uint8)
        cv2.fillPoly(mask, [p.outline_px.round().astype(np.int32)], 1)
        colour = np.median(frame[mask > 0], axis=0)[::-1]
        at = cameras["paysage"].project(np.array([[*p.centre_m, crosscheck.PIECE_CENTRE_Z]]))[0]
        data["pieces"].append({
            "key": key, "label": p.label, "colour": p.colour, "rgb": [int(c) for c in colour],
            "centre": [round(c, 5) for c in p.centre_m], "area": round(p.area_mm2),
            "width": int(np.ptp(p.outline_px[:, 0])), "height": int(np.ptp(p.outline_px[:, 1])),
            "outline": top.backproject_to_plane(p.outline_px, z=0.0135)[:, :2].round(5).tolist(),
            "sidePixels": crosscheck.pixels_of_colour(side, side_empty, cameras["paysage"], p.centre_m, p.colour),
            "side": at.round(1).tolist(),
        })
    spot = (0.30, -0.17)            # middle of the mat, nothing there on that frame
    data["crosscheck"] = {
        "threshold": crosscheck.MIN_PIXELS, "radius": crosscheck.RADIUS_PX,
        "emptySpot": {"at": cameras["paysage"].project(np.array([[*spot, 0.007]]))[0].round(1).tolist(),
                      "pixels": crosscheck.pixels_of_colour(side, side_empty, cameras["paysage"], spot, "orange")},
    }
    state = next(r["state"] for r in json.loads((SESSION / "episode.json").read_text(encoding="utf-8"))["rows"] if r["image"] == FRAME)
    arm = json.loads((ROOT / "calibration/twin/arm_base.json").read_text(encoding="utf-8"))
    joints = ("shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll")
    data["arm"] = {"base": [arm["x_m"], arm["y_m"], arm["z_m"]], "yaw": arm["yaw_deg"],
                   "joints": {n: state[i] + arm["joint_offsets_deg"].get(n, 0) for i, n in enumerate(joints)}}
    data["mat"] = {"x": MAT[0], "y": MAT[1]}
    save("tapis.jpg", mat_texture(top, empty), 88)
    (ROOT / "presentation/src/site/vision-data.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    for p in data["pieces"]:
        print(p["key"], p["label"], p["width"], "x", p["height"], "px, côté:", p["sidePixels"])
    print(data["recal"], data["crosscheck"]["emptySpot"])


if __name__ == "__main__":
    main()
