"""Scoring of real-robot trials: every trial of a model is written to a CSV
(model, instruction, success/failure), and the success rate is reported with a
bootstrap confidence interval, because 7 successes out of 10 is not a solid
"70 %": with so few trials the interval is wide.
"""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path

import numpy as np

FIELDS = ["date", "model", "task", "success", "note"]


def bootstrap_interval(successes: int, trials: int, iterations: int = 10_000, level: float = 0.95, seed: int = 0) -> tuple[float, float]:
    """Percentile bootstrap: resample the trials with replacement and look at the
    spread of the success rate."""
    if trials == 0:
        return (0.0, 0.0)
    outcomes = np.array([1] * successes + [0] * (trials - successes))
    rng = np.random.default_rng(seed)
    rates = rng.choice(outcomes, size=(iterations, trials), replace=True).mean(axis=1)
    tail = (1.0 - level) / 2.0
    return float(np.quantile(rates, tail)), float(np.quantile(rates, 1.0 - tail))


def append_trial(path: Path, model: str, task: str, success: bool, note: str = "") -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        if new:
            writer.writeheader()
        writer.writerow({
            "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "model": model,
            "task": task,
            "success": int(success),
            "note": note,
        })


def summarize(path: Path) -> list[dict]:
    """One line per (model, instruction): trials, successes, rate, 95 % interval."""
    path = Path(path)
    if not path.exists():
        return []
    groups: dict[tuple[str, str], list[int]] = {}
    with path.open(encoding="utf-8") as file:
        for row in csv.DictReader(file):
            groups.setdefault((row["model"], row["task"]), []).append(int(row["success"]))
    lines = []
    for (model, task), results in sorted(groups.items()):
        successes, trials = sum(results), len(results)
        low, high = bootstrap_interval(successes, trials)
        lines.append({
            "model": model, "task": task, "trials": trials, "successes": successes,
            "rate": successes / trials, "low": low, "high": high,
        })
    return lines


def format_summary(lines: list[dict]) -> str:
    if not lines:
        return "Aucun essai noté pour l'instant."
    out = []
    for line in lines:
        out.append(
            f"{line['model']} | {line['task'] or '(sans consigne)'} : {line['successes']}/{line['trials']} réussis "
            f"= {line['rate'] * 100:.0f} % (intervalle 95 % : {line['low'] * 100:.0f}–{line['high'] * 100:.0f} %)"
        )
    return "\n".join(out)
