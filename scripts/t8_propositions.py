r"""T8 : face à plusieurs pièces, vers quelle pièce vont les propositions de SmolVLA ? (bras immobile)

Le test décisif de 3-Monkeys (hypothèse de multimodalité). Le bras ne bouge pas : on ne se connecte même
pas aux moteurs. Le programme :
  1. prend les images de la zone d'alimentation vide (les caméras s'en chargent) ;
  2. prend les images avec les pièces posées, et trouve chaque pièce dans la vue globale ;
  3. demande K propositions à SmolVLA depuis la posture de repos ;
  4. attribue chaque proposition à la pièce vers laquelle elle progresse le plus (traducteur de
     calibration/traducteur_cercle.json, montage de référence) ;
  5. recommence en effaçant chaque pièce à tour de rôle de la vue globale (sensibilité au masquage).

Usage (PowerShell, depuis le dépôt) :
  .venv\Scripts\python.exe scripts/t8_propositions.py --forme cercle            caméras réelles
  .venv\Scripts\python.exe scripts/t8_propositions.py --test-enregistrement 5   sans caméra : épisode 5 de CERCLE_1
  .venv\Scripts\python.exe scripts/t8_propositions.py --test-deux 5 40         sans caméra : 2 cercles (épisodes 5 et 40)
Options : --k 32 (propositions), --modele Wall-E-Romo/smolvla_formes_v1, --cpu.
Résultats : outputs/t8/<date>/ (image annotée + resultats.json).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np
import torch

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

VIEWS = ("globale", "gauche", "droite")
FEED_BOX = (395, 620, 120, 300)          # zone d'alimentation dans la vue globale du montage de référence
W = np.array([1.0, 1.0, 1.0, 0.5])       # base, épaule, coude, flexion du poignet (rotation exclue)
TRANSLATOR = REPO / "calibration" / "traducteur_cercle.json"


# --- traducteur et progression (fonctions pures, testées) ----------------------------------------
def poly_features(uv: np.ndarray, degree: int) -> np.ndarray:
    u, v = (uv[:, 0] - 320) / 320, (uv[:, 1] - 240) / 240
    cols = [np.ones_like(u)]
    for d in range(1, degree + 1):
        for i in range(d + 1):
            cols.append(u ** (d - i) * v ** i)
    return np.stack(cols, axis=1)


def grasp_posture(translator: dict, uv: np.ndarray) -> np.ndarray:
    """Posture de saisie attendue (4 articulations) pour des pièces vues aux pixels uv de la vue globale."""
    return poly_features(np.atleast_2d(uv), translator["degree"]) @ np.array(translator["coefficients"])


def progress(chunks: np.ndarray, q0: np.ndarray, target: np.ndarray) -> np.ndarray:
    """ρ = d(q0, cible) − min_h d(q_h, cible), pour chaque paquet (K, H, ≥4) ; distance pondérée par W."""
    d0 = np.linalg.norm(W * (q0[:4] - target))
    dh = np.linalg.norm(W * (chunks[:, :, :4] - target), axis=2)
    return d0 - dh.min(axis=1)


def destinations(rho: np.ndarray) -> np.ndarray:
    """rho : (pièces, K). Indice de la pièce visée par chaque proposition, −1 si aucune n'est rapprochée."""
    best = rho.argmax(axis=0)
    best[rho.max(axis=0) <= 0] = -1
    return best


def multimodality(dest: np.ndarray, n_pieces: int) -> float:
    """μ = part de la pièce la moins visée (sur les propositions qui visent une pièce)."""
    aimed = dest[dest >= 0]
    if len(aimed) == 0 or n_pieces < 2:
        return 0.0
    return float(min((aimed == i).mean() for i in range(n_pieces)))


# --- images ------------------------------------------------------------------------------------
def find_pieces(scene: np.ndarray, empty: np.ndarray, box=FEED_BOX, min_area=150) -> list[dict]:
    x0, x1, y0, y1 = box
    a = cv2.GaussianBlur(cv2.cvtColor(scene, cv2.COLOR_RGB2LAB), (5, 5), 0).astype(np.int16)
    b = cv2.GaussianBlur(cv2.cvtColor(empty, cv2.COLOR_RGB2LAB), (5, 5), 0).astype(np.int16)
    raw = (np.abs(a - b).sum(axis=2) > 40).astype(np.uint8)
    mask = np.zeros_like(raw); mask[y0:y1, x0:x1] = raw[y0:y1, x0:x1]
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, labels, stats, cents = cv2.connectedComponentsWithStats(mask)
    pieces = [{"uv": cents[k].tolist(), "area": int(stats[k, cv2.CC_STAT_AREA]), "mask": labels == k}
              for k in range(1, n) if stats[k, cv2.CC_STAT_AREA] >= min_area]
    return sorted(pieces, key=lambda p: p["uv"][0])


