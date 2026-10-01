# Entraîner le modèle sur le serveur GPU de l'HELMo

Ce document explique comment récupérer le jeu de données d'imitation du pôle IA
et entraîner la politique du bras SO-101 sur une carte graphique.

## Le jeu de données

| | |
|---|---|
| Dépôt | [`Wall-E-Romo/so101_hexagone`](https://huggingface.co/datasets/Wall-E-Romo/so101_hexagone) (privé) |
| Contenu | 70 démonstrations de pick and place d'un hexagone conforme, téléopérées au bras leader |
| Volume | 20 342 images à 30 Hz (≈ 11 min), 189 Mo |
| Caméras | 3 webcams Logitech C310 en 640 × 480 : `trepied`, `statif`, `boite` |
| Format | LeRobotDataset v3, enregistré avec LeRobot **0.6.1** |

## 1. Accès au dépôt privé

Deux possibilités, au choix :

- **Recommandé : un compte Hugging Face.** Donnez-nous votre identifiant
  Hugging Face ; nous vous ajoutons à l'organisation `Wall-E-Romo` avec le rôle
  lecture (ou écriture, pour y renvoyer le modèle entraîné). Vous vous connectez
  ensuite avec votre propre jeton.
- **Sans compte : un jeton en lecture seule** limité à ce dépôt, que nous vous
  transmettons en privé (pas par un canal public). Il peut être révoqué à tout
  moment.

## 2. Installation (Linux, Python 3.12 ou plus récent)

```bash
python3 -m venv ~/lerobot-env
source ~/lerobot-env/bin/activate
pip install "lerobot[dataset,training]==0.6.1"
hf auth login        # coller le jeton (lecture suffit pour entraîner)
```

Vérifier que PyTorch voit la carte :

```bash
python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"
```

## 3. Entraîner ACT (commande validée par M. Baltus)

C'est la commande utilisée sur le serveur GPU de l'HELMo. Le jeu de données se
télécharge au premier lancement, et le modèle entraîné est envoyé
automatiquement sur Hugging Face à la fin :

```bash
lerobot-train --dataset.repo_id=Wall-E-Romo/so101_hexagone --policy.type=act --policy.device=cuda --output_dir=outputs/train/act_hexagone --job_name=act_hexagone --policy.repo_id=Wall-E-Romo/act_hexagone --policy.push_to_hub=true
```

- `--policy.repo_id` : dépôt Hugging Face qui reçoit le modèle
  (https://huggingface.co/Wall-E-Romo/act_hexagone).
- `--policy.push_to_hub=true` : nécessite un jeton avec droit d'**écriture**
  sur l'organisation `Wall-E-Romo`.
- Pour un nouveau jeu de données, changer `--dataset.repo_id`, `--output_dir`,
  `--job_name` et `--policy.repo_id`.

## 4. Variante récente : SmolVLA (optionnelle)

Modèle vision-langage-action de Hugging Face (2025), déjà pré-entraîné sur des
données de bras SO-100/SO-101, que l'on adapte à nos démonstrations. Il demande
une carte d'au moins 24 Go et plus de temps qu'ACT.

```bash
lerobot-train \
  --policy.path=lerobot/smolvla_base \
  --dataset.repo_id=Wall-E-Romo/so101_hexagone \
  --policy.device=cuda \
  --policy.push_to_hub=false \
  --output_dir=outputs/train/smolvla_hexagone \
  --job_name=smolvla_hexagone \
  --steps=8000 \
  --batch_size=64 \
  --num_workers=8 \
  --save_freq=2000 \
  --wandb.enable=false
```

## 5. Nous renvoyer le modèle

Si le modèle n'a pas été envoyé sur Hugging Face, le dossier à nous transmettre
est :

```
outputs/train/act_hexagone/checkpoints/last/pretrained_model/
```

(environ 200 Mo pour ACT). Nous le testons ensuite sur le bras au labo B05-06.

## Ce qui a été vérifié

- La commande ACT a été lancée par M. Baltus sur le serveur GPU de l'HELMo.
- Le jeu de données en ligne a été contrôlé fichier par fichier après l'envoi.
- La commande SmolVLA suit la documentation de LeRobot ; elle n'a pas encore
  été lancée par nous.
- Aucun entraînement n'a encore tourné : les durées ne sont pas mesurées.
