# Outils d'analyse et de données (lancés par Claude, pas dans le menu)

Ces commandes servent à préparer les données et à regarder ce qui s'est passé. Elles ne font pas bouger le bras. Le menu
`so101` ne garde que ce qui sert au labo. Toutes se lancent depuis le dossier du projet, avec `.venv\Scripts\python.exe -m
robot_control.cli <commande>` ou, si le programme est installé, `so101 <commande>`.

## Voir un enregistrement, un essai

| Commande | Ce qu'elle fait |
|---|---|
| `so101 rerun episode STAR_V2 3` | Un épisode dans Rerun : bras en 3D sur le vrai tapis, 3 caméras en place, ordres et mesures |
| `so101 rerun episode STAR_V2 3 --jumeau` | Pareil, avec le jumeau MuJoCo qui rejoue les mêmes ordres |
| `so101 rerun qualite [--catalogue]` | Contrôle de tous les épisodes (images perdues, pas de prise…), tableau CSV, catalogue Rerun |
| `so101 rerun ouvrir [fichier.rrd]` | Ouvre un essai gardé (par défaut le dernier) |

## Préparer les données de la v2

| Commande | Ce qu'elle fait |
|---|---|
| `so101 prepare` | Fusionne les jeux, met les consignes, met de côté le jeu de test (menu interactif) |
| `so101 effacer [JEU …]` | Copies des enregistrements MULTI avec les pièces autres que la cible effacées |
| `so101 cible formes_v2` | Écrit `formes_v2_cible_*` (état à 10 valeurs) et `formes_v2_coupe_*` (6 valeurs) |
| `so101 depose` | Trajets de dépose par case et vers la poubelle, tirés des démonstrations |
| `so101 retirer JEU N …` | Retire des épisodes ratés d'un enregistrement (l'ancien va à la corbeille) |

## Entraînement

| Commande | Ce qu'elle fait |
|---|---|
| `so101 train-commands` | Script Runpod ou commande du serveur de l'école (aussi dans le menu 6) |
| `so101 diagnose-training journal.log` | Meilleure étape, sur-apprentissage, plateau |
| `python scripts/fetch_training_journal.py <modèle>` | Garde le journal d'un entraînement dans `entrainements/` |
| `python scripts/eval_checkpoints.py <modèle> --test <jeu_test>` | Classe les sauvegardes sur le jeu de test (à lancer sur le pod) |

## Jumeau numérique (sans le bras)

| Commande | Ce qu'elle fait |
|---|---|
| `python scripts/twin_trial.py <modèle> --shape hexagon --piece 0.08 -0.20` | Le modèle conduit le bras simulé ; fichier Rerun et planche JPEG |
| `so101 auto --jumeau [--inference async] [--pieces "circle:0.12:-0.15 star:0.06:-0.22"]` | Le cycle automatique complet, avec la page de suivi |
| `python scripts/twin_viewer.py` | L'ancienne page 3D du jumeau (curseurs de calage du bras) |

## Mode automatique sur le vrai robot

`so101 auto` (menu 1). Avant : `so101 vide` (menu 2 → 2), photo de la cellule vide, sans pièce, caméras là où elles resteront.


Comparatif local DJI après dépose, sans Pierre : `python scripts/dji_compare.py prepare --height-cm 63`
(tapis vide confirmé), puis `so101 auto --compare-dji CONFIG`. Une pause est imposée après chaque dépose
conforme mesurée. Bilan : `python scripts/dji_compare.py report DOSSIER_SESSION`.
Détail et limites : [processus de dépose](../architecture/05-deposer-verifier.md).

DJI fixe ne voyant qu’un marqueur : `python scripts/dji_compare.py prepare --height-cm 26 --fixed-square --square-mm 100 100` après mesure des dimensions intérieures du ruban. Le profil obtenu reste réservé au comparatif sans Pierre.

Diagnostic reproductible avant/après de la mesure DJI, sans matériel : `python scripts/dji_compare.py replay CONFIG DOSSIER_IMAGES...` (sept PNG originaux par dossier).

Repositionnement DJI : `python scripts/dji_compare.py save-reference CONFIG` conserve la photo associée à la calibration ; `python scripts/dji_compare.py align CONFIG` affiche les guides magenta (Espace change la vue, Q ferme). Utiliser carré vide avant le mode automatique et fermer le guide pour libérer la caméra.
