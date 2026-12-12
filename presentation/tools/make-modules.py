"""Pictures and curves of modules D, H and I, from one real session. Read-only on the recordings.

    .venv\\Scripts\\python.exe presentation\\tools\\make-modules.py      (from the repository root)
"""

import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from robot_control.target.conformity import analyse  # noqa: E402
from robot_control.target.masking import erase, piece_region  # noqa: E402
from robot_control.twin.camera import Camera  # noqa: E402

SESSION = ROOT / "robot_control_data/recordings/20261208-101835"
FRAME, EMPTY = 820, 4680
OUT = ROOT / "presentation/public/modules"
DROP = (1550, 1570, 1590, 1630)      # images of the star's drop, seen from above (the side view loses the arm)
TRIES = (("raté", 2388), ("tenu", 2887))   # two real tries on the green star: first tick of each


def read(view, index):
    return cv2.imread(str(SESSION / f"images/{view}/{index:06d}.jpg"))


def save(name, image):
    cv2.imwrite(str(OUT / name), image, [cv2.IMWRITE_JPEG_QUALITY, 90])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    stored = json.loads((ROOT / "calibration/twin/cameras.json").read_text(encoding="utf-8"))["cameras"]
    cameras = {v: Camera.from_dict(stored[v]) for v in ("dessus", "paysage")}
    rgb = lambda image: cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    top, empty_top = read("dessus", FRAME), read("dessus", EMPTY)
    pieces = analyse(rgb(top), rgb(empty_top), cameras["dessus"], ignore_shapes=frozenset())
    # the asked piece is the one the arm will take (the hexagon, image position 273, 213): every other one is erased
    others = [p for p in pieces if np.hypot(*(p.outline_px.mean(0) - (273, 213))) > 20]
    for view, camera in cameras.items():
        frame, empty = read(view, FRAME), read(view, EMPTY)
        erased = frame.copy()
        for piece in others:
            region = piece_region(piece, cameras["dessus"], camera, frame.shape[:2])
            erased = erase(erased, region, frame, empty)
        save(f"efface-{view}-avant.jpg", frame)
        save(f"efface-{view}-apres.jpg", erased)

    for i, index in enumerate(DROP, 1):
        save(f"depose-{i}.jpg", read("dessus", index))

    rows = {r["tick"]: r for r in json.loads((SESSION / "episode.json").read_text(encoding="utf-8"))["rows"]}
    data = {"source": f"séance {SESSION.name}", "tries": []}
    for kind, start in TRIES:
        end_of_model = next(t for t in range(start, start + 600) if rows[t]["phase"] == "fin")
        if kind == "raté":       # up to the most closed reading, before the arm reopens to leave
            last = min(range(end_of_model, end_of_model + 25), key=lambda t: rows[t]["state"][5])
        else:                    # the piece is held and the drop has started
            last = end_of_model + 60
        ticks = range(last - 100, last + 1)
        data["tries"].append({"kind": kind, "opening": [round(rows[t]["state"][5], 1) for t in ticks],
                              "order": [round(rows[t]["action"][5], 1) for t in ticks]})
    (ROOT / "presentation/src/site/modules-data.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    print(len(pieces), "pièces,", len(others), "effacées")
    for t in data["tries"]:
        print(t["kind"], t["opening"][-1], t["order"][-1], max(t["opening"]))


if __name__ == "__main__":
    main()
