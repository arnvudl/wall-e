"""Ready-to-paste training commands (Runpod pod or the school GPU server).

Every option below was checked against LeRobot 0.6.1 (parsed by its own CLI
parser); the recipes and the throughput anchors come from the LeRobot docs and
published SO-101 runs, see docs/archive/v1.md. Training itself runs
on Linux GPUs, not on the lab PCs.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

CAMERA_RENAME_SMOLVLA = {
    "observation.images.dessus": "observation.images.camera1",
    "observation.images.pc": "observation.images.camera2",
    "observation.images.paysage": "observation.images.camera3",
}


@dataclass(frozen=True)
class Recipe:
    key: str
    label: str
    batch_size: int
    epochs: float
    model_prefix: str
    extra: tuple[str, ...]
    # samples per second (low, high) per GPU class — order of magnitude, ±50 %
    throughput: dict[str, tuple[float, float]]
    gpus: tuple[str, ...]  # GPUs with enough memory, cheapest first
    gated_tokenizer: bool = False
    checkpoints: int = 5  # saves spread over the run (the last one is the final step)
    # LeRobot's validation holds out the LAST 10 % of the episodes of each instruction. Our prepared datasets put the
    # MULTI episodes last: they would all be held out. 0 trains on every episode; the checkpoint is then chosen on our
    # own test set (so101_<name>_test).
    eval_split: float = 0.1
    weight_decay: float | None = None   # SmolVLA's default is 1e-10, i.e. none


RECIPES = {
    "act": Recipe(
        key="act",
        label="ACT (2023, 52 M paramètres, sans consigne) — base de comparaison",
        batch_size=8,
        epochs=8,
        model_prefix="act",
        extra=("--policy.type=act",),
        throughput={"L4": (31, 62), "L40S": (62, 125), "A100": (62, 125)},
        gpus=("L4", "L40S", "A100"),
    ),
    "smolvla": Recipe(
        key="smolvla",
        label="SmolVLA (2025, 450 M, comprend la consigne) — pas d'accès restreint",
        batch_size=64,
        # ~20 000 steps like the SmolVLA blog's SO-100 fine-tuning (our first run: 5 passes, 7 100 steps).
        epochs=14,
        model_prefix="smolvla",
        extra=(
            "--policy.path=lerobot/smolvla_base",
            "--rename_map={" + ", ".join(f'"{k}": "{v}"' for k, v in CAMERA_RENAME_SMOLVLA.items()) + "}",
        ),
        throughput={"L40S": (31, 62), "A100": (31, 62)},
        gpus=("L40S", "A100"),
        checkpoints=10,
    ),
    "smolvla_reg": Recipe(
        key="smolvla_reg",
        label="SmolVLA régularisé : tous les épisodes appris (sans validation interne), weight decay 0,01",
        batch_size=64,
        epochs=7,
        model_prefix="smolvla",
        extra=(
            "--policy.path=lerobot/smolvla_base",
            "--rename_map={" + ", ".join(f'"{k}": "{v}"' for k, v in CAMERA_RENAME_SMOLVLA.items()) + "}",
        ),
        throughput={"L40S": (31, 62), "A100": (31, 62)},
        gpus=("L40S", "A100"),
        checkpoints=10,
        eval_split=0.0,
        weight_decay=0.01,
    ),
    "pi05": Recipe(
        key="pi05",
        label="pi0.5 (2025, 3,6 Md, comprend la consigne) — expert d'action entraîné, vision gelée",
        batch_size=32,
        epochs=3,
        model_prefix="pi05",
        extra=(
            "--policy.type=pi05",
            "--policy.pretrained_path=lerobot/pi05_base",
            "--policy.dtype=bfloat16",
            "--policy.gradient_checkpointing=true",
            "--policy.train_expert_only=true",
            "--policy.freeze_vision_encoder=true",
        ),
        throughput={"L40S": (12, 20), "A100": (14, 24)},
        gpus=("L40S", "A100"),
        gated_tokenizer=True,
    ),
    "pi05_lora": Recipe(
        key="pi05_lora",
        label="pi0.5 avec LoRA (adaptateurs légers sur l'expert d'action)",
        batch_size=32,
        epochs=3,
        model_prefix="pi05lora",
        extra=(
            "--policy.type=pi05",
            "--policy.pretrained_path=lerobot/pi05_base",
            "--policy.dtype=bfloat16",
            "--policy.gradient_checkpointing=true",
            "--peft.method_type=LORA",
            "--peft.r=16",
            "--peft.lora_alpha=32",
            # LeRobot PEFT guide: LoRA learning rates ~10x the full fine-tuning ones.
            "--policy.optimizer_lr=2.5e-4",
            "--policy.scheduler_decay_lr=2.5e-5",
        ),
        throughput={"L40S": (12, 20), "A100": (14, 24)},
        gpus=("L40S", "A100"),
        gated_tokenizer=True,
    ),
}

# Runpod on-demand prices seen on 2026-10 (USD per hour); check the site before renting.
GPU_PRICES = {"L4": 0.49, "L40S": 1.09, "A100": 1.79}


def steps_for(frames: int, batch_size: int, epochs: float) -> int:
    """One epoch = every training frame seen once. Rounded up to a multiple of 100."""
    return int(math.ceil(frames * epochs / batch_size / 100.0) * 100)


def estimate_hours(recipe: Recipe, frames: int, gpu: str) -> tuple[float, float] | None:
    if gpu not in recipe.throughput:
        return None
    samples = frames * recipe.epochs
    low_rate, high_rate = recipe.throughput[gpu]
    return samples / high_rate / 3600.0, samples / low_rate / 3600.0


def train_arguments(recipe: Recipe, dataset_repo: str, model_repo: str, steps: int, output_root: str) -> list[str]:
    job = model_repo.split("/")[-1]
    eval_every = max(100, steps // 15 // 100 * 100)
    args = [
        f"--dataset.repo_id={dataset_repo}",
        *recipe.extra,
        "--policy.device=cuda",
        "--policy.push_to_hub=true",
        f"--policy.repo_id={model_repo}",
        # Without it LeRobot creates the model repo in public (that is how act_hexagone ended up public).
        "--policy.private=true",
        f"--output_dir={output_root}/{job}",
        f"--job_name={job}",
        f"--batch_size={recipe.batch_size}",
        f"--steps={steps}",
        # Held-out episodes (the last ones of each instruction) to watch over/under-fitting.
        *([f"--dataset.eval_split={recipe.eval_split:g}", f"--eval_steps={eval_every}", "--max_eval_samples=1000"]
          if recipe.eval_split > 0 else []),
        # Small random light / colour / position changes against memorising the 300 episodes.
        "--dataset.image_transforms.enable=true",
        # N checkpoints, the last one on the final step (LeRobot always saves the final step too).
        f"--save_freq={max(500, steps // recipe.checkpoints)}",
        "--log_freq=100",
        "--num_workers=8",
        "--seed=1000",
        "--wandb.enable=false",
    ]
    if recipe.weight_decay is not None:
        args.append(f"--policy.optimizer_weight_decay={recipe.weight_decay:g}")
    if recipe.key != "act":
        # Shorter training than the recipe default: shorten the learning-rate decay too.
        args += [f"--policy.scheduler_decay_steps={steps}"]
    if recipe.key.startswith("pi05"):
        args += [f"--policy.scheduler_warmup_steps={min(1000, max(100, steps // 10))}"]
    return args


def runpod_script(recipe: Recipe, dataset_repo: str, model_repo: str, steps: int) -> str:
    args = train_arguments(recipe, dataset_repo, model_repo, steps, "/workspace/outputs")
    job = model_repo.split("/")[-1]
    body = " \\\n  ".join(_quote(arg) for arg in args)
    gated = (
        "# pi0.5 lit le tokenizer google/paligemma-3b-pt-224 (accès restreint) : le compte du jeton doit\n"
        "# avoir accepté sa licence, et un jeton « fine-grained » doit cocher l'accès aux dépôts restreints.\n"
        if recipe.gated_tokenizer else ""
    )
    return f"""#!/usr/bin/env bash
