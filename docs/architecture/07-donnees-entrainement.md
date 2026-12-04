# 7 · Données et entraînement

Les démonstrations sont enregistrées au bras leader, une forme par jeu de données, puis envoyées en privé sur
Hugging Face. Elles ne vont jamais dans Git. `so101 prepare` les réunit, corrige l'instruction de chaque épisode et met
de côté un épisode sur dix comme jeu de test, jamais vu à l'entraînement. `so101 cible` fabrique les jeux v2 :
- `cible` : épisodes coupés après la prise, état de 10 valeurs avec la posture cible ;
- `coupe` : les mêmes épisodes, état de 6 valeurs ;
- `effacer` : copies où les autres pièces sont effacées des images.

L'entraînement tourne sur Runpod, avec la commande produite par `so101 train-commands`. Son journal est récupéré dans
`entrainements/`. Les sauvegardes du modèle sont classées sur le jeu de test, sur le pod même. Le modèle choisi se
nomme explicitement dans `so101 auto --model`.

```mermaid
flowchart LR
  REC["so101 rec<br/>démonstrations au leader"] --> PUSH["so101 push<br/>Hugging Face privé"]
  PUSH --> PREP["so101 prepare<br/>1 jeu + test (1 sur 10)"]
  PREP --> CIBLE["so101 cible · depose · effacer<br/>jeux v2, trajets de dépose"]
  CIBLE --> TRAIN["Runpod<br/>so101 train-commands"]
  TRAIN --> JOURNAL["Journal → entrainements/"]
  TRAIN --> EVAL["eval_checkpoints.py<br/>classement sur le test"]
  EVAL --> MODEL["Modèle choisi<br/>so101 auto --model"]
  PAGE["Rec de la page :<br/>Garder / Supprimer"] -. "pas encore<br/>converti" .-> PREP
```

Le Rec de la page enregistre les bonnes prises du mode automatique (`robot_control_data/recordings/`). Rien n'est gardé
sans le choix d'un humain : « Supprimer » envoie à la corbeille. Ces enregistrements servent aujourd'hui à rejouer des
approches dans le jumeau (`scripts/v4_twin.py`). Ils ne sont pas encore convertis en jeu d'entraînement.

**Fichiers sources** : `robot_control/modes/rec.py`, `robot_control/hardware/recorder.py`, `robot_control/modes/push.py`,
`robot_control/modes/prepare.py`, `robot_control/modes/target_prep.py`, `robot_control/target/plan.py`,
`robot_control/target/masked_dataset.py`, `robot_control/modes/train_commands.py`, `scripts/fetch_training_journal.py`,
`scripts/eval_checkpoints.py`, `robot_control/auto/recorder.py`. Procédure : [guides/entrainement-runpod.md](../guides/entrainement-runpod.md).

**Non validé** : une perte de validation basse ne garantit pas la réussite sur le bras. Aucun réentraînement sur les
prises gardées n'a été fait.
