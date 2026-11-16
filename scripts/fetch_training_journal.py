r"""Keep a training's journal in the repository: entrainements/<job>/ (versioned on purpose, small text files).

Downloads the private repo Wall-E-Romo/<job>_journal (written by the Runpod script every 10 minutes: lerobot-train's
log, the upload log, the GPU log), then writes resume.md: speed, memory, every eval_loss, the checkpoints on Hugging
Face. Read-only on Hugging Face.

Usage: .venv\Scripts\python.exe scripts\fetch_training_journal.py smolvla_formes_v2_cible [smolvla_formes_v2_cible_reg ...]
"""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "entrainements"
ORG = "Wall-E-Romo"


def summarise(job: str, train_log: str, checkpoints: list[str]) -> str:
    lines = train_log.splitlines()
    evals = [re.search(r"(\d\d:\d\d:\d\d).*step (\d+): eval_loss=([\d.]+)", l) for l in lines]
    evals = [m.groups() for m in evals if m]
    steps = [l for l in lines if re.search(r"\bstep:\s*\S+", l)]
    last = steps[-1] if steps else ""
    pick = lambda key: (re.search(rf"{key}:(\S+)", last) or [None, "?"])[1]  # noqa: E731
    times = [re.search(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)", l) for l in lines]
    times = [m.group(1) for m in times if m]
    out = [f"# {job}", "", f"- Journal : {len(lines)} lignes, du {times[0] if times else '?'} au {times[-1] if times else '?'} (UTC).",
           f"- Dernière ligne d'étape : étape {pick('step')}, passage {pick('epch')}, perte {pick('loss')}, "
           f"{pick('updt_s')} s de calcul par étape, {pick('smp/s')} images/s, mémoire {pick('mem_gb')} Go.",
           f"- Fin de l'entraînement dans le journal : {'oui' if any('End of training' in l for l in lines) else 'non'}.", ""]
    if evals:
        best = min(evals, key=lambda e: float(e[2]))
        out += ["| Heure (UTC) | Étape | eval_loss |", "|---|---:|---:|"]
        out += [f"| {t} | {s} | {v}{' **(meilleure)**' if (s, v) == best[1:] else ''} |" for t, s, v in evals]
        out.append("")
    else:
        out += ["Pas d'eval_loss dans le journal (entraînement sans validation interne).", ""]
    out += ["Sauvegardes sur Hugging Face :", ""] + [f"- `{c}`" for c in checkpoints] + [""]
    return "\n".join(out)


def fetch(job: str) -> Path:
    from huggingface_hub import HfApi, snapshot_download

    folder = DEST / job
    folder.mkdir(parents=True, exist_ok=True)
    local = Path(snapshot_download(f"{ORG}/{job}_journal", repo_type="model"))
    for path in local.glob("*.log"):
        shutil.copy2(path, folder / path.name)
    train = folder / f"train_{job}.log"
    text = train.read_text(encoding="utf-8", errors="replace") if train.is_file() else ""
    checkpoints = sorted((m.id for m in HfApi().list_models(author=ORG) if m.id.split("/")[-1] == job
                          or re.fullmatch(rf"{re.escape(job)}_step\d+", m.id.split("/")[-1])),
                         key=lambda r: int(r.rsplit("step", 1)[1]) if "_step" in r else 10**9)
    (folder / "resume.md").write_text(summarise(job, text, checkpoints), encoding="utf-8")
    return folder


def main() -> int:
    for job in sys.argv[1:] or ["smolvla_formes_v2_cible"]:
        print(fetch(job))
    return 0


if __name__ == "__main__":
    sys.exit(main())
