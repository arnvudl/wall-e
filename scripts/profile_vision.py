"""Compare full-batch versus early-refusal camera work on saved pictures; no hardware or network."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import statistics
import sys
import time

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from robot_control.link import camera_pose as cp
from robot_control.twin.store import load_twin_cameras


def main():
    parser = argparse.ArgumentParser(description="Comparer le coût des refus caméra sur des images enregistrées.")
    parser.add_argument("folder", type=Path)
    parser.add_argument("--scene", default="etoile-1")
    parser.add_argument("--shape", default="ETOILE", choices=tuple(cp.SHAPES))
    parser.add_argument("--rounds", type=int, default=3)
    args = parser.parse_args()
    stored = load_twin_cameras(args.folder / "calibration.json")
    empty = cv2.imread(str(args.folder / "empty.png"))
    pictures = [cv2.imread(str(args.folder / f"{args.scene}-{i:02}.png")) for i in range(cp.PICTURES)]
    if empty is None or any(picture is None for picture in pictures) or args.rounds < 1:
        parser.error("Il faut empty.png et sept images lisibles, et rounds >= 1.")
    empty = cv2.cvtColor(empty, cv2.COLOR_BGR2RGB)
    origin = cp.load_origin()

    def run(early):
        start = time.perf_counter()
        frames, processed, outcome = [], 0, "acceptée"
        try:
            for picture in pictures:
                camera = cp.camera_from_picture(picture, stored.cameras["dessus"], stored.layout)
                detected = cp.detect_pieces(picture, empty, camera, origin)
                processed += 1
                if early:
                    cp.validate_frame(detected, args.shape, origin, processed)
                frames.append(detected)
            cp.pose_from_detections(frames, args.shape, origin)
        except cp.MeasureRefused as error:
            outcome = str(error)
        return {"seconds": time.perf_counter() - start, "pictures_processed": processed, "outcome": outcome}

    # Warm both paths; alternate to reduce order and first-import bias.
    run(False)
    run(True)
    samples = {"full_batch": [], "early_refusal": []}
    for _ in range(args.rounds):
        for name, early in (("full_batch", False), ("early_refusal", True)):
            samples[name].append(run(early))
    result = {name: {"median_seconds": round(statistics.median(v["seconds"] for v in rows), 4),
                     "pictures_processed": rows[-1]["pictures_processed"], "outcome": rows[-1]["outcome"]}
              for name, rows in samples.items()}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
