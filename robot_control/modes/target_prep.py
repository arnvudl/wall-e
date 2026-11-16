"""`so101 cible` and `so101 depose`: the v2 training data, from a prepared dataset (so101 prepare) or a recording.

cible: from so101_<NAME>_train and so101_<NAME>_test, writes the two datasets of the decisive comparison (report E4):
  so101_<NAME>_cible_{train,test}  episodes cut after the grasp, state = [q_t ; q*] (10 values);
  so101_<NAME>_coupe_{train,test}  the same episodes, cut the same way, state = q_t (6 values): the baseline.
  The translator ĝ is fitted on the training episodes only (never on the test ones) and kept in
  calibration/traducteur_v2.json; a share η of the training episodes gets its prediction instead of the true posture.
depose: drop paths per cell of the exchange zone, taken from the demonstrations (robot_control/target/drops.py).

Nothing is sent anywhere and the source folders are only read.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Callable

import numpy as np

from robot_control.target.plan import PREDICTED_SHARE

PROJECT = Path(__file__).resolve().parents[2]
TRANSLATOR_FILE = PROJECT / "calibration" / "traducteur_v2.json"
# A demo path is kept for a cell only if it releases within this distance of the cell's centre.
MAX_MISS_M = 0.015


def fit_translator(targets, log=print):
    from robot_control.target.translator import TARGET_JOINTS, Translator, choose_degree

    positions = np.array([t.position for t in targets])
    postures = np.array([t.true_posture for t in targets])
    degree, errors = choose_degree(positions, postures)
    translator = Translator.fit(positions, postures, degree)
    log(f"  Traducteur : degré {degree}, {len(targets)} saisies ; erreur sur des zones jamais vues : "
        + ", ".join(f"{name} {value:.1f}°" for name, value in zip(TARGET_JOINTS, errors[degree])))
    return translator, degree, errors


def build_variants(source: Path, destinations: dict[str, Path], targets, add_target_to: str) -> None:
    from robot_control.target.dataset_edit import write_edited_copy

    plans = {t.episode: (t.length, t.target) for t in targets}
    for variant, destination in destinations.items():
        write_edited_copy(source, destination, plans, add_target=variant == add_target_to)


def run_target(name: str, home: Path, share: float = PREDICTED_SHARE, input_fn: Callable[[str], str] = input, log=print) -> int:
    from robot_control.modes.record import DATASET_ORG
    from robot_control.target.collect import collect_targets
    from robot_control.target.plan import assign_targets

    org = Path(home) / DATASET_ORG
    sources = {split: org / f"so101_{name}_{split}" for split in ("train", "test")}
    missing = [str(p) for p in sources.values() if not (p / "meta" / "info.json").is_file()]
    if missing:
        log("Jeu préparé introuvable : " + ", ".join(missing) + "\nLancez d'abord « Préparer les données » (menu 4 → 4).")
        return 1
    outputs = {split: {"cible": org / f"so101_{name}_cible_{split}", "coupe": org / f"so101_{name}_coupe_{split}"}
               for split in sources}
    existing = [str(p) for split in outputs.values() for p in split.values() if p.exists()]
    if existing:
        log("Existe déjà : " + ", ".join(existing) + ". Choisissez un autre nom ou mettez-les à la corbeille.")
        return 1

    collected = {}
    for split, source in sources.items():
        log(f"Saisies de {source.name} (signal de la pince, position de la pièce)...")
        targets, without = collect_targets(source, progress=log)
        collected[split] = targets
        cameras = sum(t.position_source == "camera" for t in targets)
        log(f"  {len(targets)} saisies ({cameras} placées par la caméra, les autres par le bout de la pince)"
            + (f" ; sans prise, laissés de côté : épisodes {', '.join(map(str, without))}" if without else ""))

    translator, degree, errors = fit_translator(collected["train"], log)
    assign_targets(collected["train"], translator, share=share)
    assign_targets(collected["test"], None)            # test: always the true posture
    kept = sum(t.length for t in collected["train"])
    log(f"  Entraînement : {sum(t.predicted for t in collected['train'])} épisodes sur {len(collected['train'])} reçoivent la "
        f"posture du traducteur ({share:.0%}) ; {kept} images gardées après la coupe.")
    if input_fn("Écrire les jeux « cible » et « coupe » ? (o/N) : ").strip().lower() != "o":
        log("Annulé.")
        return 0
    for split, source in sources.items():
        log(f"  Écriture de so101_{name}_cible_{split} et so101_{name}_coupe_{split}...")
        build_variants(source, outputs[split], collected[split], add_target_to="cible")
    translator.save(TRANSLATOR_FILE, extra={
        "date": f"{datetime.now():%Y-%m-%d %H:%M}", "jeu": f"so101_{name}_train", "saisies": len(collected["train"]),
        "erreur_zones_jamais_vues_deg": {str(d): [round(float(v), 2) for v in e] for d, e in errors.items()},
        "note": "position de la pièce (m, repère ArUco 0) -> posture de saisie (degrés LeRobot) ; ajusté sur l'entraînement seul"})
    log(f"Traducteur gardé : {TRANSLATOR_FILE}")
    log(f"Prêts à entraîner : so101_{name}_cible_train (avec posture cible) et so101_{name}_coupe_train (sans), "
        "mêmes épisodes, même coupe. Commandes : menu 4 → 8.")
    return 0


def run_drops(datasets: list[str], rows: int = 2, columns: int = 2, log=print) -> int:
    from robot_control.rerun_view.episode import dataset_root, list_episodes, read_episode
    from robot_control.rerun_view.kinematics import ArmKinematics
    from robot_control.target.drops import DROPS_DIR, DropPath, cell_centres, choose_paths, extract_drop, save_paths
    from robot_control.twin.grasps import grasp_frames
    from robot_control.twin.scene import load_scene

    zone = load_scene()["zones"]["exchange"]
    kinematics = ArmKinematics.from_file()
    candidates = []
    for dataset in datasets:
        root = dataset_root(dataset)
        if not root.is_dir():
            log(f"  {dataset} : introuvable sur ce PC, ignoré")
            continue
        for episode in list_episodes(root):
            data = read_episode(root, episode)
            frames = grasp_frames(data.states, data.actions)
            if frames is None:
                continue
            orders, release = extract_drop(data.actions, *frames)
            candidates.append(DropPath("", orders, release, kinematics.tool_point(data.states[frames[1]]), f"{dataset} {episode}"))
    if not candidates:
        log("Aucune démonstration avec prise et dépôt.")
        return 1
    centres = cell_centres(zone, rows, columns)
    trash = [c for c in candidates if c.source.startswith("POUBELLE")]
    candidates = [c for c in candidates if not c.source.startswith("POUBELLE")]
    if trash:
        box = load_scene()["box"]
        found_trash = choose_paths(trash, {"poubelle": np.array([np.mean(box["x"]), np.mean(box["y"])])})
        if found_trash:
            path = found_trash["poubelle"]
            save_paths(found_trash, DROPS_DIR, extra={"date": f"{datetime.now():%Y-%m-%d %H:%M}",
                                                       "note": "trajet tiré d'une démonstration ; ordres LeRobot à 30 par seconde"})
            log(f"  poubelle : {path.source}, lâcher à ({path.release_point[0]:.3f} ; {path.release_point[1]:.3f}) m, "
                f"{len(path.orders) / 30:.1f} s")
    found = choose_paths(candidates, centres)
    chosen = {n: p for n, p in found.items() if np.linalg.norm(p.release_point[:2] - centres[n]) <= MAX_MISS_M}
    save_paths(chosen, DROPS_DIR, extra={"date": f"{datetime.now():%Y-%m-%d %H:%M}", "grille": [rows, columns],
                                         "note": "trajet tiré d'une démonstration ; ordres LeRobot à 30 par seconde"})
    log(f"{len(candidates)} démonstrations, grille {rows} x {columns} sur la zone d'échange :")
    for name, path in found.items():
        miss = np.linalg.norm(path.release_point[:2] - centres[name]) * 1000
        if name in chosen:
            log(f"  {name} : {path.source}, lâcher à {miss:.0f} mm du centre de la case, {len(path.orders) / 30:.1f} s")
        else:
            log(f"  {name} : aucune démo ne lâche assez près (la plus proche à {miss:.0f} mm) : à enregistrer au leader")
    log(f"Trajets gardés dans {DROPS_DIR}")
    return 0


def run_erase(datasets: list[str], home: Path, log=print) -> int:
    """Erased copies (pieces other than the target) of the given recordings, e.g. the MULTI ones."""
    from robot_control.modes.rerun_tools import local_datasets
    from robot_control.target.masked_dataset import SHEETS_DIR, SUFFIX, SessionBackgrounds, write_masked_dataset

    every = [d for d in local_datasets() if not d.endswith(SUFFIX)]
    log(f"Cellule vide de chaque caméra, à partir de {len(every)} jeux (quelques minutes)...")
    backgrounds = SessionBackgrounds(every, progress=log)
    for name in datasets:
        log(f"{name} : copie effacée...")
        destination, reports = write_masked_dataset(name, backgrounds, home, progress=log)
        found = sum(r.target_found for r in reports)
        log(f"  {destination.name} : {len(reports)} épisodes, cible trouvée dans {found}, "
            f"{sum(r.erased for r in reports)} pièces effacées. Planches à vérifier : {SHEETS_DIR / (name + SUFFIX)}")
    return 0