# {recipe.label}
# Généré par so101 (menu Données et entraînement). À lancer dans le terminal du pod Runpod.
set -e
cd /workspace
# Tout ce qui doit survivre à l'arrêt du pod va sur le disque persistant /workspace.
export HF_HOME=/workspace/hf
export UV_PYTHON_INSTALL_DIR=/workspace/uv-python
export UV_CACHE_DIR=/workspace/uv-cache

if [ ! -x /workspace/venv/bin/lerobot-train ]; then
  # Les images Runpod PyTorch sont en Python 3.11 ; LeRobot 0.6.1 exige Python 3.12.
  pip install -q uv
  uv venv --python 3.12 /workspace/venv
  . /workspace/venv/bin/activate
  uv pip install "lerobot[dataset,training,pi,peft,smolvla]==0.6.1"
fi
. /workspace/venv/bin/activate
python -c "import torch; assert torch.cuda.is_available(), 'pas de GPU'; print('GPU :', torch.cuda.get_device_name(0))"

{gated}# Jeton Hugging Face avec ÉCRITURE sur Wall-E-Romo (le modèle y est envoyé à la fin).
hf auth whoami || hf auth login

nohup lerobot-train \\
  {body} \\
  > /workspace/train_{job}.log 2>&1 &
TRAIN_PID=$!