def erase(scene: np.ndarray, empty: np.ndarray, mask: np.ndarray) -> np.ndarray:
    m = cv2.dilate(mask.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)
    out = scene.copy(); out[m] = empty[m]
    return out


def grab_cameras() -> dict[str, np.ndarray]:
    from robot_control import config
    from robot_control.hardware.camera_store import load_cameras
    from robot_control.hardware.cameras import open_camera

    frames = {}
    for view, index in load_cameras(config.CAMERA_CONFIG_PATH).items():
        if view not in VIEWS:
            continue
        cap = open_camera(index)
        frame = None
        for _ in range(8):
            ok, img = cap.read()
            if ok:
                frame = img
        cap.release()
        if frame is None:
            raise SystemExit(f"Caméra {view} (index {index}) : pas d'image. Vérifiez le câble, puis menu 3 → 1.")
        frames[view] = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    return frames


def from_recording(episode: int) -> tuple[dict, dict, str]:
    """Pour tester sans caméra : première image d'un épisode de CERCLE_1 (scène) et dernière (zone vide)."""
    from lerobot.datasets import LeRobotDataset
    from lerobot.utils.constants import HF_LEROBOT_HOME

    ds = LeRobotDataset("helmo-ia/so101_CERCLE_1", root=HF_LEROBOT_HOME / "helmo-ia" / "so101_CERCLE_1")
    start = int(ds.meta.episodes["dataset_from_index"][episode]); end = int(ds.meta.episodes["dataset_to_index"][episode]) - 1
    img = lambda i, v: (ds[i][f"observation.images.{v}"].permute(1, 2, 0).numpy() * 255).astype(np.uint8)
    return {v: img(start, v) for v in VIEWS}, {v: img(end, v) for v in VIEWS}, ds[start]["task"]


# --- politique ----------------------------------------------------------------------------------
class Proposer:
    def __init__(self, repo: str, device: str):
        from lerobot.policies.factory import make_pre_post_processors
        from lerobot.policies.smolvla.configuration_smolvla import SmolVLAConfig
        from lerobot.policies.smolvla.modeling_smolvla import SmolVLAPolicy

        cfg = SmolVLAConfig.from_pretrained(repo); cfg.device = device
        self.policy = SmolVLAPolicy.from_pretrained(repo, config=cfg).eval()
        self.pre, self.post = make_pre_post_processors(
            self.policy.config, pretrained_path=repo,
            preprocessor_overrides={"device_processor": {"device": device}},
            postprocessor_overrides={"device_processor": {"device": "cpu"}})

    @torch.no_grad()
    def chunks(self, frames: dict[str, np.ndarray], state: np.ndarray, task: str, k: int) -> np.ndarray:
        obs = {f"observation.images.{v}": torch.from_numpy(frames[v]).permute(2, 0, 1).float().div(255).unsqueeze(0).repeat(k, 1, 1, 1) for v in VIEWS}
        obs["observation.state"] = torch.tensor(state, dtype=torch.float32).unsqueeze(0).repeat(k, 1)
        obs["task"] = [task] * k
        self.policy.reset()
        actions = self.policy.predict_action_chunk(self.pre(obs))
        return self.post(actions).detach().cpu().numpy()       # (K, H, 6), en degrés


def analyse(proposer, frames, pieces, state, task, k, translator) -> dict:
    t = time.perf_counter()
    ch = proposer.chunks(frames, state, task, k)
    targets = np.stack([grasp_posture(translator, np.array(p["uv"]))[0] for p in pieces])
    rho = np.stack([progress(ch, state, tg) for tg in targets])
    dest = destinations(rho)
    counts = [int((dest == i).sum()) for i in range(len(pieces))]
    return {"propositions": k, "par_piece": counts, "aucune": int((dest < 0).sum()),
            "mu": round(multimodality(dest, len(pieces)), 3), "secondes": round(time.perf_counter() - t, 2),
            "fin_base_deg": np.round(ch[:, -1, 0], 1).tolist()}


