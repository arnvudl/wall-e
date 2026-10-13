r"""Étape 1 du traducteur de coordonnées (carte ĝ) : position de la pièce → posture de saisie.

Pour chaque démonstration :
  - position de la pièce : centre de ce qui diffère entre la première et la dernière image de la caméra
    globale (à la fin, la zone d'alimentation est vide), en pixels ;
  - posture de saisie : angles des moteurs (degrés) à la première image où la pince est commandée
    fermée mais bloquée par la pièce (commande < 8 et mesure − commande > 3).
Puis on prédit la posture à partir de la position et on mesure l'erreur, en cachant une position
entière (validation « position jamais vue »).

Les enregistrements HEX_1, STAR_2 et TRIANGLE_1 partagent le même montage de caméras ; CERCLE_1 a été
filmé autrement : il est analysé à part.

Usage : .venv\Scripts\python.exe scripts/traducteur_saisie.py [dossier] [--export]   (aucun matériel, rien n'est envoyé)
--export écrit calibration/traducteur_cercle.json (traducteur du montage de référence).
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

JOINTS = ["base", "épaule", "coude", "poignet (flexion)", "poignet (rotation)"]
HOME = Path.home() / ".cache" / "huggingface" / "lerobot" / "helmo-ia"


def grasp_frame(state: np.ndarray, action: np.ndarray) -> int | None:
    held = np.where((action[:, 5] < 8) & (state[:, 5] - action[:, 5] > 3))[0]
    return int(held[0]) if len(held) else None


def piece_centre(first: np.ndarray, last: np.ndarray, box: tuple[int, int, int, int], colour=None) -> tuple[float, float] | None:
    """Centre de la pièce dans la zone d'alimentation `box` = (x0, x1, y0, y1) : par différence avec la
    dernière image (zone vide), ou par couleur HSV si `colour` est donné."""
    x0, x1, y0, y1 = box
    if colour is None:
        a = cv2.GaussianBlur(cv2.cvtColor(first, cv2.COLOR_RGB2LAB), (5, 5), 0).astype(np.int16)
        b = cv2.GaussianBlur(cv2.cvtColor(last, cv2.COLOR_RGB2LAB), (5, 5), 0).astype(np.int16)
        raw = (np.abs(a - b).sum(axis=2) > 40).astype(np.uint8)
    else:
        hsv = cv2.cvtColor(first, cv2.COLOR_RGB2HSV)
        raw = cv2.inRange(hsv, np.array(colour[0]), np.array(colour[1])) // 255
    mask = np.zeros_like(raw)
    mask[y0:y1, x0:x1] = raw[y0:y1, x0:x1]
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, _, stats, cents = cv2.connectedComponentsWithStats(mask)
    if n <= 1:
        return None
    k = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    if stats[k, cv2.CC_STAT_AREA] < 80:
        return None
    return float(cents[k][0]), float(cents[k][1])


def collect(name: str, box, colour=None) -> list[dict]:
    from lerobot.datasets import LeRobotDataset

    root = HOME / f"so101_{name}"
    ds = LeRobotDataset(f"helmo-ia/so101_{name}", root=root)
    data = pd.concat(pd.read_parquet(f) for f in sorted(glob.glob(str(root / "data" / "*" / "*.parquet"))))
    rows = []
    for ep, start, end in zip(ds.meta.episodes["episode_index"], ds.meta.episodes["dataset_from_index"], ds.meta.episodes["dataset_to_index"]):
        e = data[data.episode_index == ep]
        state, action = np.stack(e["observation.state"].values), np.stack(e["action"].values)
        g = grasp_frame(state, action)
        img = lambda i: (ds[int(i)]["observation.images.globale"].permute(1, 2, 0).numpy() * 255).astype(np.uint8)
        c = piece_centre(img(start), img(end - 1), box, colour)
        rows.append({"jeu": name, "episode": int(ep), "u": c[0] if c else None, "v": c[1] if c else None,
                     "image_saisie": g, "posture": state[g, :5].tolist() if g is not None else None})
        print(f"  {name} épisode {ep:3d} : pièce {'(%.0f, %.0f)' % c if c else 'introuvable'}, saisie {g}", flush=True)
    return rows


def features(uv: np.ndarray, degree: int) -> np.ndarray:
    u, v = (uv[:, 0] - 320) / 320, (uv[:, 1] - 240) / 240
    cols = [np.ones_like(u)]
    for d in range(1, degree + 1):
        for i in range(d + 1):
            cols.append(u ** (d - i) * v ** i)
    return np.stack(cols, axis=1)


def fit_poly(uv, q, degree, ridge=1e-3):
    X = features(uv, degree)
    return np.linalg.solve(X.T @ X + ridge * np.eye(X.shape[1]), X.T @ q)


def predict(model, uv, degree):
    return features(uv, degree) @ model


def knn(uv_train, q_train, uv_test, k=5):
    d = np.linalg.norm(uv_test[:, None, :] - uv_train[None, :, :], axis=2)
    idx = np.argsort(d, axis=1)[:, :k]
    return q_train[idx].mean(axis=1)


def clusters(uv: np.ndarray, k: int = 9) -> np.ndarray:
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 100, 0.1)
    _, labels, _ = cv2.kmeans(uv.astype(np.float32), k, None, crit, 10, cv2.KMEANS_PP_CENTERS)
    return labels.ravel()


def evaluate(rows: list[dict], title: str) -> dict:
    ok = [r for r in rows if r["u"] is not None and r["posture"] is not None]
    uv = np.array([[r["u"], r["v"]] for r in ok]); q = np.array([r["posture"] for r in ok])
    lab = clusters(uv)
    out = {"jeu": title, "episodes": len(rows), "utilisables": len(ok)}
    methods = {"plus proches voisins (k=5)": None, "polynôme degré 2": 2, "polynôme degré 3": 3}
    for scheme in ("aléatoire", "position jamais vue"):
        res = {}
        for mname, deg in methods.items():
            err = np.zeros_like(q)
            folds = [(lab != c, lab == c) for c in range(9)] if scheme == "position jamais vue" else \
                    [(np.arange(len(q)) % 5 != f, np.arange(len(q)) % 5 == f) for f in range(5)]
            for tr, te in folds:
                if te.sum() == 0:
                    continue
                pred = knn(uv[tr], q[tr], uv[te]) if deg is None else predict(fit_poly(uv[tr], q[tr], deg), uv[te], deg)
                err[te] = pred - q[te]
            res[mname] = {j: round(float(np.abs(err[:, i]).mean()), 1) for i, j in enumerate(JOINTS)}
        out[scheme] = res
    # Écart réel entre les postures de deux positions voisines : ce que le traducteur doit pouvoir distinguer.
    centres = np.array([uv[lab == c].mean(0) for c in range(9)]); qc = np.array([q[lab == c].mean(0) for c in range(9)])
    d = np.linalg.norm(centres[:, None] - centres[None], axis=2); np.fill_diagonal(d, np.inf)
    nn = d.argmin(1)
    out["écart entre positions voisines (degrés)"] = {j: round(float(np.abs(qc[:, i] - qc[nn, i]).mean()), 1) for i, j in enumerate(JOINTS)}
    out["dispersion à position fixe (degrés)"] = {j: round(float(np.mean([q[lab == c, i].std() for c in range(9)])), 1) for i, j in enumerate(JOINTS)}
    return out


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out_dir = Path(args[0]) if args else Path("outputs") / "traducteur"
    out_dir.mkdir(parents=True, exist_ok=True)
    cache = out_dir / "saisies.json"
    if cache.exists():
        rows = json.loads(cache.read_text(encoding="utf-8"))
    else:
        rows = []
        # Zone d'alimentation de chaque montage, en pixels de la vue globale (mesurée sur les premières images).
        for name in ("HEX_1", "STAR_2", "TRIANGLE_1"):
            rows += collect(name, box=(430, 640, 135, 335))
        rows += collect("CERCLE_1", box=(395, 620, 120, 300), colour=((8, 140, 140), (19, 255, 255)))
        cache.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    results = [evaluate([r for r in rows if r["jeu"] != "CERCLE_1"], "HEX_1 + STAR_2 + TRIANGLE_1 (même montage)"),
               evaluate([r for r in rows if r["jeu"] == "CERCLE_1"], "CERCLE_1 (autre montage)")]
    (out_dir / "resultats.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    if "--export" in sys.argv:
        export_translator(rows, Path("calibration") / "traducteur_cercle.json")
        print("Traducteur exporté : calibration/traducteur_cercle.json")
    print(json.dumps(results, ensure_ascii=False, indent=1))
    return 0



def export_translator(rows: list[dict], path: Path, name: str = "CERCLE_1", degree: int = 3) -> dict:
    """Traducteur du montage de référence (vue globale du cercle) : coefficients du polynôme pour la base,
    l'épaule, le coude et la flexion du poignet, plus la posture de repos moyenne au début des épisodes."""
    ok = [r for r in rows if r["jeu"] == name and r["u"] is not None and r["posture"] is not None]
    uv = np.array([[r["u"], r["v"]] for r in ok]); q = np.array([r["posture"] for r in ok])[:, :4]
    model = fit_poly(uv, q, degree)
    root = HOME / f"so101_{name}"
    data = pd.concat(pd.read_parquet(f) for f in sorted(glob.glob(str(root / "data" / "*" / "*.parquet"))))
    first = data.sort_values("frame_index").groupby("episode_index").head(1)
    rest = np.stack(first["observation.state"].values).mean(axis=0)
    out = {"source": f"so101_{name}, {len(ok)} démonstrations", "degree": degree,
           "joints": ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex"],
           "coefficients": model.tolist(), "rest_state": rest.round(2).tolist(),
           "pixel_range": [[float(uv[:, 0].min()), float(uv[:, 0].max())], [float(uv[:, 1].min()), float(uv[:, 1].max())]]}
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


if __name__ == "__main__":
    raise SystemExit(main())
