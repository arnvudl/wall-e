# Changelog

Toutes les évolutions notables du projet, les plus récentes en haut. À compléter à chaque changement du
programme, des commandes ou de la méthode (voir [AGENTS.md](AGENTS.md)). « Hors dépôt » liste ce qui s'est
passé ailleurs que dans le code : enregistrements, Hugging Face, entraînements.

## 2026-11-16

### Hors dépôt
- Diagnostic de `smolvla_formes_v2_cible_reg` : poids vérifiés, 17 observations de test, 136 paquets.
  Bruit à 0,3 : irrégularité calculée réduite de 84 %, sans réentraînement ni essai matériel.
  Bug conditionnel de rejeu de commandes périmées reproduit dans le commit distant `94f61d2` ;
  correctif préparé hors Git, non intégré. Méthode, résultats et limites consignés dans
  `docs/rapport-technique.md` (9.2) et `docs/strategie.md`.

## 2026-10-20

### Ajouté
- **Atelier virtuel MuJoCo** : menu 6 / `so101 sim`, SO-101 officiel à une révision fixe, table, quatre
  formes, poubelle, trois caméras virtuelles. Lecture des commandes ou réponse mécanique simulée,
  pause, ralenti, image par image, pilotage clavier, comparaison de modèles sur observations réelles
  et essai exploratoire en boucle fermée sur images de synthèse. Aucun matériel physique utilisé.
- Extra d'installation `sim` (MuJoCo 3.16.0), installation explicite des maillages (`--install`),
  import d'une banque depuis des enregistrements locaux (`--import-dataset`), comparaison complète
  (`--benchmark`) et vérification sans interface avec quatre rendus (`--headless`).

### Corrigé
- Atelier virtuel : base tournée de −90° pour aligner la pince avec les zones, poubelle éloignée
  de la prise, lecture de l'épisode complet (312 images / 10,4 s) plutôt que d'un extrait de 1,67 s,
  barre de lecture, dernière posture et relance corrigées. Comparaison des trois réglages sur tout
  le cycle avec les observations enregistrées. Contacts des doigts simplifiés et solveur de frottement
  corrigés ; la démonstration de référence soulève et dépose le cercle en physique, sans attache artificielle.
- Les tests sont cherchés uniquement dans `tests/`, pour ne pas collecter ceux des bibliothèques
  téléchargées dans les résultats ignorés par Git.

### Hors dépôt
- Diagnostic des sauvegardes SmolVLA v1 `step7100` et `step5680`, téléchargées en lecture seule et
  vérifiées par empreinte : commandes irrégulières sur 16 observations réelles du cercle. Réduire le
  bruit initial atténue fortement les allers-retours ; bruit nul testé hors matériel uniquement.
- MuJoCo installé sur le PC de Tim ; modèle CAD et banque d'observations dans `robot_control_data/simulation/`,
  poids, mesures et résultats dans `outputs/`. Aucun entraînement, envoi ou mouvement du vrai bras.

## 2026-10-19

### Modifié
- **Caméras renommées pour la v2** : `dessus` (vue de dessus), `pc` (caméra près du PC), `paysage` (vue
  basse), toutes à gauche du tapis ; elles deviennent camera1, camera2, camera3 pour SmolVLA. La v1
  utilisait `globale`, `gauche`, `droite` : ses modèles ne se testent plus tels quels.
- Nouvelles images de référence des caméras (`calibration/cameras/`), prises dans le montage v2 en 16:9.

### Corrigé
- Un jeu de données créé par une session interrompue (pas encore de vidéo) passait en AV1 : sauvegarde de
  ~15 s par épisode au lieu de ~0,1 s. Il garde maintenant l'encodage rapide (H.264 pendant l'épisode).
- Le menu lance chaque commande dans un processus séparé : une commande arrêtée sur une erreur pouvait
  garder le port du bras ouvert (« Impossible d'ouvrir le port COM7 » jusqu'à la fermeture du menu).

## 2026-10-18

### Ajouté
- `scripts/aruco_sheet.py` : planche de marqueurs ArUco (4x4, id 0 à 3, 50 mm) dans un carré blanc de 8 mm
  avec un trait de découpe, pour les 4 coins du tapis (`calibration/aruco/aruco_4x4_ids0-3_50mm.pdf`). Les
  marqueurs de 40 mm découpés au ras du noir n'étaient pas détectés sur le tapis vert foncé.