def piece_patch(scene: np.ndarray, colour=((8, 140, 140), (19, 255, 255)), min_area: int = 120) -> np.ndarray | None:
    """Masque de la pièce orange sur la première image d'un épisode du cercle (elle y est seule)."""
    raw = cv2.inRange(cv2.cvtColor(scene, cv2.COLOR_RGB2HSV), np.array(colour[0]), np.array(colour[1]))
    raw = cv2.morphologyEx(raw, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n, labels, stats, _ = cv2.connectedComponentsWithStats((raw > 0).astype(np.uint8))
    if n <= 1:
        return None
    k = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    return labels == k if stats[k, cv2.CC_STAT_AREA] >= min_area else None


def synthetic_two_pieces(ep_a: int, ep_b: int) -> tuple[dict, dict, str]:
    """Scène de l'épisode A, plus la pièce de l'épisode B collée sur les 3 vues (même montage, même table)."""
    scene, empty, task = from_recording(ep_a)
    scene_b, empty_b, _ = from_recording(ep_b)
    for v in VIEWS:
        m = piece_patch(scene_b[v])
        if m is not None:
            scene[v] = scene[v].copy(); scene[v][m] = scene_b[v][m]
    return scene, empty, task


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--forme", default="cercle", help="forme visée par la consigne : cercle, hex, star, tri")
    ap.add_argument("--k", type=int, default=32)
    ap.add_argument("--modele", default="Wall-E-Romo/smolvla_formes_v1")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--test-enregistrement", type=int, default=None, metavar="EPISODE")
    ap.add_argument("--test-deux", type=int, nargs=2, default=None, metavar=("A", "B"),
                    help="sans caméra : scène de l'épisode A de CERCLE_1 + la pièce de l'épisode B (scène à 2 pièces fabriquée)")
    args = ap.parse_args()

    from robot_control.modes.prepare import suggest_instruction

    translator = json.loads(TRANSLATOR.read_text(encoding="utf-8"))
    state = np.array(translator["rest_state"], dtype=np.float32)
    device = "cpu" if args.cpu or not torch.cuda.is_available() else "cuda"

    if args.test_deux is not None:
        scene, empty, task = synthetic_two_pieces(*args.test_deux)
        print(f"Mode test : scène fabriquée à 2 cercles (épisodes {args.test_deux[0]} et {args.test_deux[1]} de CERCLE_1).")
    elif args.test_enregistrement is not None:
        scene, empty, task = from_recording(args.test_enregistrement)
        print(f"Mode test : épisode {args.test_enregistrement} de CERCLE_1 (une seule pièce : μ n'a pas de sens, "
              f"on vérifie seulement que tout s'enchaîne).")
    else:
        input("1/2 Zone d'alimentation VIDE, bras au repos, rien devant les caméras. Entrée… ")
        empty = grab_cameras()
        input("2/2 Posez 2 ou 3 pièces dans la zone (bras toujours au repos). Entrée… ")
        scene = grab_cameras()
        task = suggest_instruction(args.forme)

    pieces = find_pieces(scene["globale"], empty["globale"])
    print(f"Pièces trouvées dans la vue globale : {len(pieces)} " + " ".join(f"#{i + 1} {tuple(round(c) for c in p['uv'])}" for i, p in enumerate(pieces)))
    if not pieces:
        print("Aucune pièce trouvée : vérifiez le recalage de la caméra globale (menu 3 → 2).")
        return 1

    print(f"Chargement de {args.modele} sur {device}…")
    proposer = Proposer(args.modele, device)
    results = {"modele": args.modele, "consigne": task, "pieces": [p["uv"] for p in pieces]}
    results["scene"] = analyse(proposer, scene, pieces, state, task, args.k, translator)
    print(f"\nScène réelle, consigne « {task} » :")
    print("  " + ", ".join(f"pièce #{i + 1} : {c}" for i, c in enumerate(results["scene"]["par_piece"]))
          + f", aucune : {results['scene']['aucune']}  →  μ = {results['scene']['mu']}  ({results['scene']['secondes']} s)")

    results["masquage"] = []
    if len(pieces) > 1:
        for i, p in enumerate(pieces):
            masked = dict(scene); masked["globale"] = erase(scene["globale"], empty["globale"], p["mask"])
            r = analyse(proposer, masked, pieces, state, task, args.k, translator)
            results["masquage"].append({"piece_effacee": i + 1, **r})
            print(f"  Pièce #{i + 1} effacée (vue globale seulement) : " + ", ".join(f"#{j + 1} : {c}" for j, c in enumerate(r["par_piece"])))

    out = REPO / "outputs" / "t8" / time.strftime("%Y-%m-%d_%H%M%S"); out.mkdir(parents=True, exist_ok=True)
    img = cv2.cvtColor(scene["globale"], cv2.COLOR_RGB2BGR)
    for i, p in enumerate(pieces):
        u, v = map(int, p["uv"]); cv2.circle(img, (u, v), 18, (0, 0, 255), 2)
        cv2.putText(img, f"#{i + 1}: {results['scene']['par_piece'][i]}/{args.k}", (u - 30, v - 24), cv2.FONT_HERSHEY_SIMPLEX, .6, (0, 0, 255), 2)
    cv2.imwrite(str(out / "scene.png"), img)
    (out / "resultats.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nRésultats : {out}")
    print("Lecture : si toutes les propositions vont vers la même pièce (μ = 0), la sélection seule ne suffira pas ;"
          " si elles se répartissent, 3-Monkeys a de quoi choisir.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
