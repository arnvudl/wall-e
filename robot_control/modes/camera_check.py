"""Camera setup against the reference images (calibration/cameras/):

- identify: find which camera index shows which view, without guessing (the
  laptop webcam matches nothing and is ignored), and remember it;
- align: one camera at a time, live, with the reference outline drawn on top,
  the measured offset and what to do; the operator validates each view;
- references: replace the reference images, from a recorded episode or from
  the cameras as they are now (when the cell is rebuilt on purpose).

Not exercised against the real cameras yet — see docs/archive/v1.md.
"""

from __future__ import annotations

import time
import json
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


ALIGN_WINDOW = "Recalage des cameras"
# Without a single frame for this long, the view is reported as "pas d'image".
NO_FRAME_SECONDS = 3.0


def align_key_action(key: int) -> str | None:
    if key in (13, 10):
        return "valider"
    if key == ord("n"):
        return "passer"
    if key == ord("o"):
        return "affichage"
    if key in (ord("q"), 27):
        return "quitter"
    return None


def align_summary(views: list[str], results: dict[str, tuple[str, str]]) -> str:
    lines = ["Bilan du recalage :"]
    for view in views:
        if view in results:
            outcome, status = results[view]
            lines.append(f"  {view} : {outcome} (dernier statut : {status})")
        else:
            lines.append(f"  {view} : pas vue")
    return "\n".join(lines)


def _align_one_view(view: str, index: int, reference, edges) -> tuple[str, str]:
    """Live alignment of one camera, alone on the USB bus. Returns (action, last status)."""
    import cv2

    from robot_control.hardware.cameras import open_camera

    capture = open_camera(index)
    mode_index = 0
    status = "pas d'image"
    last_hint = None
    last_frame_at = time.monotonic()
    try:
        while True:
            ok, frame = capture.read()
            if ok:
                last_frame_at = time.monotonic()
                alignment = estimate_alignment(reference, frame)
                status = alignment_status(alignment)
                tile = overlay(frame, reference, edges, OVERLAY_MODES[mode_index])
                if alignment is None:
                    text = "vue non reconnue"
                else:
                    text = f"{status}  dx {alignment.dx:+.0f}px dy {alignment.dy:+.0f}px  {alignment.angle:+.1f} deg"
                color = STATUS_COLORS[status]
                hint = movement_hints(alignment)[0]
                if hint != last_hint:
                    print(f"  [{view}] {hint}")
                    last_hint = hint
            else:
                tile = reference.copy() // 4
                text = "pas d'image : cable USB ou index (menu 2 -> 4)"
                color = (0, 0, 255)
                if time.monotonic() - last_frame_at > NO_FRAME_SECONDS:
                    status = "pas d'image"
            cv2.putText(tile, view, (8, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
            cv2.rectangle(tile, (0, tile.shape[0] - 34), (tile.shape[1], tile.shape[0]), (0, 0, 0), -1)
            cv2.putText(tile, text, (8, tile.shape[0] - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
            cv2.imshow(ALIGN_WINDOW, tile)
            action = align_key_action(cv2.waitKey(30) & 0xFF)
            if cv2.getWindowProperty(ALIGN_WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                action = "quitter"
            if action == "affichage":
                mode_index = (mode_index + 1) % len(OVERLAY_MODES)
            elif action is not None:
                return action, status
    finally:
        capture.release()


def run_align(config_path: Path, refs_dir: Path) -> int:
    """One view at a time: only one camera is open, so a USB port shared by
    several cameras cannot leave some of them black. The status is a guide;
    the operator validates each view by eye."""
    import cv2

    references = load_references(refs_dir)
    cameras = {view: index for view, index in load_cameras(config_path).items() if view in references}
    if not references or not cameras:
        print("Références ou caméras manquantes : faites d'abord « Reconnaître les caméras ».")
        return 1

    print(
        "\nRecalage, une vue à la fois — dans la fenêtre :\n"
        "  Les contours magenta montrent la scène de référence. Bougez la caméra jusqu'à ce qu'ils se superposent\n"
        "  aux repères fixes : scotchs, boîte, pied du bras. Le bras doit être en pose de repos.\n"
        "  Le statut (ok / proche / à corriger) est une aide : c'est vous qui validez.\n"
        "  Entrée = valider la vue   n = passer sans valider   o = affichage (contours / mélange / direct)\n"
        "  q ou Échap = arrêter.  Cliquez d'abord dans la fenêtre pour que les touches arrivent.\n"
    )
    views = list(cameras)
    results: dict[str, tuple[str, str]] = {}
    try:
        for view in views:
            print(f"\n--- {view} (caméra {cameras[view]}) ---")
            action, status = _align_one_view(view, cameras[view], references[view], reference_edges(references[view]))
            if action == "quitter":
                break
            results[view] = ("validée" if action == "valider" else "passée", status)
    finally:
        cv2.destroyAllWindows()
    print("\n" + align_summary(views, results))
    if not all(results.get(view, ("",))[0] == "validée" for view in views):
        return 1
    return align_production_dji()


def align_production_dji(settings_file=None) -> int:
    """The fourth startup view uses its own profile, never a fourth SmolVLA input."""
    from robot_control.auto.dji_alignment import run_guide

    project=Path(__file__).resolve().parents[2]
    settings_file=Path(settings_file) if settings_file is not None else project/'robot_control_data/link/dji.json'
    try:
        if not settings_file.exists():
            print('DJI non configurée : contrôle des trois vues du modèle terminé.')
            return 0
        settings=json.loads(settings_file.read_text(encoding='utf-8'))
        if settings.get('enabled') is not True:
            print('DJI désactivée sur ce PC : contrôle des trois vues du modèle terminé.')
            return 0
        profile=Path(settings['profile'])
        if not profile.is_absolute():profile=project/profile
        print('\n--- 4e caméra : DJI Osmo Action 6 (mesure Romo) ---')
        print('Validez la vue avec Entrée ; Q ou fermeture de la fenêtre annule le démarrage.')
        code=run_guide(profile,require_confirmation=True)
        print('DJI : validée ; les quatre caméras sont prêtes.' if code==0 else 'DJI : non validée. Démarrage annulé.')
        return code
    except Exception as error:
        print(f'DJI : contrôle impossible ({error}). Vérifiez Webcam/USB et le profil. Démarrage annulé.')
        return 1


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