- **Plan d'enregistrement v2** (`robot_control/modes/plan.py`) : 4 formes × 60 épisodes (90 au départ, ramené à 60 le 19 octobre), 40 non
  conformes, 4 × 10 pièces collées ou empilées (320), avec le nombre d'épisodes déjà enregistrés sur ce PC.

### Modifié
- **Menu simplifié** : 1 Préparer la séance (moteurs des deux bras, garde-fou, recalage des caméras, arrêt
  à la première erreur), 2 Enregistrer (plan v2), 3 Tester un modèle, 4 Données, 5 Plus (téléopération,
  caméras, vision, installation, tests moteurs, réglages avancés).
- **Caméras en 640 × 360 (16:9)** pour l'enregistrement, les tests, les photos et le recalage
  (`config.CAMERA_WIDTH/HEIGHT`) : en 640 × 480, nos caméras coupent les côtés de l'image. Les modèles v1
  (640 × 480) ne sont plus testables tels quels.
- Docs : stratégie, rapport (§2, §4.6, §7, §8), v1 (§7 résultats du 16 octobre), séance du 19 octobre
  réécrite pour le montage v2 et l'enregistrement complet.

### Hors dépôt
- 16 octobre, test de `smolvla_formes_v1` sur le bras (cercle) : dépose bonne, prise qui tâtonne (une
  dizaine d'essais), caméra globale décalée de 25 à 40 px et tournée de 3 à 4°. Décision : tout
  réenregistrer dans un nouveau montage (caméra de dessus, caméra de côté, 3e au poignet ou vers la zone
  d'échange).

## 2026-10-16

### Modifié
- `so101 test-model` : SmolVLA tourne sans RTC (inférence synchrone). Avec RTC, le bras saccadait à chaque
  changement de paquet (horizon 10, et pire avec 30).

### Corrigé
- `so101 test-model` (menu 6 → 1) proposait par défaut `Wall-E-Romo/act_formes_v1`, qui n'existe pas :
  le modèle proposé est maintenant `Wall-E-Romo/smolvla_formes_v1`.

## 2026-10-14

### Modifié
- Choix de la cible automatique par **file d'attente** (rapport §5.3, éq. 6 ; stratégie §3) : ordre de
  départ (non conformes puis conformes, du plus proche au plus loin), appariement d'une image à l'autre
  (1 à 2 cm, même forme et couleur), nouvelles pièces en fin de file, pièce refusée remise en fin de file,
  signalée après trois refus. Le choix manuel ne sert qu'aux tests.
- Tableau blanc : nouveau tableau 9 « Notre démarche, de bout en bout » (voir, choisir, gommer sur les
  3 caméras OU donner la posture cible, saisir, vérifier, déposer), les deux chemins s'allumant tour à
  tour ; tableau de la gomme précisé (3 caméras, sans réentraîner). Emoji retiré du rapport technique.
- Le masquage et la posture cible se partagent les scènes (rapport §5.8, stratégie §3) : pièces séparées,
  même identiques, effacées **sur les 3 caméras**, sans réentraîner ; posture cible pour les pièces
  collées, empilées, ou identiques et proches. Le réentraînement de la v2 sert d'abord au nouveau montage
  et aux positions extrêmes. Le traducteur reste valable tant que la calibration du bras et la position
  du pied du bras sur le tapis ne changent pas.
- Tous les documents décrivent maintenant **la v2 seule** : rapport technique réécrit (politique
  conditionnée sur la posture cible donnée par le traducteur ; postures d'entraînement déduites du signal
  de la pince, comme le relabelling a posteriori ; distracteurs ajoutés ; vérification, « pas là » pour
  contrôler que l'image est utilisée, abstention ; nouvelles références : imitation conditionnée par un
  but, HER ; premier essai T8 comme motivation ; expériences E0 à E7), figure, stratégie, défi des
  3 singes (partie 2 : « lui montrer la position de son bras ») et tableau blanc (tableaux 5 à 8 :
  traducteur, posture cible, vérification, nombre de gestes).

### Décidé
- **Plan principal de la v2 : apprendre à SmolVLA à lire la cible** (idée d'Arnaud). Le traducteur
  convertit la position de la pièce (vision + ArUco) en posture de saisie cible, ajoutée à l'état du
  robot (6 + 4 valeurs, SmolVLA en accepte 32 et entraîne la couche qui les lit). Postures cibles
  d'entraînement tirées du signal de la pince ; scènes où la cible est indispensable (épisodes à
  plusieurs pièces, pièces collées dans les images) ; comparaison v2 avec et sans cible (E8). La sélection
  de 3-Monkeys reste pour le modèle v1 et comme garde-fou. Rapport §8, stratégie §6.

## 2026-10-13

### Ajouté
- `scripts/t8_propositions.py` (+ tests) : test T8, bras immobile. Prend la zone vide puis la scène avec
  les caméras, trouve les pièces, tire K propositions de SmolVLA depuis le repos et compte vers quelle
  pièce chacune progresse (traducteur `calibration/traducteur_cercle.json`, exporté par
  `scripts/traducteur_saisie.py --export`) ; recommence en effaçant chaque pièce. Modes sans caméra :
  `--test-enregistrement`, `--test-deux` (scène à 2 cercles fabriquée).
- Premier essai sur 3 scènes fabriquées : les 32 propositions vont toutes vers la même pièce (μ = 0),
  mais le premier paquet est un mouvement commun qui n'atteint encore aucune pièce : non concluant, à
  refaire sur le robot en mouvement (rapport §7).
- Plan de la v2 (`docs/seance-2026-10-19.md`) : tests de v1 d'abord, puis ArUco, puis ≈ 345 épisodes
  (60 par forme pour l'hexagone, l'étoile et le triangle, 25 positions extrêmes pour le cercle, 80 à
  plusieurs pièces, 60 non conformes), formes mélangées et micro-variations des caméras tous les 10
  épisodes ; trajets de dépose, calibration du traducteur, photos YOLO.
- `scripts/traducteur_saisie.py` (+ tests) : extrait de chaque démonstration la position de la pièce et la
  posture de saisie (instant où la pince se ferme sur la pièce, lu sur le moteur de la pince), puis teste
  le traducteur position → posture sur des positions jamais vues. Résultat : erreur sur la base de 1,7°
  pour le cercle (7,9° entre positions voisines) et 4,1° pour les trois autres formes (6,4°).

### Modifié
- **Montage de référence = celui du cercle.** Images de référence des caméras (`calibration/cameras/`)
  remplacées par `CERCLE_1`, épisode 0 (elles venaient de `TRIANGLE_1`). `v1.md` §8 : la vue globale du
  5 octobre est mal cadrée (zone coupée au bord, bras trop présent) ; le cercle est le meilleur jeu.
- Rapport technique et stratégie refondus après la discussion avec ChatGPT : le problème est posé comme
  une communication entre deux intelligences (vision et SmolVLA) ; quatre canaux (voir, choisir,
  accepter, corriger) ; sélection par la **progression** vers la cible plutôt que la posture en fin de
  paquet ; regroupement des propositions par destination ; règle d'**abstention** ; masquage progressif
  et cohérence entre versions de l'image ; contrôle de sécurité sur la scène réelle ; contrôle en boucle
  fermée par stéréovision (caméras gauche et droite, pour la hauteur) ; correction bornée ; traducteur
  validé hors ligne (section 6.3) ; cartes de préférences et de compétences ; SmolVLA démarre toujours
  du repos. Figure et numéros d'équations mis à jour.
- Séance du 19 octobre : plusieurs pièces ramenées à 40 épisodes au total (pièces collées et empilées,
  le masquage gère les séparées), non conformes à 40 ; table vide prise par les caméras ; test T8 (32 propositions face à 2 pièces, sans faire bouger le bras) et carte de
  réussite par position.

## 2026-10-12

### Documentation refaite
- `docs/tableau/tableau-3-singes.html` : tableau blanc animé (three.js), 8 tableaux qui vulgarisent les formules
  du rapport (pile ou face, pixels → cm, conformité, gomme, propositions, carte de saisie, score et « pas
  là », nombre d'essais interactif).
- Problème reformulé partout : « comment le bras va-t-il chercher la pièce choisie quand il y en a
  plusieurs ? » ; les pièces identiques n'en sont que le cas le plus difficile.
- `strategie.md` (document du professeur) alignée sur le rapport : quatre idées sourcées (masquage,
  sélection, point cible, contraste), ce qui est à nous (la carte de saisie), masquage en premier.
- Rapport technique : positionnement revu après recherche. Le contraste avec un objet effacé existe déjà
  sans entraînement (PCD, ICLR 2026) et le guidage vers un point issu de la perception aussi (OmniGuide,
  2026) ; ajout de TACO, Guided Action Flow et DynaGuide. Notre apport est l'assemblage pour une instance
  parmi des objets identiques et la carte de saisie apprise. Le masquage est intégré en premier mécanisme
  (pièces séparées), la sélection et le contraste prennent le relais pour les pièces collées ou empilées ;
  expérience E7 ajoutée. Formules du texte écrites en caractères simples, tirets longs retirés des docs.
- **3-Monkeys** (nom de travail) : le problème et notre méthode racontés avec trois singes qui n'ont
  chacun qu'un talent (🙈 la vision voit, 🙊 l'orchestrateur décide, 🙉 le bras obéit). Ajoutés à
  `strategie.md` ; `rapport-technique.md` réécrit comme un article scientifique, sans emoji ni schéma
  Mermaid : résumé, introduction, borne $1/n$ sans canal de désignation (proposition 1), travaux connexes
  rédigés (ITPS, V-GPS, TAG, masquage, RTC) et rapportés à notre cas, méthode en 19 équations reliées
  par une règle de décision complète, figure du flux (`docs/figures/3-monkeys-flux.svg`), algorithme,
  analyse du nombre de propositions et du coût ($T(B) pprox 800 + 40B$ ms), protocole, limites ; nouveau `defi-3-singes.md` (défi grand public, indices,
  solutions et leur équivalent dans le projet).
- Le dossier `docs/` ne garde que 5 documents : `v1.md` (tout ce qui est fait jusqu'au premier modèle),
  `entrainement-runpod.md` (procédure et erreurs à ne pas refaire), `strategie.md` (simple, schémas
  Mermaid), `rapport-technique.md` (sélection guidée V-GPS / ITPS, contraste inspiré de TAG, protocole,
  sources arXiv) et `seance-2026-10-19.md` (tests de v1 et décisions).
- Anciens documents retirés (feuilles de route, checklist, architecture, guides, journal de Tim) :
  récupérables avec `git checkout docs-v1 -- docs/`. README, AGENTS.md et les renvois du code mis à jour.
- `calibration/aruco/` : planche de 4 marqueurs ArUco (`DICT_4X4_50`, 40 mm) à imprimer à 100 %.
- Mesures ajoutées à `v1.md` : positions des pièces dans les 390 épisodes (9 points serrés, coins non
  couverts) et caméras du cercle différentes de celles des 3 autres formes.

### Ajouté
- Enregistrements « poubelle » : un nom contenant `POUBELLE` (ou `TRASH`) et la forme reçoit la consigne
  « Pick the defective <forme> and place it in the trash », à l'enregistrement et à la préparation.

- `scripts/bench_smolvla.py` : mesure le temps de calcul d'un paquet de gestes SmolVLA (1 proposition,
  8 propositions, contraste), sans le bras. Sur RTX 4060 portable (8 Go) : 1 proposition 828 ms,
  lot de 2 908 ms, lot de 8 ~1 090 ms, lot de 16 1 446 ms, 1,6 Go de mémoire graphique au maximum
  (un paquet couvre 1,67 s de geste). Sur processeur : ~47 s, inutilisable.

### Corrigé
- Envoi sur Hugging Face : coller l'adresse de l'organisation (`https://huggingface.co/Wall-E-Romo`) au
  lieu d'appuyer sur Entrée faisait planter le programme ; l'adresse ou le seul nom d'organisation sont
  maintenant compris.

### Modifié
- Préparation des données : une forme connue reçoit toujours sa consigne avec la couleur (cercle :
  « Pick the orange circle and place it in the exchange zone »), même si la consigne tapée à
  l'enregistrement diffère (`CERCLE_1` : sans couleur, « exchangezone »).
- Recalage des caméras plus souple : « ok » jusqu'à 15 px / 2° / 3 %, « proche » jusqu'à 30 px / 5° / 5 %
  (avant : 5 px / 0,5°, impossible à atteindre à la main). Reste dans ce que l'augmentation absorbe.
- Recalage une vue à la fois (une seule caméra ouverte) : `gauche` et `droite` restaient noires quand
  les 3 étaient ouvertes ensemble. Entrée = valider la vue à l'œil, `n` = passer, bilan à la fin.
- Calendrier : le week-end d'entraînement n'a pas eu lieu ; tout glisse d'environ 3 jours.

### Ajouté
- `docs/architecture.md` : schémas Mermaid (les blocs, le trajet d'une pièce, la boucle de
  l'orchestrateur, de la donnée au modèle, et comment désigner la pièce à prendre).
- `docs/roadmap-vision-tri.md` : nouvelle feuille de route pour la vision, les pièces non conformes, la
  poubelle et les coordonnées (homographie, option A, YOLO, règles de taille et de couleur, niveaux de
  difficulté, plan et risques).

### Décidé (avec le professeur)
- **SmolVLA** remplace pi0.5 comme modèle principal : les deux PC ont 8 Go de mémoire graphique.
- Orchestrateur Python entre YOLO, SmolVLA, le bras et le P-Robo ; consigne écrite par un gabarit fixe.
- Défauts : plus grand, plus petit, autre couleur → taille et teinte mesurées, YOLO pour la forme.
- Poubelle par geste appris pour les 4 formes ; scènes à plusieurs pièces et superposées.
- Entraîner `formes_v1` maintenant, enregistrer poubelle et plusieurs pièces pendant ce temps, puis
  `formes_v2`.
- **Option A** pour désigner la pièce à prendre : l'orchestrateur donne au modèle sa position (x, y) en
  cm ; positions d'entraînement calculées automatiquement (première image vs table vide).
- Premier essai OpenCV sur une photo du labo : les 4 couleurs et les positions sont trouvées sans
  entraînement ; la forme et les pièces collées demandent YOLO.

### Modifié (documentation)
- `docs/roadmap-entrainement.md` : le PC de Tim a **8 Go** de mémoire graphique (et non 12) ; résultats
  mesurés de l'entraînement SmolVLA (§7.1) ; restes de pi0.5 corrigés (calendrier, §9.7, §11.3, risques) ;
  téléchargement du modèle ≈ 0,9 Go. `docs/checklist.md` : sections 3 et 5 cochées.
- `docs/journal-tim-smolvla.md` : journal de la séance (mesures, décisions, coûts, prochaines étapes).

### Hors dépôt
- Cercle orange enregistré : `CERCLE_1`, 92 épisodes, sauvegardé sur Hugging Face. Les 4 formes conformes sont prêtes
  (390 épisodes).
- Ancien dataset `so101_hexagone` supprimé de Hugging Face.
- SmolVLA entraîné sur `formes_v1` (Runpod, 7 100 étapes, lots de 64, vision gelée) :
  `smolvla_formes_v1` et sauvegardes `_step1420` à `_step7100`, privés.
- ⚠ Le cercle a été enregistré avec la caméra `globale` placée ailleurs (vue de haut, autre boîte) et
  `gauche` / `droite` légèrement décalées : biais possible forme ↔ vue, à mesurer au test.
- `formes_v1` préparé (352 / 38 épisodes, 4 consignes) et envoyé : `so101_formes_v1_train`, `so101_formes_v1_test` (privés, vérifiés) ; copies locales préparées à la corbeille.
- Décision : pas de jeu « vers la poubelle » avant d'avoir testé le geste de base (§18).
- **PC de Tim installé** (`scripts/setup.ps1`, « CUDA : True », calibrations des bras copiées, connexion
  Hugging Face avec son propre jeton). Sa carte est une **RTX 4070 Laptop de 8 Go** (la roadmap disait 12 Go).
- **SmolVLA entraîné sur `formes_v1`** (compte Runpod de Tim, H100 PCIe) : 7 100 étapes, ≈ 2 h 25, `loss`
  ≈ 0,12, `eval_loss` 0,27 → ~0,21 à 0,23 (plateau). Modèle `Wall-E-Romo/smolvla_formes_v1` et sauvegardes
  `_step1420`, `2840`, `4260`, `5680`, `7100` sur Hugging Face (privés, relus ; le modèle final est
  identique à `step7100`). Coût ≈ 9,76 $, dont ≈ 1,7 $ de pod laissé allumé après la fin. Carte bancaire
  retirée de Runpod. Détail : `docs/roadmap-entrainement.md` §7.1 et `docs/journal-tim-smolvla.md`.
  **Pas encore testé sur le bras.**

## 2026-10-06

### Ajouté
- `AGENTS.md`, règles communes à nos agents IA (vérifier le dépôt distant avant de modifier, tests verts,
  push seulement avec accord), et `CLAUDE.md` qui l'importe pour Claude Code.
- `docs/checklist.md` : la méthode en cases à cocher.
- `CHANGELOG.md` (ce fichier).
- Feuille de route complète (`docs/roadmap-entrainement.md`) : pour chaque étape, les pistes envisagées et
  pourquoi elles n'ont pas été retenues ; MLOps et régularisation ; réponses sur les coordonnées et sur une
  main devant les caméras.

### Modifié
- Commandes d'entraînement :
  - les modèles partent dans des dépôts **privés** (`--policy.private=true`) ;
  - le script Runpod envoie chaque sauvegarde sur Hugging Face pendant l'entraînement ;
  - 5 sauvegardes, la dernière sur la dernière étape.
- Bilan des essais : intervalle de Wilson affiché à côté du bootstrap (le bootstrap donnait « 100-100 % »
  à 10/10).
- Préparation des données : propose la consigne tapée à l'enregistrement quand elle est en anglais.
- Calendrier : cercle et PC de Tim le vendredi 9 octobre ; entraînement le week-end ; démo le lundi
  12 octobre.

### Hors dépôt
- Licence PaliGemma acceptée (compte d'Arnaud) : le tokenizer de pi0.5 se télécharge.
- Code sur GitHub, dépôt privé `arnvudl/wall-e`.
- Enregistrements `HEX_1`, `STAR_2`, `TRIANGLE_1` sauvegardés sur Hugging Face (privés, vérifiés fichier
  par fichier).
- Répétition de la préparation sur ces trois jeux : 6 minutes, toutes les vérifications passent. Les jeux
  d'essai ont ensuite été mis à la corbeille.

## 2026-10-05

### Ajouté
- Caméras : reconnaissance automatique des vues (menu 3 → 1) et recalage sur des images de référence
  (menu 3 → 2).
- Préparation des données (menu 7 → 2) et commandes d'entraînement Runpod / école (menu 7 → 4).
- Test des modèles sur le bras : essais notés, correction au leader (DAgger), bilan avec intervalle de
  confiance (menu 6).
- Calibrations des bras versionnées et `so101 calibrations` ; installation d'un nouveau PC (menu 1,
  `scripts/setup.ps1` avec PyTorch CUDA).

### Modifié
- Caméras renommées `globale`, `gauche`, `droite`.
- Enregistrement :
  - encodage H.264 rapide pendant l'épisode (sauvegarde en 0,1 s au lieu de ~15 s) ;
  - numéro d'épisode affiché ;
  - noms nettoyés ;
  - Rerun optionnel.
- Garde-fou : 20 ticks de mouvement suffisent ; règle adaptée près des butées.
- Menu réorganisé pour tout PC : Préparer / Utiliser / Données et modèles / Avancé.

### Hors dépôt
- Enregistrements avec la nouvelle cellule (tapis verts, 3 caméras) : `HEX_1` (103 épisodes), `STAR_2`
  (100), `TRIANGLE_1` (95).

## 2026-10-01

### Modifié
- Guide du serveur GPU : commande validée par M. Baltus (`--policy.repo_id`, `--policy.push_to_hub=true`).

### Hors dépôt
- ACT entraîné par M. Baltus sur l'ancien jeu `so101_hexagone` → `act_hexagone`. Obsolète depuis le
  changement de cellule.

## 2026-09-30

### Ajouté
- Guide d'entraînement pour le serveur GPU de l'école.

### Modifié
- Menu simplifié : anciens écrans retirés, entrée de relecture ajoutée.

## 2026-09-28

### Ajouté
- Session d'enregistrement simple : 1 = enregistrer, 2 = stopper, 3 = quitter.
- Envoi d'un enregistrement sur Hugging Face, avec vérification de chaque fichier.

### Modifié
- Webcams ouvertes en DirectShow + MJPG : détection en ~7 s au lieu de plusieurs minutes.
- Rerun : images compressées, vue des caméras entre les épisodes.
- Garde-fou : accepte une articulation en retard sous la charge.
- Connexion aux moteurs : 3 tentatives automatiques.
- Fenêtres photo et annotation : fermeture par Échap ou la croix.

### Hors dépôt
- 70 épisodes de l'hexagone avec l'ancienne cellule (table blanche) → `so101_hexagone`.

## 2026-09-26

### Ajouté
- Menu interactif (`so101` sans argument) avec aide.
- Mode photo (3 vues, pièce seule ou scène), annotation pour YOLO, session pick and place guidée.
- Guide de l'étape 1 (enregistrement des démonstrations).

## 2026-09-25

### Ajouté
- Diagnostic de la chaîne de moteurs et configuration des IDs (`so101 motors`).
- Reconnaissance des bras par le numéro de série USB.

### Modifié
- LeRobot installé depuis PyPI (0.6.1) au lieu de GitHub.
- Garde-fou plus doux : approche progressive, petit mouvement par défaut, coupure du couple tolérante en
  cas de surcharge.

## 2026-09-22

### Ajouté
- Programme `so101` : garde-fou (`check`), calibration, téléopération, contrôle clavier ; détection des
  ports, installation guidée, confirmation de sécurité.
