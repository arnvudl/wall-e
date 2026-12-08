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

DJI fixe ne voyant qu’un marqueur : `python scripts/dji_compare.py prepare --height-cm 26 --fixed-square --square-mm 100 100` après mesure des dimensions intérieures du ruban. Le profil obtenu peut être choisi explicitement dans la configuration locale de production, après contrôle statique.

## DJI Osmo Action 6 à 26 cm : essai immobile et preuve PIA

**État au 8 décembre 2026 :** mesure combinée raccordée au mode normal si activée par profil local.
Le comparatif reste sans TCP ; en production, proposition et confirmation prennent deux lots frais
avant l’envoi existant à Romo. Le cycle réel entre les bras avec cette intégration reste à vérifier.
Le [rapport technique](../rapport-technique.md#dji-osmo-action-6--preuve-pia-du-7-décembre-2026)
donne les résultats et leurs limites.

### Montage, flux et calibration exacts

Brancher la DJI en USB données et sélectionner son mode **Webcam** sur la caméra. Le périphérique
Windows attendu est `OsmoAction6`, lu par PyAV/DirectShow, par son nom et non par son indice USB.
Conserver le cadrage du profil choisi, le même champ/zoom et le support fixe ; la distance verticale objectif/tapis
mesurée est **26 cm**. Le support doit rester hors du passage des deux bras. Le carré intérieur
mesure **100 × 100 mm** ; ses quatre coins et l’ArUco **1** sont visibles dans la référence.
Fermer les autres aperçus DJI avant toute acquisition. Les trois vues de SmolVLA restent inchangées.

La demande au pilote est **1920 × 1080 à 30 images/s**, mais les PNG réellement enregistrés dans
la séance du 7 décembre ont **1920 × 1088 pixels**, dont **608 × 1080** utiles en portrait.
La nouvelle référence du **8 décembre**, en paysage, reçoit aussi **1920 × 1088** et sauvegarde
`[0, 0, 1920, 1080]` : image utile **1920 × 1080**, sans agrandissement logiciel.
Chaque mesure vérifie la résolution attendue ; changer le mode vidéo exige une nouvelle préparation.
Les dimensions effectivement décodées figurent dans `measurement.transport_size` d’un résultat valide.

Sur le PC de Tim, le profil utilisé est :

```text
robot_control_data/dji-comparison/a0800855df3340ae98b61fd73ce01ad5/config.json
```

Ce fichier local ignoré par Git contient `mode=fixed_square`, `height_cm=26`, les coins du carré,
l’ArUco 1, focale/distorsion/pose et la référence `empty.png` du même dossier. L’ajustement sur le carré,
le marqueur et la hauteur donne **1,84 px** d’erreur de reprojection ; `calibration_validated=false`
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
$djiProfile = ".\robot_control_data\dji-comparison\a0800855df3340ae98b61fd73ce01ad5\config.json"
.\.venv\Scripts\python.exe scripts\dji_compare.py measure "$djiProfile" --shape triangle
```

Remplacer `triangle` par `star`, `hexagon` ou `circle` selon la pièce réellement présente.
Un nouveau dossier `robot_control_data/dji-comparison/static/<identifiant>/` reçoit les sept PNG
bruts et `measurement.json` : profil et son SHA-256, dimensions, mesure ou refus, `sent_to_romo=false`.
Code de sortie **0** si mesure complète ; **2** si refus caméra. Le programme ne fait pas bouger les bras.
Il ne vérifie pas électroniquement leur immobilité : l’opérateur assure cette condition pour cet essai seul.

Exemple de champs de résultat (hexagone, `--shape hexagon`, profil actif et bras immobiles le 8 décembre) :

```json
{"frame_id":"romo_red_dot","sent_to_romo":false,
 "measurement":{"ok":true,"pose":[21,21,12],
 "transport_size":[1920,1088],"active_size":[1920,1080]}}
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


### Activer la DJI pour le dialogue réel Romo

Ce PC est configuré par `robot_control_data/link/dji.json` (ignoré par Git) :

```json
{"enabled":true,"profile":"robot_control_data/dji-comparison/a0800855df3340ae98b61fd73ce01ad5/config.json"}
```

La configuration est chargée au démarrage : arrêter et relancer la cellule si elle change.
Un profil manquant/invalide alors qu’il est activé est une erreur explicite ; aucun ancien profil
n’est deviné. Sur un PC sans ce fichier, le mode Logitech seul est explicitement journalisé.
`enabled=false` sélectionne volontairement la Logitech seule.
Après avoir fermé les aperçus caméra et obtenu le garde-fou, lancer normalement :

```powershell
.\.venv\Scripts\so101.exe auto
```

Le journal doit indiquer **Romo mesure combinée DJI/Logitech activée** et le nouveau profil.
Activer Romo dans sa page seulement quand les deux côtés sont prêts. Les sources X/Y et angle
sont journalisées pour chaque lot ; les coordonnées ne sont transmises qu’après la confirmation
fraîche et les contrôles de zone. Une panne DJI laisse la mesure en attente avec motif, sans
inventer de pose ni basculer silencieusement pour une panne technique.


### Lancement habituel avec vérification des quatre caméras

```powershell
.\.venv\Scripts\so101.exe
```

Choisir **1 Lancer la cellule**. Valider successivement dessus, paysage et PC, puis la DJI
activée sur ce PC. Sur la fenêtre DJI : carré vide, superposer les guides et vérifier le repère,
puis **Entrée**. **Espace/O** change la vue ; **Q/Échap** ou fermer la fenêtre annule le lancement.
Entrée confirme le placement même sans indicateur vert ; les contrôles de mesure de production restent actifs. Les caméras sont ouvertes une à une pour
libérer l’USB, puis le menu propose la photo vide et démarre la cellule. La DJI est une quatrième
caméra de contrôle/mesure, pas une quatrième entrée du modèle. Pour refaire seulement le contrôle :
`.\.venv\Scripts\so101.exe cameras --align`.


Dernière préparation du 8 décembre : profil `a0800855df3340ae98b61fd73ce01ad5`, après constat
d’un déplacement de 33,8 px depuis la référence précédente. Les marges du recalage sont dans
`registration_limits_px` : translation 12 px, déformation 2,5 px, variation 1,5 px. Les anciens
profils sont conservés. Une ouverture de cellule en cours doit être arrêtée puis relancée pour
charger ce nouveau profil ; le script n’édite pas les paramètres d’un processus déjà lancé.
Deux lots réels hexagone passent, dont une sélection DJI seule lorsque la Logitech refuse ;
exemple prêt à encoder (non envoyé par le test) : `FORME_PRESENTE,HEXAGONE,21,21,12@`.

## Sauvegarde locale avant examen — 8 décembre 2026

Point de reprise du dernier cours : **`2f3920ad69bdbffda06cf7246ce2004974d94698`**, sur `dev`.
La méthode des médianes est annulée ; le calcul des scores précédent est restauré. Les autres
corrections de la séance sont conservées. Validation de cette version : **1 139 tests réussis,
9 ignorés**, sans nouveau mouvement du bras pour la sauvegarde.

La sauvegarde **reste sur le PC de Tim** :
`C:\HELMo\BLOC_3\B3Q1\sauvegardes_robotique\avant-examen-20261208-132930`.
C’est un dossier complet restaurable, pas un ZIP : **143 505 fichiers**, **18,918 Gio**.
Il est séparé du dossier de travail. Aucun modèle, enregistrement ni environnement n’est ajouté à GitHub.
Seuls le code et cette note de restauration sont poussés sur `origin/dev`.

- `wall-e/` : projet complet, historique `.git`, environnement `.venv`, calibrations, réglages locaux,
  profils DJI, photos, enregistrements locaux et `outputs` ; les fichiers de travail de cette sauvegarde sont exclus.
- `modeles-huggingface/` : caches Wall-E-Romo présents sur ce PC, dont le modèle utilisé
  `smolvla_formes_v2_cible_reg_step2000`. Les modèles jamais téléchargés et datasets externes au projet ne sont pas inclus.
- `wall-e-historique.bundle` : copie autonome de toutes les références et de l’historique Git.
- `manifest.json`, `fichiers-sha256.jsonl` : version, périmètre et empreintes des fichiers sauvegardés.
- `versions-environnement.txt` : versions de Python et des 102 paquets installés.
- `RESTAURATION.txt` : instructions locales de reprise.

Tous les fichiers sont présents et ont été lus pour calculer leur SHA256, puis comparés aux sources.
Seuls deux fichiers de suivi distant Git diffèrent après le push (`refs/remotes/origin/dev` et son journal) ;
le snapshot Git reste valide au commit ci-dessus. `git fsck` et `git bundle verify` passent.
Les identifiants, pilotes et installation Windows ne font pas partie de cette copie du projet.

Empreinte SHA256 de l’inventaire :
`2318be8608234c8f966f3823c4d03c2b6b0329ae3fa60074f7a63ec5e4414934`.
Empreinte SHA256 du bundle :
`26e51b42c4397edcffe7b86facb1b80121f453fa7f86090e1da282808774f6d6`.

Pour vérifier ces deux fichiers dans PowerShell :

```powershell
$backupRobot = "C:\HELMo\BLOC_3\B3Q1\sauvegardes_robotique\avant-examen-20261208-132930"
Get-FileHash -Algorithm SHA256 -LiteralPath "$backupRobot\fichiers-sha256.jsonl"
Get-FileHash -Algorithm SHA256 -LiteralPath "$backupRobot\wall-e-historique.bundle"
```

Pour restaurer le projet complet sur ce PC, garder d’abord de côté la version courante, puis recopier
`wall-e/` au chemin original `C:\HELMo\BLOC_3\B3Q1\projet_robotique_v2\wall-e`.
Recopier les dossiers de `modeles-huggingface/` dans `C:\Users\timde\.cache\huggingface\hub`.
Sur un autre PC ou chemin, recréer `.venv` selon [README.md](../../README.md) et réinstaller les pilotes.
Le bundle permet aussi de récupérer seulement le code et son historique, dans un nouveau dossier :

```powershell
git clone "$backupRobot\wall-e-historique.bundle" "C:\HELMo\BLOC_3\B3Q1\wall-e-restaure"
```

La sauvegarde n’ouvre ni moteurs, ni caméras, ni liaison Romo. Avant tout mouvement après restauration,
refaire les contrôles caméra et `so101 check` décrits dans le projet.