# Chaque sauvegarde part sur Hugging Face dès qu'elle est écrite, dans un dépôt privé {model_repo}_step<N>
# (le modèle seul, sans l'état de l'optimiseur) : rien n'est perdu si le crédit s'épuise, on peut
# tester plusieurs sauvegardes, et le pod peut être supprimé dès la fin.
nohup bash -c '
  checkpoints=/workspace/outputs/{job}/checkpoints
  sent=/workspace/sent_{job}.txt
  touch "$sent"
  while :; do
    running=0
    kill -0 "$1" 2>/dev/null && running=1
    for dir in "$checkpoints"/[0-9]*; do
      # LeRobot écrit pretrained_model en entier avant de créer training_state.
      [ -d "$dir/training_state" ] || continue
      step=$(basename "$dir")
      grep -qx "$step" "$sent" && continue
      hf upload "{model_repo}_step$((10#$step))" "$dir/pretrained_model" --private && echo "$step" >> "$sent"
    done
    [ "$running" = 1 ] || break
    sleep 60
  done
' upload "$TRAIN_PID" > /workspace/upload_{job}.log 2>&1 &

# Le journal (pertes, eval_loss, vitesse, mémoire du GPU) part aussi sur Hugging Face toutes les 10 minutes et à la fin,
# dans le dépôt privé {model_repo}_journal : on peut le lire et le diagnostiquer (so101 diagnose-training) sans le pod.
nohup bash -c '
  journal=/workspace/journal_{job}
  mkdir -p "$journal"
  while :; do
    running=0
    kill -0 "$1" 2>/dev/null && running=1
    cp /workspace/train_{job}.log /workspace/upload_{job}.log "$journal"/ 2>/dev/null
    {{ date -u; nvidia-smi --query-gpu=name,utilization.gpu,memory.used,memory.total --format=csv; }} >> "$journal/gpu.log" 2>&1
    hf upload "{model_repo}_journal" "$journal" --private --repo-type model > /dev/null 2>&1
    [ "$running" = 1 ] || break
    sleep 600
  done
' journal "$TRAIN_PID" > /workspace/journal_{job}.log 2>&1 &

echo "Lancé. Suivi : tail -f /workspace/train_{job}.log   (Ctrl+C arrête l'affichage, pas l'entraînement)"
echo "Envois des sauvegardes sur Hugging Face : tail -f /workspace/upload_{job}.log"
"""


def plain_command(recipe: Recipe, dataset_repo: str, model_repo: str, steps: int) -> str:
    """Same training as a single command, for the school server (output in ./outputs)."""
    return "lerobot-train " + " ".join(_quote(a) for a in train_arguments(recipe, dataset_repo, model_repo, steps, "outputs/train"))


def _quote(arg: str) -> str:
    return f"'{arg}'" if any(c in arg for c in ' {}"') else arg
