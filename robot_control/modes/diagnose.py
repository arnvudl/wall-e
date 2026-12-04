"""Diagnose a training run and a trained model, without the arm.

- `diagnose-training <log>`: read the `lerobot-train` log, find the best validation step, see whether the
  curve overfits, flattens or still falls, and name the saved checkpoint to test first;
- `chunk_metrics`: for one frame of a held-out episode, how far the model's action chunks are from the
  operator's, how much they differ between random starts of the flow matching (the "hasard"), and how
  rough they are (jerky). `scripts/diagnose_model.py` applies it to real checkpoints.

A low validation loss does not guarantee success on the arm (docs/guides/entrainement-runpod.md): these numbers
say where to look, the arm test decides.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

TRAIN_LINE = re.compile(r"step:(\d+(?:\.\d+)?)([KMBT]?)\s.*?\bloss:([\d.]+)")
EVAL_LINE = re.compile(r"step (\d+): eval_loss=([\d.]+)")
MULTIPLIER = {"": 1, "K": 1_000, "M": 1_000_000, "B": 1_000_000_000, "T": 1_000_000_000_000}
IMPROVEMENT = 0.01        # an evaluation counts as better when it is at least 1 % lower
PLATEAU_SHARE = 0.4       # no improvement during this share of the run = flat
OVERFIT_RISE = 0.05       # last evaluation 5 % above the best = overfitting


@dataclass
class TrainingReport:
    best_step: int | None = None
    best_eval: float | None = None
    last_step: int | None = None
    last_eval: float | None = None
    last_train: float | None = None
    suggested_checkpoint: int | None = None
    advice: list[str] = field(default_factory=list)


def parse_training_log(text: str) -> tuple[list[tuple[int, float]], list[tuple[int, float]]]:
    """Training losses (the log rounds the step to the thousand) and exact validation points."""
    train = [(round(float(n) * MULTIPLIER[suffix]), float(loss)) for n, suffix, loss in TRAIN_LINE.findall(text)]
    evals = [(int(step), float(value)) for step, value in EVAL_LINE.findall(text)]
    return train, evals


def _nearest(steps: list[int], target: int) -> int:
    return min(steps, key=lambda s: (abs(s - target), s))


def analyse(
    train: list[tuple[int, float]], evals: list[tuple[int, float]], checkpoint_steps: list[int] | None = None
) -> TrainingReport:
    report = TrainingReport()
    if not evals:
        return report
    best_step, best_eval = min(evals, key=lambda point: point[1])
    report.best_step, report.best_eval = best_step, best_eval
    report.last_step, report.last_eval = evals[-1]
    if train:
        recent = [loss for _, loss in train[-5:]]
        report.last_train = sum(recent) / len(recent)
    if checkpoint_steps:
        report.suggested_checkpoint = _nearest(checkpoint_steps, best_step)

    span = max(report.last_step - evals[0][0], 1)
    # Last step where the validation loss was still clearly improving on everything before it.
    improving_until, running_best = evals[0][0], evals[0][1]
    for step, value in evals[1:]:
        if value < running_best * (1 - IMPROVEMENT):
            improving_until, running_best = step, value
    flat_for = report.last_step - improving_until

    if report.last_eval > best_eval * (1 + OVERFIT_RISE):
        report.advice.append(
            f"sur-apprentissage : la validation est remontée de {best_eval:.3f} (étape {best_step}) à "
            f"{report.last_eval:.3f} ; prendre la sauvegarde la plus proche de l'étape {best_step}, "
            "pas la dernière."
        )
    elif flat_for / span >= PLATEAU_SHARE and len(evals) >= 6:
        report.advice.append(
            f"la validation plafonne depuis l'étape {improving_until} : plus de passages ne serviront "
            "à rien ; il faut de la variété (positions, pièces, caméras) ou changer la méthode."
        )
    elif improving_until == report.last_step:
        report.advice.append("la validation baisse encore à la fin : l'entraînement n'est pas fini, le prolonger.")
    if report.last_train and report.last_eval / max(report.last_train, 1e-9) > 2.5:
        report.advice.append(
            f"écart important entre entraînement ({report.last_train:.3f}) et validation ({report.last_eval:.3f}) : "
            "le modèle retient les épisodes plus qu'il ne généralise."
        )
    report.advice.append("une validation basse ne garantit pas la réussite sur le bras : tester 2 ou 3 sauvegardes.")
    return report


def format_report(report: TrainingReport) -> str:
    if report.best_step is None:
        return "Aucune ligne de validation trouvée dans ce journal (eval_loss) : vérifier le fichier."
    lines = [
        f"Meilleure validation : {report.best_eval:.4f} à l'étape {report.best_step}",
        f"Dernière validation  : {report.last_eval:.4f} à l'étape {report.last_step}",
    ]
    if report.last_train is not None:
        lines.append(f"Perte d'entraînement récente : {report.last_train:.4f}")
    if report.suggested_checkpoint is not None:
        lines.append(f"Sauvegarde à tester en premier : étape {report.suggested_checkpoint}")
    lines += [f"- {line}" for line in report.advice]
    return "\n".join(lines)


def run_diagnose_training(log_path: Path, save_every: int | None = None, total_steps: int | None = None) -> int:
    path = Path(log_path)
    if not path.exists():
        print(f"Journal introuvable : {path}")
        return 1
    train, evals = parse_training_log(path.read_text(encoding="utf-8", errors="replace"))
    checkpoints = None
    if save_every and total_steps:
        checkpoints = list(range(save_every, total_steps + 1, save_every))
    print(format_report(analyse(train, evals, checkpoints)))
    return 0 if evals else 1


def chunk_metrics(predictions, truth) -> dict[str, float]:
    """`predictions`: K action chunks (K x T x joints) predicted from the same frame with K random starts;
    `truth`: the operator's chunk (T x joints). Returns the mean absolute error, the spread between the K
    chunks (std across random starts) and the roughness (mean absolute second difference over time)."""
    import numpy as np

    pred = np.asarray(predictions, dtype=float)
    ref = np.asarray(truth, dtype=float)
    second = pred[:, 2:] - 2 * pred[:, 1:-1] + pred[:, :-2]
    return {
        "error": float(np.abs(pred - ref).mean()),
        "spread": float(pred.std(axis=0).mean()),
        "roughness": float(np.abs(second).mean()),
    }


def boundary_jump(chunk_a, chunk_b) -> float:
    """Size of the gap between the end of one chunk and the start of the next, in normal steps (the mean
    step inside the first chunk). Around 1 the arm keeps moving smoothly; well above 1 it jerks when the
    arm switches chunks (synchronous mode plays a whole chunk, then the next one)."""
    import numpy as np

    a = np.asarray(chunk_a, dtype=float)
    b = np.asarray(chunk_b, dtype=float)
    step = np.abs(np.diff(a, axis=0)).mean()
    gap = np.abs(b[0] - a[-1]).mean()
    return float(gap / max(step, 1e-9))
