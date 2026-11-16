# Prompt pour Codex : optimiser le calcul (CPU et GPU) du mode automatique

À coller tel quel dans Codex, depuis la racine du dépôt.

---

Tu travailles sur le dépôt `wall-e` (bras SO-101, LeRobot 0.6.1, Python 3.12, Windows, PowerShell). **Lis d'abord `AGENTS.md` en entier et
respecte-le** : `git fetch` et `git pull --ff-only` avant de commencer, tests d'abord, tous les tests verts
(`.venv\Scripts\python.exe -m pytest`), `CHANGELOG.md` à jour, documentation en français et code en anglais, pas de `git stash`, pas de
`git push` sans l'approbation explicite d'un humain, jamais de `--force`. Lis aussi `docs/seance-2026-11-17.md`, `DESIGN.md`
et `docs/rapport-technique.md` (section sur la boucle de contrôle).

## Objectif

Alléger le **processeur et la carte graphique** pendant le mode automatique (`so101 auto`, une seule session : le modèle SmolVLA est
chargé une fois), **sans changer le comportement du bras**. Raison : la boucle de contrôle doit tenir **30 Hz** sans à-coups
(le bras tremble et perd en précision quand elle prend du retard), et on veut ajouter l'enregistrement des gestes pendant les essais.

## Règle n° 1 : mesurer avant de changer

Ne suppose rien. Pour chaque point ci-dessous, **mesure d'abord** (temps par appel, utilisation CPU et GPU, mémoire) et note les chiffres
avant et après dans le `CHANGELOG.md`. Un changement qui n'apporte pas un gain mesuré ne se garde pas. La télémétrie existe déjà
(`LiveChunker.telemetry()` : `calculation_ms`, `preparation_ms`, `queue_seconds`, `loop_hz`, `wait_ticks`, affichée dans la page, groupe
« Performance »). Utilise-la et ajoute ce qui manque (profilage `cProfile` ou `time.perf_counter` autour des blocs, `torch.cuda.Event`
pour le temps GPU).

## Où chercher (pistes, à confirmer par la mesure)

1. **Inférence du modèle** (`scripts/rollout_v2.py`, `chunk_predictor`, `robot_control/auto/chunker.py`) : précision (fp16 ou bf16 si la
   carte le permet, **à valider sur la qualité des actions**), `torch.inference_mode`, `torch.compile` ou graphes CUDA si le gain est
   mesuré, copies CPU↔GPU inutiles, prétraitement des 3 images (redimensionnement, normalisation) fait sur GPU plutôt que sur CPU,
   `num_steps` (réglable en direct : 5, 10, 20, 30 ; 10 est la valeur d'entraînement : n'y touche pas par défaut).
2. **Effacement des autres pièces** (`robot_control/target/live_scene.py`, `masking.py`) : calculé à chaque prédiction sur les 3 vues.
   Peut-on mettre en cache les régions tant que la scène ne change pas ? (L'effacement est désactivable depuis la page : case
   « Erase other pieces ».)
3. **Boucle de contrôle** (`robot_control/auto/session.py`, `SessionLoop.step`) : tout ce qui s'exécute à chaque tick (30 par seconde) :
   copies d'images, `np.median` des 7 dernières images du dessus (`Bridge.snapshot`), mises à jour de réglages lues dans des fichiers JSON,
   écriture de `state.json`. Déplacer hors du tick ce qui n'a pas besoin d'y être.
4. **Détection des pièces** (`robot_control/target/conformity.py`, `analyse`) : tourne à chaque tour du contrôleur sur l'image entière
   (flou, Lab, composantes connexes, `refine_outline`, `split_by_hue`). Réduire la zone ou la résolution traitée, éviter de recalculer
   quand l'image n'a pas changé.
5. **Page et enregistreur** (`robot_control/auto/web.py` : `encode_camera`, `robot_control/auto/recorder.py`) : encodage JPEG des caméras
   affichées, fichiers JSON de l'état. L'enregistreur copie les images dans la boucle et les encode dans un fil : vérifier qu'il ne
   fait pas perdre de tours à la boucle.
6. **Caméras** : lecture via LeRobot (DirectShow, MJPG). Ne change pas la façon dont LeRobot ouvre les caméras ; mesure seulement.
7. **Fils d'exécution et verrous** : la boucle, le fil du modèle (asynchrone), le fil du contrôleur et le fil de la page se partagent un
   `Bridge`. Cherche les attentes inutiles et les verrous tenus trop longtemps.

## Garde-fous (non négociables)

- **Ne fais jamais bouger le bras** et n'exécute aucune commande qui le fasse (`so101 auto`, `check`, `manual`, `rec`, …) sans l'accord
  explicite d'un humain. Travaille avec des tests, des benchmarks hors matériel, et avec les **images des jeux de données locaux**
  (`%USERPROFILE%\.cache\huggingface\lerobot\helmo-ia\`, **en lecture seule**, copies de travail pour tout ce qui écrit).
- **Même comportement** : à graine fixe, les ordres produits par le modèle doivent rester les mêmes (ou l'écart doit être mesuré, borné,
  et expliqué). Un test automatique compare avant et après. Toute baisse de précision numérique (fp16, bf16) doit être mesurée sur
  des chunks réels, et rester **désactivée par défaut** si l'écart n'est pas négligeable.
- **Ne touche pas** à `calibration/`, aux modèles entraînés, aux enregistrements, ni aux références des caméras.
- **Pas de dépense** : pas de location de GPU, pas d'envoi sur Hugging Face, pas de jeton. L'humain tape `hf auth login` lui-même.
- Limites de sécurité des réglages en direct : vitesses ≤ 1, force de la pince ≤ 100 % (jamais au-dessus de la limite de couple de
  LeRobot) : ne les assouplis pas.
- Pas de nouvelle dépendance lourde sans l'accord d'un humain.

## Livrables

1. Un **rapport de mesures** court (tableau avant / après : ms par bloc, % CPU, % GPU, mémoire, `loop_hz`, `wait_ticks`), dans le
   `CHANGELOG.md` et une section de `docs/rapport-technique.md` (sans emoji, sans Mermaid, avec les sources).
2. Les changements, **un commit par optimisation**, chacun avec son gain mesuré dans le message.
3. Des tests qui verrouillent le comportement (mêmes ordres, mêmes détections sur les images locales : toutes les pièces des premiers
   plans des jeux `MULTI_*` restent conformes, l'étoile est reconnue).
4. Une liste des pistes **rejetées** et pourquoi (gain non mesuré, risque pour la précision).
5. **Pas de push** : montre `git log origin/main..HEAD --oneline` et attends l'approbation d'un humain.

Quand tu as fini, résume en 10 lignes : ce qui a gagné, de combien, ce qui reste, et ce qu'il faut **tester avec le vrai bras** (jamais toi).
