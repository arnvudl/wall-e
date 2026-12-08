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

## DJI Osmo Action 6 à 26 cm : essai immobile et preuve PIA

**État au 7 décembre 2026 : expérimental, sans TCP.** La DJI ne remplace pas encore la Logitech
dans le dialogue réel Romo. Le comparatif choisit une proposition X/Y/angle, explicitement non envoyée.
Le [rapport technique](../rapport-technique.md#dji-osmo-action-6--preuve-pia-du-7-décembre-2026)
donne les résultats et leurs limites.

### Montage, flux et calibration exacts

Brancher la DJI en USB données et sélectionner son mode **Webcam** sur la caméra. Le périphérique
Windows attendu est `OsmoAction6`, lu par PyAV/DirectShow, par son nom et non par son indice USB.
Conserver le portrait, le même champ/zoom et le support fixe ; la distance verticale objectif/tapis
mesurée est **26 cm**. Le support doit rester hors du passage des deux bras. Le carré intérieur
mesure **100 × 100 mm** ; ses quatre coins et l’ArUco **1** sont visibles dans la référence.
Fermer les autres aperçus DJI avant toute acquisition. Les trois vues de SmolVLA restent inchangées.

La demande au pilote est **1920 × 1080 à 30 images/s**, mais les PNG réellement enregistrés dans
cette séance ont **1920 × 1088 pixels**. Les bandes noires sont retirées avec le rectangle sauvegardé
`[656, 0, 1264, 1080]` : image utile **608 × 1080**, sans agrandissement logiciel ni rotation ajoutée.
Chaque mesure vérifie la résolution attendue ; changer le mode vidéo exige une nouvelle préparation.
Les dimensions effectivement décodées figurent dans `measurement.transport_size` d’un résultat valide.

Sur le PC de Tim, le profil utilisé est :

```text
robot_control_data/dji-comparison/f8427a683f2947fcbffb25ecf9acd6ce/config.json
```

Ce fichier local ignoré par Git contient `mode=fixed_square`, `height_cm=26`, les coins du carré,
l’ArUco 1, focale/distorsion/pose et la référence `empty.png` du même dossier. L’ajustement sur le carré,
le marqueur et la hauteur donne **0,584 px** d’erreur de reprojection ; `calibration_validated=false`
reste volontaire : ce n’est pas une calibration métrologique indépendante sur mire.
Il ne faut utiliser ni le profil ancien à 63 cm, ni les paramètres Logitech pour la DJI.

Si ce profil n’existe pas sur un autre PC, ou si le support/champ a changé, préparer une **nouvelle**
référence (carré et tapis vides, bras hors tension), sans écraser celles des trois caméras :

```powershell
cd "C:\HELMo\BLOC_3\B3Q1\projet_robotique_v2\wall-e"
.\.venv\Scripts\python.exe scripts\dji_compare.py prepare --height-cm 26 --fixed-square --square-mm 100 100
```

Taper `VIDE` uniquement quand la scène est vide. La commande affiche le nouveau `config.json` à utiliser.
Sur un autre chemin d’installation, adapter le dossier de projet et le chemin du profil local.

### Tester une mesure, sans connecter les bras

1. Arrêter `so101 auto`, Romo et tout autre outil caméra. Mettre les deux bras immobiles, hors tension,
   dans une position ne masquant pas le carré. Cette commande n’ouvre ni moteurs, ni port série, ni TCP.
2. Garder la DJI et le tapis fixes. Poser **une seule** pièce dans le carré, retirer les mains.
   Pour certifier la précision, relever indépendamment le centre X/Y et l’orientation avec un gabarit
   mesuré ou une règle/équerre ; ne pas prendre la mesure caméra comme vérité terrain.
3. Depuis PowerShell, exécuter :

```powershell
cd "C:\HELMo\BLOC_3\B3Q1\projet_robotique_v2\wall-e"
$djiProfile = ".\robot_control_data\dji-comparison\f8427a683f2947fcbffb25ecf9acd6ce\config.json"
.\.venv\Scripts\python.exe scripts\dji_compare.py measure "$djiProfile" --shape triangle
```

Remplacer `triangle` par `star`, `hexagon` ou `circle` selon la pièce réellement présente.
Un nouveau dossier `robot_control_data/dji-comparison/static/<identifiant>/` reçoit les sept PNG
bruts et `measurement.json` : profil et son SHA-256, dimensions, mesure ou refus, `sent_to_romo=false`.
Code de sortie **0** si mesure complète ; **2** si refus caméra. Le programme ne fait pas bouger les bras.
Il ne vérifie pas électroniquement leur immobilité : l’opérateur assure cette condition pour cet essai seul.

Exemple de champs de résultat (pose réelle enregistrée lors du comparatif, pas une nouvelle acquisition) :

```json
{"frame_id":"romo_red_dot","sent_to_romo":false,
 "measurement":{"ok":true,"pose":[63,83,161],
 "transport_size":[1920,1088],"active_size":[608,1080]}}
```

`pose` signifie `[X en mm, Y en mm, angle en degrés]`. Exemple de refus de connexion :
`DJI sans réponse après 15 s : vérifier USB, mode webcam et autres aperçus caméra. Aucun envoi à Pierre.`
Un angle illisible produit `ok=false`, un motif explicite et éventuellement des X/Y séparément valides ;
il ne devient jamais un angle inventé.

### Replacer la caméra et tester le cycle complet

Pour retrouver la référence, carré vide et bras immobiles :

```powershell
.\.venv\Scripts\python.exe scripts\dji_compare.py align "$djiProfile"
```

Espace change la superposition ; Q ferme et libère la caméra. Le comparatif suivant **fait bouger
WALL-E** et exige le garde-fou habituel ; ce n’est pas l’essai immobile :

```powershell
.\.venv\Scripts\so101.exe check --id mon_bras_follower
.\.venv\Scripts\so101.exe auto --compare-dji "$djiProfile"
```

Garder Romo éteint. Après chaque dépose conforme, attendre le résultat, retirer la pièce, puis
relancer une demande. Le détail des sources et refus est dans le [processus de dépose](../architecture/05-deposer-verifier.md).

Diagnostic reproductible avant/après de la mesure DJI, sans matériel : `python scripts/dji_compare.py replay CONFIG DOSSIER_IMAGES...` (sept PNG originaux par dossier).

Repositionnement DJI : `python scripts/dji_compare.py save-reference CONFIG` conserve la photo associée à la calibration ; `python scripts/dji_compare.py align CONFIG` affiche les guides magenta (Espace change la vue, Q ferme). Utiliser carré vide avant le mode automatique et fermer le guide pour libérer la caméra.
