"""Camera setup against the reference images (calibration/cameras/):

- identify: find which camera index shows which view, without guessing (the
  laptop webcam matches nothing and is ignored), and remember it;
- align: live view of every camera with the reference outline drawn on top,
  the measured offset and what to do, until each view says "ok";
- references: replace the reference images, from a recorded episode or from
  the cameras as they are now (when the cell is rebuilt on purpose).

Not exercised against the real cameras yet — see docs/roadmap-entrainement.md.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Callable

from robot_control.hardware.camera_store import load_cameras, save_cameras
from robot_control.vision.camera_alignment import (
    alignment_status,
    estimate_alignment,
    identify_cameras,
    movement_hints,
    overlay,
    reference_edges,
)
from robot_control.vision.references import (
    extract_dataset_references,
    load_references,
    references_source,
    save_references,
)

MAX_CAMERA_INDEX = 6
STATUS_COLORS = {"ok": (0, 200, 0), "proche": (0, 200, 255), "à corriger": (0, 0, 255), "introuvable": (0, 0, 255)}
OVERLAY_MODES = ("contours", "melange", "direct")


def _grab(capture, warmup: int = 5):
    frame = None
    for _ in range(warmup):
        ok, image = capture.read()
        if ok:
            frame = image
    return frame


def probe_frames(max_index: int = MAX_CAMERA_INDEX) -> dict:
    from robot_control.hardware.cameras import open_camera

    frames = {}
    for index in range(max_index + 1):
        capture = open_camera(index)
        frame = _grab(capture) if capture.isOpened() else None
        capture.release()
        if frame is not None:
            frames[index] = frame
    return frames


def run_identify(config_path: Path, refs_dir: Path, input_fn: Callable[[str], str] = input) -> int:
    references = load_references(refs_dir)
    if not references:
        print(f"Aucune image de référence dans {refs_dir}. Créez-les d'abord (menu Caméras → références).")
        return 1
    print(f"Références : {references_source(refs_dir)}")
    print("Recherche des caméras (quelques secondes)...")
    frames = probe_frames()
    if not frames:
        print("Aucune caméra détectée : vérifiez les câbles USB (un port USB du PC par caméra).")
        return 1

    mapping, scores = identify_cameras(frames, references)
    print("\nCorrespondances (points communs avec la référence) :")
    for index in sorted(frames):
        best = max(references, key=lambda view: scores[(view, index)])
        chosen = next((view for view, i in mapping.items() if i == index), None)
        label = f"→ {chosen}" if chosen else "→ ignorée (pas une vue de la cellule)"
        print(f"  index {index} : meilleur score {scores[(best, index)]:>4} ({best})  {label}")

    missing = sorted(set(references) - set(mapping))
    if missing:
        print(
            f"\nVue(s) non reconnue(s) : {', '.join(missing)}. Caméra débranchée, masquée, ou trop déplacée. "
            "Rebranchez-la, ou configurez les index à la main (menu Avancé)."
        )
        if not mapping or input_fn("Enregistrer quand même les vues reconnues ? (o/N) : ").strip().lower() != "o":
            return 1
    save_cameras(config_path, mapping)
    print(f"Caméras mémorisées : {mapping}")
    return 0


def run_align(config_path: Path, refs_dir: Path) -> int:
    import cv2
    import numpy as np

    from robot_control.hardware.cameras import open_camera
    from robot_control.modes.photo import build_mosaic

    references = load_references(refs_dir)
    cameras = {view: index for view, index in load_cameras(config_path).items() if view in references}
    if not references or not cameras:
        print("Références ou caméras manquantes : faites d'abord « Reconnaître les caméras ».")
        return 1

    edges = {view: reference_edges(image) for view, image in references.items()}
    captures = {view: open_camera(index) for view, index in cameras.items()}
    print(
        "\nRecalage — dans la fenêtre :\n"
        "  Les contours magenta montrent la scène de référence. Bougez la caméra jusqu'à ce qu'ils se superposent\n"
        "  au tapis, aux scotchs et à la boîte, et que la vue indique « ok ». Le bras doit être en pose de repos.\n"
        "  o = changer d'affichage (contours / mélange / direct)   q, Échap ou la croix = quitter\n"
    )
    mode_index = 0
    last_hints: dict[str, str] = {}
    try:
        while True:
            tiles = {}
            for view, capture in captures.items():
                ok, frame = capture.read()
                if not ok:
                    tiles[view] = None
                    continue
                alignment = estimate_alignment(references[view], frame)
                status = alignment_status(alignment)
                tile = overlay(frame, references[view], edges[view], OVERLAY_MODES[mode_index])
                color = STATUS_COLORS[status]
                if alignment is None:
                    text = "vue non reconnue"
                else:
                    text = f"{status}  dx {alignment.dx:+.0f}px dy {alignment.dy:+.0f}px  {alignment.angle:+.1f} deg"
                cv2.rectangle(tile, (0, tile.shape[0] - 34), (tile.shape[1], tile.shape[0]), (0, 0, 0), -1)
                cv2.putText(tile, text, (8, tile.shape[0] - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
                tiles[view] = tile
                hint = movement_hints(alignment)[0]
                if last_hints.get(view) != hint:
                    print(f"  [{view}] {hint}")
                    last_hints[view] = hint
            mosaic = build_mosaic(tiles, tile_width=480)
            cv2.imshow("Recalage des cameras", mosaic)
            key = cv2.waitKey(30) & 0xFF
            if key == ord("o"):
                mode_index = (mode_index + 1) % len(OVERLAY_MODES)
            closed = cv2.getWindowProperty("Recalage des cameras", cv2.WND_PROP_VISIBLE) < 1
            if key in (ord("q"), 27) or closed:
                break
    finally:
        for capture in captures.values():
            capture.release()
        cv2.destroyAllWindows()
    return 0


def run_references_from_dataset(dataset_root: Path, refs_dir: Path, episode: int = 0) -> int:
    if not (Path(dataset_root) / "meta" / "info.json").exists():
        print(f"Enregistrement introuvable : {dataset_root}")
        return 1
    images = extract_dataset_references(dataset_root, episode)
    save_references(refs_dir, images, f"{Path(dataset_root).name}, épisode {episode}")
    print(f"Références mises à jour depuis {Path(dataset_root).name} (épisode {episode}) : {', '.join(sorted(images))}")
    print("Pensez à les valider dans Git pour que l'autre PC les ait aussi.")
    return 0


def run_capture_references(config_path: Path, refs_dir: Path, input_fn: Callable[[str], str] = input) -> int:
    from robot_control.hardware.cameras import open_camera

    cameras = load_cameras(config_path)
    if not cameras:
        print("Caméras pas encore configurées (menu Avancé → configuration manuelle des caméras).")
        return 1
    print(
        "ATTENTION : les modèles déjà entraînés ont appris avec les références actuelles. Ne remplacez les "
        "références que si la cellule a été refaite volontairement (et qu'on réenregistre ensuite)."
    )
    if input_fn("Remplacer les références par ce que voient les caméras maintenant ? (oui/N) : ").strip().lower() != "oui":
        print("Annulé.")
        return 1
    images = {}
    for view, index in cameras.items():
        capture = open_camera(index)
        frame = _grab(capture, warmup=10) if capture.isOpened() else None
        capture.release()
        if frame is None:
            print(f"Caméra '{view}' (index {index}) illisible : annulé.")
            return 1
        images[view] = frame
    save_references(refs_dir, images, f"caméras en direct ({time.strftime('%Y-%m-%d %H:%M')})")
    print(f"Références remplacées : {', '.join(sorted(images))}. Pensez à les valider dans Git.")
    return 0
