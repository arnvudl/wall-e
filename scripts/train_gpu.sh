#!/usr/bin/env bash
# Entraîne la politique du SO-101 (pôle IA, HELMo) sur un serveur GPU Linux.
#
# Utilisation, en une ligne :
#   HF_TOKEN=hf_xxx bash train_gpu.sh
#
# Options (variables d'environnement, toutes facultatives) :
#   POLICY=act|smolvla       modèle à entraîner (défaut : act)
#   STEPS=20000              nombre d'étapes d'entraînement
#   DATASET=Wall-E-Romo/so101_hexagone
#   PUSH_REPO=Wall-E-Romo/act_so101_hexagone   renvoie le modèle sur Hugging Face
#                                              (jeton en écriture nécessaire)
#   WORKERS=8                processus de chargement des vidéos (≈ nombre de cœurs CPU)
set -euo pipefail

: "${HF_TOKEN:?Définissez HF_TOKEN avec le jeton Hugging Face fourni par le pôle IA : HF_TOKEN=hf_xxx bash train_gpu.sh}"
export HF_TOKEN

POLICY="${POLICY:-act}"
DATASET="${DATASET:-Wall-E-Romo/so101_hexagone}"
WORKERS="${WORKERS:-8}"
ENV_DIR="${ENV_DIR:-$HOME/lerobot-env}"
NAME="${POLICY}_$(basename "$DATASET")"
OUT="outputs/train/${NAME}_$(date +%Y%m%d_%H%M%S)"

# LeRobot 0.6.1 requires Python 3.12 or newer.
PYTHON="${PYTHON:-python3}"
if ! "$PYTHON" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)'; then
  echo "Python 3.12 ou plus récent est requis ($("$PYTHON" --version) trouvé). Indiquez-le avec PYTHON=python3.12." >&2
  exit 1
fi

if [ ! -x "$ENV_DIR/bin/lerobot-train" ]; then
  echo "== Installation de LeRobot 0.6.1 dans $ENV_DIR"
  "$PYTHON" -m venv "$ENV_DIR"
  "$ENV_DIR/bin/pip" install --upgrade pip
  "$ENV_DIR/bin/pip" install "lerobot[dataset,training]==0.6.1"
fi
# shellcheck disable=SC1091
source "$ENV_DIR/bin/activate"

echo "== Carte graphique"
python -c 'import torch, sys; ok = torch.cuda.is_available(); print(torch.cuda.get_device_name(0) if ok else "AUCUN GPU CUDA"); sys.exit(0 if ok else 1)'

echo "== Accès au jeu de données $DATASET"
python -c "from huggingface_hub import HfApi; HfApi().dataset_info('$DATASET'); print('accès OK')"

if [ -n "${PUSH_REPO:-}" ]; then
  PUSH_ARGS=(--policy.push_to_hub=true "--policy.repo_id=$PUSH_REPO")
else
  PUSH_ARGS=(--policy.push_to_hub=false)
fi

case "$POLICY" in
  act)
    STEPS="${STEPS:-20000}"
    POLICY_ARGS=(--policy.type=act --policy.use_amp=true --batch_size=8 --save_freq=5000)
    ;;
  smolvla)
    STEPS="${STEPS:-8000}"
    POLICY_ARGS=(--policy.path=lerobot/smolvla_base --batch_size=64 --save_freq=2000)
    ;;
  *)
    echo "POLICY doit valoir act ou smolvla (reçu : $POLICY)." >&2
    exit 1
    ;;
esac

echo "== Entraînement $POLICY, $STEPS étapes -> $OUT"
lerobot-train \
  --dataset.repo_id="$DATASET" \
  "${POLICY_ARGS[@]}" \
  --policy.device=cuda \
  "${PUSH_ARGS[@]}" \
  --output_dir="$OUT" \
  --job_name="$NAME" \
  --steps="$STEPS" \
  --num_workers="$WORKERS" \
  --wandb.enable=false

echo "== Terminé. Modèle : $OUT/checkpoints/last/pretrained_model"
if [ -n "${PUSH_REPO:-}" ]; then
  echo "   et sur Hugging Face : https://huggingface.co/$PUSH_REPO"
fi
