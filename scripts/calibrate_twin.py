r"""Calibrate the three cameras of the v2 cell from recorded episodes (no arm, nothing is moved or modified).

For some episodes of the v2 datasets it reads the first frame of each camera, then:
  - fits the top camera ("dessus") on the four ArUco markers (needs its measured height),
  - builds a metric top view of the mat,
  - refines the fixed low camera ("paysage") and the PC camera ("pc", moved on purpose) on the mat.
The camera names are the final ones: the 19 October recordings carry "pc" and "paysage" swapped, which is fixed here
the same way as in `so101 prepare`.

Usage (PowerShell, from the repo):
  .venv\Scripts\python.exe scripts\calibrate_twin.py [--height 0.826] [--marker-side 0.048] [--every 5] [--datasets CERCLE_V2 ...]
Writes calibration/twin/cameras.json and prints a report.
"""
import argparse
import statistics
import sys
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from robot_control.modes.prepare import SWAPPED_CAMERA_DATASETS, needs_camera_swap  # noqa: E402
from robot_control.twin.calibration import (  # noqa: E402
    MARKER_SIDE_M,
    MatExtent,
    grid_pitch_mm,
    detect_markers,
    fit_top_camera,
    orthophoto,
    pose_from_markers,
    refine_side_camera,
)
from robot_control.twin.store import save_twin_cameras  # noqa: E402

ROOT = Path.home() / ".cache" / "huggingface" / "lerobot" / "helmo-ia"
OUTPUT = Path(__file__).resolve().parents[1] / "calibration" / "twin" / "cameras.json"
EXTENT = MatExtent()


def first_frames(dataset_name: str, every: int):
    """(episode, {final camera name: BGR image}) for the first frame of every `every`-th episode."""
    from lerobot.datasets import LeRobotDataset

    root = ROOT / f"so101_{dataset_name}"
    dataset = LeRobotDataset(f"helmo-ia/so101_{dataset_name}", root=root)
    episodes = np.array(dataset.hf_dataset["episode_index"])
    swap = needs_camera_swap(dataset_name)
    for episode in np.unique(episodes)[::every]:
        item = dataset[int(np.where(episodes == episode)[0][0])]
        images = {}
        for key, tensor in item.items():
            if key.startswith("observation.images."):
                name = key.rsplit(".", 1)[-1]
                if swap and name in ("pc", "paysage"):
                    name = "paysage" if name == "pc" else "pc"
                images[name] = (tensor.permute(1, 2, 0).numpy() * 255).round().astype(np.uint8)[:, :, ::-1].copy()
        yield int(episode), images


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--height", type=float, default=0.826, help="height of the top camera above the table, metres (86 cm measured "
                        "with markers taken at 50 mm; the mat grid says they are 48 mm, hence 82.6 cm)")
    parser.add_argument("--marker-side", type=float, default=MARKER_SIDE_M, help="printed side of the ArUco markers, metres")
    parser.add_argument("--every", type=int, default=5, help="use the first frame of every N-th episode")
    parser.add_argument("--datasets", nargs="+", default=list(SWAPPED_CAMERA_DATASETS))
    parser.add_argument("--out", type=Path, default=OUTPUT)
    args = parser.parse_args()

    samples = []  # (dataset, episode, images)
    for name in args.datasets:
        if not (ROOT / f"so101_{name}").exists():
            print(f"{name}: absent de ce PC, ignoré")
            continue
        for episode, images in first_frames(name, args.every):
            if {"dessus", "pc", "paysage"} <= set(images):
                samples.append((name, episode, images))
    print(f"{len(samples)} séries d'images")

    # 1. top camera: average the marker corners of all frames (the camera does not move)
    corner_sets = [detect_markers(images["dessus"]) for _, _, images in samples]
    complete = [c for c in corner_sets if len(c) == 4]
    mean_corners = {m: np.mean([c[m] for c in complete], 0) for m in complete[0]}
    spread = np.std([[c[m].mean(0) for m in sorted(c)] for c in complete], axis=0).max()
    top = fit_top_camera(mean_corners, height=args.height, side=args.marker_side)
    print(f"dessus : f {top.camera.f:.1f} px, k1 {top.camera.k1:.3f}, centre {np.round(top.camera.centre, 4).tolist()}, "
          f"erreur sur les marqueurs {top.rms_px:.2f} px (écart entre images {spread:.2f} px, {len(complete)} images)")

    # 2. metric top view of the mat (median over frames removes the arm and the pieces)
    tops = np.stack([orthophoto(images["dessus"], top.camera, EXTENT) for _, _, images in samples])
    ortho = np.median(tops, 0).astype(np.uint8)
    pitch = grid_pitch_mm(ortho, EXTENT.mm_per_px)
    print(f"pas du quadrillage du tapis sur la vue métrique : {pitch:.2f} mm (attendu 10 : un gros carré fait 5 cm)")

    # 3. side cameras
    fits = {"paysage": [], "pc": []}
    for dataset, episode, images in samples:
        for name in fits:
            observed = detect_markers(images[name])
            if not observed:
                continue
            start = pose_from_markers(observed, top.layout, f=top.camera.f)
            fit = refine_side_camera(images[name], ortho, EXTENT, start, markers=(top.layout, observed))
            fits[name].append((dataset, episode, fit))

    cameras = {"dessus": top.camera}
    report = {"dessus": {"f": top.camera.f, "rms_px": top.rms_px, "images": len(complete)}}
    moved = []
    for name, results in fits.items():
        good = [(d, e, f) for d, e, f in results if f.median_px < 2.0 and f.inliers >= 30]
        centres = np.array([f.camera.centre for _, _, f in good])
        focal = [f.camera.f for _, _, f in good]
        print(f"{name:8s}: {len(good)}/{len(results)} images retenues, f {statistics.median(focal):.1f} px "
              f"(± {statistics.pstdev(focal):.1f}), centre médian {np.round(np.median(centres, 0), 4).tolist()}, "
              f"dispersion du centre {np.round(centres.std(0) * 1000, 1).tolist()} mm, "
              f"erreur médiane {statistics.median(f.median_px for _, _, f in good):.2f} px")
        report[name] = {"images": len(good), "f_median": statistics.median(focal),
                        "centre_spread_mm": (centres.std(0) * 1000).round(1).tolist()}
        from robot_control.twin.camera import Camera

        median = statistics.median
        rvecs = np.median([f.camera.rvec for _, _, f in good], 0)
        tvecs = np.median([f.camera.tvec for _, _, f in good], 0)
        cameras[name] = Camera(f=median(focal), k1=median(f.camera.k1 for _, _, f in good), rvec=rvecs, tvec=tvecs)
        if name == "pc":
            moved = [{"dataset": d, "episode": e, "camera": f.camera.to_dict(), "median_px": f.median_px}
                     for d, e, f in good]

    save_twin_cameras(
        args.out, cameras, top.layout, moved_poses=moved,
        extra={"date": datetime.now().strftime("%Y-%m-%d %H:%M"), "marker_side_m": args.marker_side, "grid_pitch_mm": round(float(pitch), 2),
               "mat_extent": [EXTENT.x0, EXTENT.x1, EXTENT.y0, EXTENT.y1],
               "top_camera_height_m": args.height, "report": report,
               "note": "paysage = vue basse fixe, pc = caméra du PC (bougée exprès, voir moved_poses)"},
    )
    cv2.imwrite(str(args.out.with_name("mat_top_view.png")), ortho)
    print("écrit :", args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
