# Feuille de route — de la démonstration au modèle qui trie seul

Pôle IA · Projet Robotique & IA (HELMo, G. Baltus) · état au **12 octobre 2026**

Ce document rassemble tout ce qui a été décidé, vérifié et mesuré pour entraîner le bras SO-101.
Il couvre :
- comment le modèle apprend ;
- quels modèles existent et lequel choisir ;
- combien ça coûte ;
- comment éviter le sur-apprentissage ;
- comment tester ;
- ce qui reste à faire.

**Chaque partie se termine par les pistes envisagées**, avec la raison pour laquelle elles n'ont
pas été retenues ou pas encore faites. Le document sert de base pour expliquer la feuille de route
à Tim et au professeur.

Fiabilité des affirmations :
- ✅ **vérifié** : testé sur nos données, notre PC ou la version installée de LeRobot (0.6.1) ;
- 📖 **documenté** : vient de la documentation officielle ou d'un retour publié (sources au §23) ;
- ⚠ **estimation** : ordre de grandeur, à confirmer par une mesure.

Statut des pistes : ✅ retenue · 🔁 remplacée par mieux · ⏸ plus tard ou si besoin · ❌ écartée.

**Pour suivre la méthode au jour le jour : [checklist.md](checklist.md).** Schémas de l'architecture :
[architecture.md](architecture.md). Vision, pièces non conformes, poubelle et coordonnées :
[roadmap-vision-tri.md](roadmap-vision-tri.md).

---

## Sommaire

0. [En bref](#0-en-bref)
1. [Le projet en une page](#1-le-projet-en-une-page)
2. [Où on en est](#2-où-on-en-est)
3. [Calendrier et rôles](#3-calendrier-et-rôles)
4. [L'architecture visée](#4-larchitecture-visée)
5. [Comment le modèle apprend](#5-comment-le-modèle-apprend)
6. [Les modèles étudiés](#6-les-modèles-étudiés)
7. [Le choix pour ce week-end](#7-le-choix-pour-ce-week-end)
8. [Préparer les données](#8-préparer-les-données)
9. [Entraîner (Runpod ou serveur de l'école)](#9-entraîner-runpod-ou-serveur-de-lécole)
10. [Garde-fous MLOps contre le sur- et le sous-apprentissage](#10-garde-fous-mlops-contre-le-sur--et-le-sous-apprentissage)
11. [Tester le modèle sur le bras](#11-tester-le-modèle-sur-le-bras)
12. [Améliorer le modèle après les premiers tests](#12-améliorer-le-modèle-après-les-premiers-tests)
13. [Les caméras : les remettre exactement en place](#13-les-caméras--les-remettre-exactement-en-place)
14. [Installer le PC de Tim (ou tout nouveau PC)](#14-installer-le-pc-de-tim-ou-tout-nouveau-pc)
15. [Enregistrer la dernière forme (vendredi)](#15-enregistrer-la-dernière-forme-vendredi)
16. [Vision YOLO et plusieurs pièces à la fois](#16-vision-yolo-et-plusieurs-pièces-à-la-fois)
17. [Couche géométrique : poser précisément et donner les coordonnées](#17-couche-géométrique--poser-précisément-et-donner-les-coordonnées)
18. [Pièces non conformes](#18-pièces-non-conformes)
19. [Ce qu'on a appris en route](#19-ce-quon-a-appris-en-route)
20. [Risques et questions ouvertes](#20-risques-et-questions-ouvertes)
21. [Le programme et son menu](#21-le-programme-et-son-menu)
22. [Glossaire](#22-glossaire)
23. [Sources](#23-sources)

---

## 0. En bref

> ### Décisions du lundi 12 octobre (avec le professeur)
>
> - **Modèle principal : SmolVLA** (et non plus pi0.5). Les deux PC ont **8 Go** de mémoire graphique
>   (Tim : 8 Go, et non 12 ; 32 Go de mémoire vive, qui ne servent pas pour un modèle en direct).
>   pi0.5 pèse ~7,2 Go rien qu'en poids ✅ calculé : il ne tient pas. SmolVLA (~450 M) tient et lit
>   aussi une consigne. **ACT** reste la base de comparaison.
> - **La consigne n'est pas tapée par un humain :** l'orchestrateur l'écrit à partir de ce que voit
>   YOLO, avec un gabarit fixe (« Pick the orange circle and place it in the exchange zone » / « … in
>   the trash »). « take » au lieu de « pick » n'arrive donc jamais (§4).
> - **Orchestrateur :** un programme Python fait le lien entre YOLO, SmolVLA, le bras et le P-Robo
>   ([architecture.md](architecture.md)).
> - **Défauts définis par le professeur :** pièce **plus grande, plus petite ou d'une autre couleur**.
>   YOLO reconnaît la forme ; la taille (cm², quadrillage) et la teinte se **mesurent** (§18).
> - **Poubelle par geste appris, pour les 4 formes** (~25 à 30 épisodes par forme) : chaque forme doit
>   apparaître avec les deux destinations, sinon le modèle n'apprend pas à lire la consigne (§18).
> - **Plus la situation est complexe, plus il y a de points :** pièces séparées → plusieurs pièces dans
>   l'alimentation → pièces superposées (§16.4).
> - **Ordre :** entraîner tout de suite SmolVLA sur les 4 formes conformes (`formes_v1`) ; **pendant**
>   l'entraînement, enregistrer la poubelle et les scènes à plusieurs pièces ; puis `formes_v2` (tout) et
>   réentraîner. Le jeu de test des 4 formes reste le même, donc v1 et v2 se comparent.
> - **Traçabilité des données :** Hugging Face (chaque jeu est un dépôt versionné) ; DVC écarté (§10.8).
> - **Quelle pièce prendre quand il y en a plusieurs (question du professeur) : option A.** L'orchestrateur
>   donne au modèle la **position (x, y) en cm** de la pièce choisie. Les positions se mesurent avec
>   OpenCV (homographie sur le quadrillage) et se calculent toutes seules pour nos enregistrements.
>   Détail : [roadmap-vision-tri.md](roadmap-vision-tri.md).

- **Données :** 390 démonstrations avec la nouvelle cellule (tapis verts, 3 caméras) : hexagone 103,
  étoile 100, triangle 95, cercle orange 92 (enregistré le 12 octobre). Préparées en `formes_v1` :
  352 pour l'entraînement, 38 pour le test.
- **Méthode :** apprentissage par **imitation** (recommandé par l'énoncé). Le modèle apprend à reproduire
  nos gestes à partir des 3 images et des positions des moteurs.
- **Les modèles :**
  - **principal : SmolVLA** (Hugging Face, 2025, 450 millions de paramètres). Il comprend une consigne
    (« pick the green star… ») et tient dans 8 Go (décision du 12 octobre).
  - ~~pi0.5~~ (3,6 milliards) : écarté le 12 octobre, trop gros pour nos cartes de 8 Go.
  - **base de comparaison : ACT**, entraîné gratuitement sur le serveur de l'école.
- **Coût ⚠ :** SmolVLA ≈ 2 à 4 $ sur une L40S Runpod, pour un crédit de 7,51 $ (§7).
- **Résultats :** tout part sur **Hugging Face, en privé**, y compris chaque sauvegarde pendant
  l'entraînement. Rien à rapatrier sur un PC, et le pod est supprimé à la fin (§9.5).
- **Garde-fous (§10) :**
  - 10 % des épisodes pour la validation, 1 épisode sur 10 pour le test final ;
  - régularisation : augmentation d'images, vision gelée, entraînement court ;
  - courbes suivies pendant l'entraînement ;
  - essais notés sur le bras, avec un intervalle de confiance.

**Actions :**
1. ✅ **Licence de `google/paligemma-3b-pt-224` acceptée** (6 octobre) : le tokenizer de pi0.5 se
   télécharge avec le compte d'Arnaud ✅. Tim doit l'accepter aussi avec son compte, ou se connecter avec
   un jeton d'un compte qui l'a acceptée (§9.2).
2. **Vendredi 9 octobre :** enregistrer le cercle (menu 5, nom `CERCLE_1`) et installer le PC de Tim (menu 1).
3. ✅ **Dépôt GitHub privé** : <https://github.com/arnvudl/wall-e>. Reste à y inviter Tim (§14.4).

---

## 1. Le projet en une page

**Ce que l'énoncé demande au pôle IA** (cellule de conditionnement) :
1. **Détecter et classer** chaque pièce (étoile, cercle, triangle, hexagone) et dire si elle est
   **conforme ou défectueuse** (couleur anormale, déformation).
2. **Déposer les pièces conformes** dans la zone d'échange, **de manière organisée**, avec le SO-101.
3. **Informer le P-Robo** (bras Stäubli) de la disponibilité et de la position des pièces, par un protocole
   **TCP/IP de type « handshake »**. Les deux robots ne doivent jamais travailler en même temps dans la zone
   d'échange.
4. **Jeter les pièces non conformes** dans une zone poubelle.

**Contraintes :**
- les pièces arrivent à **des positions aléatoires**. L'énoncé général parle même de pièces « en vrac,
  entassées » (§20) ;
- l'imitation est recommandée, mais toute technique est permise ;
- le matériel : SO-101 leader + follower, 3 webcams Logitech C310, 2 statifs, le serveur GPU de l'HELMo.

**Livrables :**
- le code et les modèles sur Git ;
- une documentation technique (structure, processus, choix justifiés) ;
- un manuel d'intégration (mise en service, maintenance) ;
- un document de protocole TCP/IP validé par les deux pôles.

**Ce que l'énoncé recommande, et qu'on suit ici :**
- comparer plusieurs approches ;
- des jalons vérifiables ;
- une première chaîne simple de bout en bout ;
- des mesures chiffrées ;
- garder la trace des essais ratés. C'est le rôle des tableaux « pistes envisagées ».

---

## 2. Où on en est

### 2.1 Le matériel et la cellule

| Élément | État |
|---|---|
| Bras follower + leader | calibrés le **25/09/2026** (`mon_bras_follower`, `mon_bras_leader`), fichiers versionnés dans `calibration/` |
| Adaptateurs USB des bras | reconnus par leur **numéro de série**, identique sur tous les PC (`calibration/known_ports.json`) |
| Cellule v2 | 2 tapis de découpe verts mats (quadrillage jaune gradué en cm, rapporteurs imprimés), zones délimitées au marqueur noir et au scotch blanc, une boîte en carton comme poubelle |
| Caméras | 3 Logitech C310 : **`globale`** (au-dessus), **`gauche`**, **`droite`** (en diagonale). Image de référence de chacune dans `calibration/cameras/` |
| Maquette 3D de la cellule | page privée claude.ai, utilisée pour choisir l'emplacement des caméras. À partager si besoin |
| PC d'Arnaud | RTX 4060 portable (8 Go). PyTorch y est installé en version **processeur** |
| PC de Tim | ASUS ROG Zephyrus G16, **RTX 4070 Laptop : 8 Go de mémoire graphique** ✅ mesuré le 12 octobre (et non 12 Go : la 4070 portable n'est pas la 4070 de bureau), 31,4 Go de mémoire vive, Core Ultra 7 155H. PyTorch 2.11.0 + CUDA 12.8 installé (« CUDA : True ») |

### 2.2 Les enregistrements

✅ Vérifiés fichier par fichier : index des épisodes, positions des moteurs, 3 vidéos, statistiques.

| Jeu (local) | Épisodes | Images | Durée | Vidéo | Remarque |
|---|---:|---:|---:|---|---|
| `so101_HEX_1` | 103 | 38 628 | 21 min 28 s | AV1 | caméra gauche décalée d'environ 10 px par rapport aux autres jeux (§13.4) |
| `so101_STAR_2` | 100 | 23 547 | 13 min 05 s | H.264 | — |
| `so101_TRIANGLE_1` | 95 | 24 988 | 13 min 53 s | H.264 | sert de référence pour les caméras |
| `so101_CERCLE_1` | ~100 | — | — | — | **vendredi** |

- **Emplacement :** `C:\Users\arnau\.cache\huggingface\lerobot\helmo-ia\`, sur le PC d'Arnaud.
- **Sauvegarde ✅ :** les trois enregistrements bruts sont sur Hugging Face, en privé :
  `Wall-E-Romo/so101_hex_1`, `so101_star_2`, `so101_triangle_1`. Envoyés et vérifiés fichier par fichier
  le 6 octobre.
  - La visionneuse en ligne n'existe pas pour les jeux privés d'un compte gratuit.
  - Pour relire un épisode : menu 7 → 1.
- **Couverture :** les pièces ont été posées sur **9 cases** de la zone d'alimentation, soit environ
  10 épisodes par case et par forme. C'est le schéma conseillé par la doc de SmolVLA 📖 : plusieurs
  répétitions par variation. Chez eux, 25 épisodes ne suffisaient pas, 50 oui.
- **⚠ Consigne erronée dans les trois enregistrements :** ils portent « Prendre le triangle et le poser
  dans la zone d'échange », la valeur par défaut de l'ancien menu.
  - **Pas corrigée dans les originaux, exprès :** on ne modifie jamais un enregistrement.
  - **Corrigée à la préparation** (§8), sur une copie : chaque forme reçoit sa consigne anglaise ✅
    (vérifié sur nos trois jeux).
  - **Pour ACT, sans effet :** il ne lit pas la consigne.
  - **Le cercle sera juste dès l'enregistrement :** le menu 5 demande maintenant la consigne.
- **Mis à la corbeille :** `STAR_1` (12 épisodes en AV1, doublon de `STAR_2`), deux dossiers vides
  (`HEX_YELLOW_1`, `HEX_YELLOW_10`) et les jeux d'essai.

### 2.3 L'ancien essai (table blanche)

- **`Wall-E-Romo/so101_hexagone`** (privé) : 70 épisodes de l'**ancienne** installation (table blanche,
  caméras `trepied`/`statif`/`boite`).
- **`Wall-E-Romo/act_hexagone`** : l'ACT entraîné dessus par M. Baltus (100 000 étapes).
  - ⚠ Ce dépôt est **public**, parce que LeRobot crée le dépôt en public si on ne précise rien. Les
    commandes générées ajoutent maintenant `--policy.private=true` (§9.1).
  - Pour le passer en privé : Settings → Make private.
- **Ce modèle ne peut plus servir :** le décor et les caméras ont changé. Un modèle par imitation n'est
  valable que pour la scène qu'il a vue.
- **Ce qu'il a apporté :** il a validé toute la chaîne (enregistrement → Hugging Face → GPU de l'école →
  modèle) et donné les premiers temps.

### 2.4 Le programme `so101`

Le menu (§21) couvre :
- l'installation d'un PC ;
- le garde-fou moteurs ;
- les caméras : reconnaissance automatique et recalage ;
- la téléopération et l'enregistrement ;
- la préparation des données et les commandes d'entraînement ;
- le test des modèles, avec notation ;
- les photos pour YOLO.

**158 tests automatiques** passent. Les parties qui touchent le bras, les caméras et le réseau sont
testées sur le matériel au fur et à mesure.

---

## 3. Calendrier et rôles

> **Mise à jour du lundi 12 octobre :** le cercle orange est enregistré aujourd'hui (`CERCLE_1`,
> 92 épisodes) ; le week-end d'entraînement n'a pas eu lieu, faute de temps. Les 4 formes conformes sont
> donc prêtes, et tout le plan ci-dessous glisse d'environ 3 jours : préparation et envoi, puis **SmolVLA**
> (qui remplace pi0.5, §0) sur Runpod et ACT au serveur de l'école, puis les tests sur le bras.
> **Le soir du 12 octobre, SmolVLA est entraîné** (§7) ; ACT et les tests sur le bras restent à faire. Pas de jeu « vers la poubelle » pour
> l'instant (§18).

| Quand | Arnaud | Tim |
|---|---|---|
| **Aujourd'hui / demain** | ✅ licence PaliGemma acceptée ; ✅ dépôt GitHub créé ; y inviter Tim | lire ce document ; créer son compte Hugging Face et accepter lui aussi la licence PaliGemma ; accepter l'invitation GitHub |
| **Vendredi 9 oct. (labo)** | enregistrer le **cercle** (~100 épisodes, menu 5) ; préparer les données (menu 7 → 2) ; les envoyer sur Hugging Face (menu 7 → 3) | installer son PC (`scripts/setup.ps1`, puis menu 1) ; brancher les bras ; **test moteurs + garde-fou** (menu 2) ; téléopération (menu 4). **Sans recalibrer.** |
| **Week-end (10–11 oct.)** | lancer pi0.5 sur Runpod (§9) ; les sauvegardes partent seules sur Hugging Face ; supprimer le pod à la fin ; envoyer la commande ACT à M. Baltus | télécharger le modèle chez soi dès qu'il est en ligne (§11.3) |
| **Lundi 12 oct. (labo)** | recaler les caméras (menu 3 → 2) ; essais ACT ou SmolVLA | essais **pi0.5** sur la 4070 (menu 6 → 1), notés |
| **Lundi 12 oct. (professeur)** | présenter l'architecture, les données, les garde-fous, le protocole de test et les premiers taux de réussite avec leur intervalle | |

**Jalon de lundi :** un modèle entraîné prend une pièce seule dans la zone d'alimentation et la pose dans
la zone d'échange. On le mesure sur 10 essais par forme.

---

## 4. L'architecture visée

```
                caméra globale ─────────┐
                                        ▼
                 ┌────────────── VISION (YOLO) ──────────────┐
                 │ toutes les pièces : forme, position (cm),  │
                 │ conforme / défaut, confiance               │
                 └──────────────┬─────────────────────────────┘
                                │ choisit la pièce suivante
                 conforme ──────┴────── non conforme
                    │                          │
                    ▼                          ▼
   ┌──── GESTE APPRIS (pi0.5 / SmolVLA / ACT) ────┐
   │ voit les 3 caméras, lit la consigne,         │
   │ va chercher la pièce et la saisit            │
   └──────────────────┬───────────────────────────┘
                      │ pince fermée sur la pièce
                      ▼
   ┌──── MOUVEMENT CALCULÉ (géométrie du bras) ───┐
   │ dépose à un emplacement précis :             │
   │ case de la zone d'échange, ou poubelle       │
   └──────────────────┬───────────────────────────┘
                      ▼
   coordonnées exactes + type de pièce ──► P-Robo (TCP/IP, handshake)
```

- **L'orchestrateur** (programme Python, pas un modèle) fait parler les blocs : il reçoit la liste des
  pièces, choisit, **écrit la consigne** avec un gabarit fixe, lance le geste, vérifie, prévient le
  P-Robo. Schémas : [architecture.md](architecture.md).
- **YOLO** décide **quoi** prendre : quelle pièce ; la taille et la teinte, mesurées, disent si elle est
  conforme.
- **Le modèle appris** décide **comment** aller la saisir. Il **voit** les 3 caméras en permanence.
- **Le mouvement calculé** garantit une dépose **organisée** (demandée par l'énoncé) et des
  **coordonnées exactes** pour le Stäubli.

**L'ordre de construction :**
- **V1 (ce week-end) :** le geste appris, une pièce à la fois.
- **V2 :** YOLO, plusieurs pièces, défauts.
- **V3 :** la couche calculée et le protocole avec le P-Robo.

**Pistes envisagées**

| Piste | Statut | Pourquoi |
|---|---|---|
| Un seul modèle appris qui fait tout (voir, juger, trier) | ❌ | Nos démonstrations ne contiennent que des pièces conformes : il devrait reconnaître des défauts sans jamais en avoir vu, et on ne pourrait pas vérifier pourquoi il se trompe. On sépare : la vision juge, le geste exécute. |
| Deux gestes appris (« vers l'échange », « vers la poubelle ») | 🔁 | Remplacés par une dépose calculée. La saisie est le même geste, seule la destination change, donc pas de nouvel enregistrement. |
| Tout calculé, sans apprentissage (YOLO + géométrie + geste programmé) | ⏸ | Fiable pour des pièces à plat, mais l'énoncé recommande l'imitation. On en garde la partie dépose ; la version « tout calculé » servira de point de comparaison dans le rapport. |
| Piloter le bras à la manette ou au clavier (cinématique inverse) au lieu du leader | ❌ | La bibliothèque `placo` n'existe pas sous Windows, le fichier 3D du bras est sur GitHub (bloqué au labo), et les démonstrations à la manette sont de moins bonne qualité qu'au leader. |

---

## 5. Comment le modèle apprend

### 5.1 Apprendre en imitant

Un **épisode** est un geste complet : départ au repos, saisie, dépose, retour. Environ 30 fois par
seconde, l'enregistrement garde :
- les **3 images** (`globale`, `gauche`, `droite`) ;
- l'**état** du bras : les angles des 6 moteurs du follower ;
- l'**action** : les angles du leader, c'est-à-dire ce que l'opérateur demande.

Le modèle apprend une seule fonction : **« avec ces images et le bras dans cet état, quels sont les
prochains mouvements ? »**.
- **Pas de coordonnées ni de calcul 3D :** tout est appris à partir des pixels. La scène (décor, caméras,
  éclairage) doit donc rester **la même** entre l'enregistrement et l'utilisation.
- **Pas de récompense :** le modèle imite, il n'est ni « félicité » ni « puni ». Pour l'améliorer, on lui
  **montre** comment corriger (§12).

### 5.2 Des paquets d'actions

Les modèles modernes prédisent un **paquet d'actions** plutôt qu'un seul mouvement : 100 pour ACT, 50 pour
pi0.5 et SmolVLA, soit 1,7 à 3,3 s à 30 Hz. Le geste est plus fluide et plus cohérent.
- **ACT** prédit le paquet d'un coup.
- **pi0.5 et SmolVLA** le construisent par « débruitage » (*flow matching*) : ils partent d'un bruit et
  l'affinent en quelques étapes. Ce calcul prend du temps.
- **Real-Time Chunking (RTC)** : LeRobot calcule le paquet suivant pendant que le précédent s'exécute.
  Le bras ne s'arrête plus entre deux paquets.

### 5.3 Les modèles « vision-langage-action » (VLA)

SmolVLA et pi0.5 combinent trois parties :
1. une **partie vision**, déjà entraînée sur des millions d'images ;
2. une **partie langage**, qui lit la consigne ;
3. un **expert d'action**, la partie qui produit les mouvements.

Ils sont **pré-entraînés** sur des milliers d'heures de robots, y compris des bras SO-100/101 pour
SmolVLA. Ils savent déjà « en gros » manipuler, et on les **affine** sur nos ~400 épisodes.
- **Jamais prêts à l'emploi :** un modèle de base, ou affiné par quelqu'un d'autre sur son SO-101, ne
  connaît ni nos caméras, ni nos zones, ni nos pièces.
- **L'apport de la consigne :** **un seul modèle** pour toutes les formes. ACT n'a pas de consigne : il
  prend la pièce qui est là.

### 5.4 Ce qu'on entraîne : tout, l'expert seul, ou LoRA

| Option | Ce qui change | Avantages | Inconvénients |
|---|---|---|---|
| **Expert seul, vision gelée** (`train_expert_only`, `freeze_vision_encoder`) | seul l'expert d'action (~300 M sur 3,6 Md) apprend | moins de mémoire, plus rapide, moins de risque d'apprendre par cœur | la vision ne s'adapte pas à notre décor : « at some cost in success rate », dit la doc de pi0.5 📖 |
| **LoRA** | petites matrices ajoutées dans certaines couches, seules entraînées | encore moins de mémoire, modèle léger à partager, effet régularisant | réglages en plus (rang, taux d'apprentissage ×10) |
| **Tout le modèle** | toutes les couches apprennent | meilleur potentiel | 24 à 40 Go+ de mémoire, plusieurs heures sur plusieurs GPU, risque fort d'apprendre par cœur avec ~400 épisodes |

- **« Vision gelée » ne veut pas dire « aveugle » :** le modèle **regarde** les 3 caméras à chaque
  instant. On ne **modifie pas** sa façon de voir, puisqu'il sait déjà voir.
- **Le LoRA de pi0.5 ✅** cible par défaut **uniquement l'expert d'action** (projections q/v de l'attention,
  couches d'entrée et de sortie des actions). La vision n'est pas touchée.
- **QLoRA** (modèle en 4 bits) **n'est pas pris en charge** par LeRobot.
- **Notre choix :** vision gelée d'abord (recette documentée sur SO-101). Si les tests montrent que le
  modèle **voit mal** (confond les pièces, ne trouve pas l'étoile verte sur le tapis vert), on adapte la
  vision avec LoRA, de façon mesurée.

### 5.5 Époque, étape, lot, taux d'apprentissage

- **Lot (batch) :** le nombre d'images traitées ensemble à chaque étape. 8 pour ACT, 32 pour pi0.5,
  64 pour SmolVLA.
- **Étape :** une mise à jour du modèle sur un lot.
- **Époque (passage) :** toutes les images d'entraînement vues une fois. Pour ~91 000 images et des lots
  de 32, une époque ≈ 2 850 étapes.
- **Durée 📖 :** le guide matériel de LeRobot indique que l'imitation **converge en général en 5 à
  10 époques**. Nos commandes visent ACT 8, SmolVLA 5, pi0.5 3 (le plus coûteux).
- **Le « bon pas » (taux d'apprentissage) :**
  - c'est la taille des corrections. Il **monte** au début (échauffement), puis **décroît** jusqu'à la fin ;
  - valeurs par défaut ✅ : ACT 1e-5, SmolVLA 1e-4, pi0.5 2,5e-5 (avec LoRA : ×10, soit 2,5e-4) ;
  - on garde celles des recettes officielles tant qu'aucune mesure ne dit le contraire ;
  - 📖 piège signalé par LeRobot : si on raccourcit l'entraînement, il faut raccourcir la décroissance
    (`--policy.scheduler_decay_steps` = nombre d'étapes), sinon le taux reste trop haut jusqu'au bout.
    Les commandes générées le font.

### 5.6 Sur-apprentissage et sous-apprentissage

- **Sous-apprentissage :** le modèle n'a pas assez appris. Mauvais partout ; erreurs d'entraînement et de
  validation hautes.
- **Sur-apprentissage :** il a **appris par cœur**. Excellent sur ses exemples, mauvais dès que ça change
  un peu. L'erreur d'entraînement baisse, celle de validation remonte.
- **Le piège chez nous :** « 112 000 images », ça paraît énorme. Mais deux images voisines sont presque
  identiques, et toutes viennent de la même table, des mêmes caméras et des mêmes pièces. On a **en
  réalité ~400 exemples** (les épisodes). La diversité se compte en **épisodes**, pas en images.
- **L'exemple vécu :** un LLM affiné sur un petit corpus de messages a recraché les formulations au lieu
  d'apprendre le style. C'est le scénario classique : petit corpus, plusieurs passages, aucune donnée mise
  de côté pour vérifier. Le §10 sert à ne pas le reproduire.

### 5.7 Et si on donnait au modèle les coordonnées de la pièce ?

**Oui, ça aiderait**, surtout pour trois choses :
- **la robustesse :** le modèle dépendrait moins de la position exacte des caméras ;
- **plusieurs pièces :** la coordonnée dit *laquelle* prendre, sans masquer les autres (§16.4) ;
- **moins de données :** la cible n'a plus à être devinée à partir des pixels.

**Pourquoi on ne le fait pas pour ce week-end :**
1. **Il faut d'abord savoir mesurer la position :** un détecteur (YOLO, pas encore entraîné) et la
   conversion pixels → cm avec le quadrillage (pas encore faite).
2. **pi0.5 et SmolVLA n'ont pas d'entrée prévue pour ça.** Ils reçoivent images, état du bras et
   consigne. Leur ajouter une entrée, c'est sortir de leur pré-entraînement et modifier LeRobot ⚠ (non
   vérifié). **ACT accepte une entrée « état de l'environnement »** ✅ (`observation.environment_state`
   dans LeRobot 0.6.1) : c'est le bon candidat pour un essai.
3. **Les coordonnées doivent aussi exister dans les données.** On peut les calculer après coup pour chaque
   épisode, sans réenregistrer : la pièce est seule sur la première image, qu'on compare à la table vide.
   Mais c'est du code à écrire et à valider.
4. **Une erreur de coordonnée devient une erreur de geste :** la qualité dépend du détecteur.
5. **La 3D :** les C310 ne mesurent pas la profondeur. Reconstruire la 3D avec 3 caméras calibrées est
   bien plus lourd. Pour des pièces à plat, la position (x, y) sur la table suffit.

**Où on s'en sert quand même :** la couche calculée utilise les coordonnées pour **déposer** (§17), et la
vision pour **choisir** la pièce (§16.4). L'étape suivante (V2) : comparer ACT avec et sans la position
de la pièce en entrée.

### 5.8 Et si quelqu'un passe la main devant les caméras ?

**La crainte :** pendant que le modèle pilote le bras, une main passe dans le champ et le bras part en
vrille.

- **« Vision gelée » n'y change rien.** Le modèle *voit* la main dans tous les cas : geler veut dire ne
  pas modifier sa façon de voir, pas l'empêcher de voir. Le problème vient des **données** : aucune
  démonstration ne contient de main, c'est donc une situation inconnue, gelée ou pas.
- **Geler aide plutôt.** Une vision pré-entraînée sur des millions d'images (dont des mains) reste
  générale. Une vision réentraînée sur nos ~400 épisodes, tous sans main, risque d'être **plus** fragile
  à tout ce qui sort de notre décor.
- **Ce qui protège vraiment :**
  1. **La règle de sécurité :** personne dans la zone du bras pendant qu'il agit seul ; main sur
     l'alimentation ; `Ctrl+C`.
  2. **Limiter la vitesse du bras :** LeRobot sait plafonner le déplacement de chaque articulation à
     chaque pas (`--robot.max_relative_target`) ✅ (code vérifié). Un ordre aberrant devient alors un
     mouvement lent au lieu d'un saut. ⏸ Pas encore dans nos commandes de test : il faut trouver le
     réglage (trop bas, le geste traîne).
  3. **Le mesurer :** un **test de perturbation** dans le protocole (§10.4) : passer la main devant une
     caméra, **loin du bras**, et noter la réaction du modèle.
  4. **Si c'est un vrai problème :** enregistrer quelques démonstrations avec une main ou un objet qui
     passe dans le champ, pour que le modèle apprenne à l'ignorer.

### 5.9 Pistes envisagées

| Piste | Statut | Pourquoi |
|---|---|---|
| Donner au modèle la position de la pièce (x, y) en entrée | ⏸ V2 | §5.7 : faisable avec ACT ; il faut d'abord YOLO et la conversion pixels → cm. |
| Reconstruction 3D avec les 3 caméras | ❌ | Lourde, et inutile pour des pièces posées à plat. |
| Réentraîner la vision pour résister aux mains dans le champ | ❌ | N'aide pas sans démonstrations avec des mains ; risque l'inverse (§5.8). |
| Limiter la vitesse du bras (`max_relative_target`) | ⏸ proposée | §5.8 : réglage à trouver avant de l'activer. |
| Démonstrations avec une main ou un objet perturbateur | ⏸ | Si le test de perturbation échoue. |
| Dire « bien / mal » au robot pendant les essais | ❌ | Un modèle par imitation n'apprend pas de récompense : ça ne change rien. On le corrige en montrant (§12). |
| Réentraîner aussi la vision (tout le modèle) | ⏸ | Le guide LeRobot donne **3 h 41 sur 4 H100** 📖 ; 13 à 25 $ estimés chez nous ⚠ ; risque d'apprendre par cœur. D'abord vision gelée ; LoRA si le modèle voit mal. |
| LoRA | ⏸ prête | Recette `pi05_lora` dans le menu ; à utiliser si la vision gelée ne suffit pas. |
| QLoRA | ❌ | Non pris en charge par LeRobot (pas de `bitsandbytes`) ; le coder soi-même sur pi0.5 est risqué. |
| Actions relatives (pi0.5) | ⏸ | Option documentée qui « peut améliorer la stabilité » 📖 ; demande de recalculer les statistiques ; seulement si l'entraînement est instable. |
| 100 000 étapes (défaut d'ACT, premier essai du prof) | 🔁 | ≈ 39 passages sur 70 épisodes : trop long et propice au par-cœur. On vise 5 à 10 passages. |
| Lots plus grands pour aller plus vite | ❌ | Il faudrait réajuster le taux d'apprentissage ; non testé. |

---

## 6. Les modèles étudiés

| Modèle | Année, auteur | Taille | Mémoire à l'entraînement 📖 | Consigne en texte | Verdict |
|---|---|---:|---|---|---|
| **ACT** | 2023 (ALOHA) | 52 M ✅ | ~2–6 Go | non | ✅ **base de comparaison**, gratuite à l'école. Tourne même sur processeur : paquet de 100 actions en 1,3 s, mesuré sur le PC d'Arnaud ✅ |
| Diffusion Policy | 2023 | — | ~8–14 Go | non | pas de consigne, pas prioritaire |
| **SmolVLA** | 2025, Hugging Face | 450 M ✅ | ~10–16 Go (lots de 8) | **oui** | ✅ **plan B** : pré-entraîné sur des bras SO-100/101, **sans accès restreint**, ~1 à 2 Go à faire tourner |
| pi0 | 2024, Physical Intelligence | ~3 Md | ~24–40 Go | oui | remplacé par pi0.5 |
| **pi0.5** | 2025, Physical Intelligence | **3,6 Md** ✅ | ~24–40 Go ; **22 Go** mesurés avec l'expert seul et des lots de 32 (RTX 4090) 📖 | **oui** | ❌ **écarté le 12 octobre** : le meilleur en généralisation, mais 7,2 Go de poids en bfloat16 ✅ calculé ne tiennent pas dans nos cartes de 8 Go |
| GR00T N1.x | 2025, NVIDIA | ~3 Md | ~24–40 Go | oui | orienté humanoïdes ; plus lourd à mettre en place |
| X-VLA, WALL-OSS | 2025 | 0,9 Md et plus | ~24–40 Go | oui | présents dans LeRobot, moins documentés sur SO-101 |
| OpenVLA | 2024 | 7 Md | > 40 Go | oui | trop gros |
| **FLUX 3 Action / FLUX-mimic** | juillet 2026, Black Forest Labs | ? | ? | ? | ❌ **accès anticipé réservé à des partenaires** (industriels), pas de poids publics, rien dans LeRobot. Annonce : adaptation avec ~30 min de données robot. **À citer comme veille** : version ouverte annoncée « plus tard cette année » |
| FluxVLA Engine | 2026 | — | — | — | plateforme d'entraînement de VLA, pas un modèle ; on a déjà LeRobot |
| REA (« Reverse Engineer Anything ») | — | — | — | — | ❌ hors sujet : rétro-ingénierie de **logiciels** |

**Pistes envisagées**

| Piste | Statut | Pourquoi |
|---|---|---|
| Le plus gros modèle, entièrement réentraîné | ❌ | Le PC qui le fait tourner a 8 ou 12 Go, le budget est de ~7,50 $, et ~400 épisodes ne suffisent pas à réentraîner 3,6 Md de paramètres sans par-cœur. |
| `pi05_base` sans entraînement | ❌ | Il ne connaît ni la cellule, ni les caméras, ni les zones : il ne réussirait pas la tâche. |
| Un modèle déjà affiné sur un SO-101 par quelqu'un d'autre (ex. `ViVi-AI/pi05_so101_pick_place`) | ❌ | Autre table, autres caméras, autres objets. Il sert seulement de repère de coût (2 h 46, 22 Go). |
| ACT + SmolVLA seulement (premier conseil) | 🔁 | L'équipe veut le meilleur modèle pour le budget. pi0.5 devient abordable avec la recette « expert seul » (3 à 7 $ au lieu de 13 à 25 $). |
| FLUX 3 | ❌ pour l'instant | Pas disponible publiquement. |
| pi0.5 comme modèle principal | 🔁 SmolVLA (12 oct.) | Le PC de Tim a 8 Go, pas 12. Les 32 Go de mémoire vive ne remplacent pas la carte graphique pour un modèle qui pilote en direct. |
| pi0.5 sur un GPU loué, le bras au labo (`policy_server` / `robot_client` de LeRobot 0.6.1 ✅ présents) | ⏸ | Possible, mais GPU payé pendant chaque test et dépendance au réseau de l'école ; pas testé. |

---

## 7. Le choix pour ce week-end

> **12 octobre :** ce plan date du 6 octobre. Le week-end n'a pas eu lieu, et **SmolVLA remplace pi0.5**
> (§0) : SmolVLA sur Runpod (L40S, ~2 à 4 $), ACT au serveur de l'école. Le tableau des coûts reste
> valable.

| | pi0.5 (principal) | SmolVLA (plan B) | ACT (base) |
|---|---|---|---|
| Où | Runpod, **L40S** (48 Go, 1,09 $/h) | Runpod, L40S | **serveur de l'école** (gratuit) |
| Recette | expert d'action seul, vision gelée, bfloat16, lots de 32, 3 passages | modèle de base complet, lots de 64, 5 passages | lots de 8, 8 passages |
| Bloquant possible | 🔴 licence PaliGemma | aucun connu | aucun |
| Tourne sur | PC de **Tim** (4070) | les deux PC (CUDA) | les deux PC, même sans carte graphique |

**Coût par carte**, calculé par `so101 train-commands` ⚠ :
- base : ~101 000 images d'entraînement après le cercle, dont ~91 000 apprises (10 % gardés pour la validation) ;
- fourchette ±50 %.

| Recette | Étapes | L4 (0,49 $/h, 24 Go) | L40S (1,09 $/h, 48 Go) | A100 (1,59 $/h, 80 Go) |
|---|---:|---|---|---|
| ACT (lots de 8, 8 passages) | 90 900 | 3,3–6,5 h · 1,6–3,2 $ | 1,6–3,3 h · 1,8–3,6 $ | 1,6–3,3 h · 2,6–5,2 $ |
| SmolVLA (lots de 64, 5 passages) | 7 200 | mémoire insuffisante | 2,0–4,1 h · 2,2–4,4 $ | 2,0–4,1 h · 3,2–6,5 $ |
| pi0.5, expert seul (lots de 32, 3 passages) | 8 600 | mémoire juste | **3,8–6,3 h · 4,1–6,9 $** | 3,2–5,4 h · 5,0–8,6 $ |
| pi0.5, LoRA | 8 600 | mémoire juste | 3,8–6,3 h · 4,1–6,9 $ | 3,2–5,4 h · 5,0–8,6 $ |

Il faut ajouter **~20 à 30 min d'installation** (≈ 0,5 $) et le stockage (≈ 0,02 $/h pour 150 Go).

**D'où viennent les vitesses :**
- **ACT et SmolVLA :** les repères du guide LeRobot (par exemple SmolVLA sur A100 : 1 à 2 h pour
  5 époques de ~45 000 images 📖).
- **pi0.5 :** un entraînement SO-101 publié. 100 épisodes (44 998 images), 5 000 étapes, lots de 32,
  **2 h 46 sur RTX 4090, 22 Go**, soit ~16 images/s 📖.

**La vraie vitesse se lit dans les 5 premières minutes** (§9.4).

### 7.1 Résultat mesuré : SmolVLA sur `formes_v1` (12 octobre)

✅ Entraînement lancé par Tim sur **Runpod, H100 PCIe (80 Go, 2,89 $/h, 16 vCPU)**, PyTorch 2.8.0, disque
du conteneur de 50 Go, sans volume. Script généré par le menu 7 → 4, envoyé au pod par Jupyter (le
collage dans le terminal web ne marchait pas).

| Mesure | Valeur |
|---|---|
| Données | 315 épisodes appris (90 691 images), 37 pour la validation ; jeu complet : 352 épisodes, 100 551 images |
| Recette | lots de 64, 5 passages, **7 100 étapes**, 100 M de paramètres appris sur 450 M |
| Mémoire graphique | ~20 Go utilisés sur 80 |
| Vitesse | ~1,27 s/étape en moyenne, **validations comprises** (une validation de ~70 s toutes les 400 étapes, ~17 en tout) ; fin de l'entraînement vers 17h10 UTC, soit environ 2 h 25 après le départ (14h44 UTC) |
| `updt_s` / `data_s` | ~0,61 s de calcul ; l'attente des vidéos est passée de 1,3 s (étape 100, démarrage) à ~0,5 s |
| `loss` d'entraînement | 0,649 (étape 100) → 0,251 (400) → 0,188 (1 200) → ~0,12 (dès l'étape ~4 800) |
| `eval_loss` (validation) | 0,2707 (400) → 0,2473 (1 200) → 0,2287 (4 800) → **0,2089 (5 200)** → 0,2340 (5 600) → 0,2252 (6 000) : elle baisse puis **plafonne**, sans remonter nettement |
| Sauvegardes sur Hugging Face | `smolvla_formes_v1_step1420`, `2840`, `4260`, `5680`, `7100` et le modèle final `smolvla_formes_v1` (privés) ✅ relus ; le modèle final et `step7100` ont le même `model.safetensors` (906 712 520 octets) |
| Coût réel | ≈ **9,76 $** (page Billing) : ≈ 8 $ pour l'entraînement et le démarrage, ≈ 1,7 $ de pod resté allumé après la fin ⚠ estimation |

**Ce qu'on en retient :**
- **Mon estimation de durée était trop optimiste.** Elle ne comptait pas les validations (~20 min au
  total) ; le programme n'a pas de ligne de prix pour la H100 (seulement L40S et A100), les chiffres de
  la H100 viennent de Runpod. Une L40S aurait été plus lente.
- **Écart entraînement/validation d'environ 0,1** (0,12 contre 0,21 à 0,23) : normal avec 315 épisodes,
  à surveiller. Une `eval_loss` basse ne garantit pas la réussite sur le bras : **tester au moins 2
  sauvegardes** (par ex. `step5680` et le modèle final) — §10.2.
- **Terminate dès que la fin est confirmée** : le pod laissé allumé a facturé ~1 h pour rien (jusqu'à
  un solde de 0 $, qui l'a arrêté).
- **Pas encore vérifié :** que le modèle réussit le geste sur le bras. Seul le test (menu 6) le dira.

**⚠ Budget :** le crédit est de **7,51 $**. Dans le haut de la fourchette, pi0.5 plus l'installation le
dépasse.
- **Parade 1 :** recharger le compte avant de lancer.
- **Parade 2 :** regarder la vitesse à 5 minutes. Si la projection dépasse ~6,5 $, relancer en
  2 passages (§9.4).
- **Filet de sécurité :** chaque sauvegarde part sur Hugging Face pendant l'entraînement. Un arrêt
  imprévu ne fait donc pas tout perdre.

**Licence PaliGemma :** acceptée ✅. SmolVLA reste le plan B si pi0.5 pose problème (même procédure, sans
accès restreint).

**Le meilleur modèle du premier coup ?** Aucun modèle ne garantit une réussite au premier essai. Ce qui
augmente vraiment les chances :
1. des données propres (consignes justes, caméras qui n'ont pas bougé) ;
2. vérifier l'accès et le matériel **avant** de payer ;
3. surveiller la vitesse et les courbes au début ;
4. garder des sauvegardes pour choisir la meilleure.

**Pistes envisagées**

| Piste | Statut | Pourquoi |
|---|---|---|
| Cartes B300, H200, H100 | ❌ | Plus rapides, mais le crédit y fond en 1 à 2 h. |
| L4 pour pi0.5 | ❌ | 22 Go mesurés pour la recette sur une carte de 24 Go 📖 : à la limite. Et 2 à 3 fois plus lente ⚠, donc pas moins chère au final. Bien pour ACT. |
| A100 pour SmolVLA (premier conseil) | 🔁 L40S | Assez de mémoire (48 Go) pour 30 % moins cher. |
| ACT sur Runpod | ⏸ | 1,6–3,2 $ sur L4 ; inutile tant que le serveur de l'école l'entraîne gratuitement. |
| ACT sur la 4070 de Tim | ⏸ | Possible (1 à 2 h par forme ⚠), mais demande le Mode développeur Windows (§9.7). |
| SmolVLA **entraîné** sur la 4070 de Tim | ❌ | 8 Go de mémoire graphique (corrigé le 12 octobre, pas 12) : trop juste pour l'entraînement, qui a utilisé ~20 Go sur la H100. Il tourne en revanche pour **piloter** le bras (§11.1). |
| H100 PCIe pour SmolVLA | ✅ utilisée le 12 octobre | Cartes plus économiques indisponibles sur le moment ; ~2 h 25, ≈ 8 $ (§7.1). Pas plus rapide en proportion : le chargement des vidéos freine aussi. |
| Entraîner sur le PC d'Arnaud (4060, 8 Go) | ❌ | PyTorch processeur installé ; seul ACT tiendrait, et l'école l'entraîne gratuitement. |
| pi0.5 sur le serveur de l'école | ? | Question au prof : il faut ≥ 24 Go par carte. |
| SmolVLA et pi0.5 le même week-end | ⏸ | Si le budget le permet. Sinon, SmolVLA seulement si l'accès PaliGemma bloque. |

---

## 8. Préparer les données

Menu **7 → 2** (`so101 prepare`), une fois le cercle enregistré (vendredi).

### 8.1 Ce que fait ce menu, en clair

On a **un enregistrement par forme** (4 jeux). Le modèle, lui, s'entraîne sur **un seul jeu**. Le menu
fabrique donc, à partir des 4 enregistrements, **2 nouveaux jeux** :
- **`so101_formes_v1_train`** : ce que le modèle apprend (~90 % des épisodes) ;
- **`so101_formes_v1_test`** : 1 épisode sur 10 de chaque forme, gardé de côté pour la note finale.

Les 4 enregistrements d'origine **ne sont pas modifiés** : le menu travaille sur des copies.

**Ce qu'on voit à l'écran** (exemple pour vendredi). En pratique : **Entrée partout, puis `o`.**

```
Enregistrements disponibles :
  1. CERCLE_1                   100 épisodes
  2. HEX_1                      103 épisodes
  3. STAR_2                     100 épisodes
  4. TRIANGLE_1                  95 épisodes
Lesquels utiliser (numéros séparés par des espaces, Entrée = tous) :

Consigne de chaque jeu (en anglais, une par forme). Entrée = proposition.
  CERCLE_1 [Pick the … circle and place it in the exchange zone] :
  HEX_1 [Pick the yellow hexagon and place it in the exchange zone] :
  STAR_2 [Pick the green star and place it in the exchange zone] :
  TRIANGLE_1 [Pick the red triangle and place it in the exchange zone] :
Nom du jeu préparé [formes_v1] :

Résumé : 4 jeux, 398 épisodes. Sortie : so101_formes_v1_train et so101_formes_v1_test (…)
Lancer la préparation ? (o/N) : o
  train : 359 épisodes, … images
  test  : 39 épisodes, … images
```

- **La consigne entre crochets :**
  - celle tapée à l'enregistrement si elle est en anglais, ce qui sera le cas du cercle ;
  - sinon celle de la forme, pour les trois premiers jeux enregistrés avec l'ancienne consigne
    « triangle ».
  - ✅ Vérifié sur nos trois jeux.
- **Durée :** ✅ **6 minutes** mesurées le 6 octobre (répétition sur les trois premiers jeux), réencodage
  de `HEX_1` compris.
- **Ensuite :** envoyer les deux jeux sur Hugging Face (§8.4), puis générer la commande d'entraînement
  (§9).

### 8.2 Pourquoi on ne peut pas entraîner directement sur les 4 enregistrements

✅ Les quatre points ci-dessous sont vérifiés dans le code de LeRobot 0.6.1 et sur des jeux d'essai.
1. **Une seule source de données à l'entraînement :** l'entraînement multi-jeux de LeRobot est
   **désactivé** (« MultiLeRobotDataset is currently deactivated »). Il faut **fusionner** les formes.
2. **La fusion refuse des vidéos encodées différemment :** `HEX_1` est en AV1, les autres en H.264. On
   **réencode une copie** de `HEX_1` en H.264, avec exactement les réglages des autres (`h264`,
   `ultrafast`, `crf 30`, `g 2`).
3. **Les consignes des trois premiers jeux sont fausses** (« triangle » partout). On met **une consigne
   par forme, en anglais**, parce que les parties langage ont surtout vu de l'anglais. La couleur aide à
   distinguer les pièces :
   - « Pick the yellow hexagon and place it in the exchange zone »
   - « Pick the green star and place it in the exchange zone »
   - « Pick the red triangle and place it in the exchange zone »
   - « Pick the … circle and place it in the exchange zone » (avec la couleur du cercle)
4. **Un jeu de test jamais vu :** **1 épisode sur 10 de chaque forme** (les épisodes n° 5, 15, 25…,
   numérotés à partir de 0), réparti sur toute la session. Il ne sert **ni** à l'entraînement **ni** au
   choix du modèle.

### 8.3 Ce que fait le programme, étape par étape

1. il liste les enregistrements du PC ; on choisit lesquels et on valide la consigne de chacun ;
2. il copie et réencode ce qui doit l'être ;
3. il fusionne, applique les consignes et met de côté le jeu de test ;
4. il produit **`so101_<nom>_train`** et **`so101_<nom>_test`** (nom proposé : `formes_v1`), puis supprime
   les fichiers intermédiaires.

✅ **Répétition sur nos vrais enregistrements** (6 octobre, `HEX_1` + `STAR_2` + `TRIANGLE_1`, nom
`formes_essai`) :
- **sortie :** 269 épisodes (79 076 images) pour l'entraînement, 29 pour le test (10 hexagones,
  10 étoiles, 9 triangles) ;
- **consignes :** une par forme, en anglais, justes pour chaque épisode ;
- **vidéos :** toutes en H.264, lisibles sur les 3 caméras, y compris l'hexagone réencodé ;
- **statistiques :** `q01`/`q99`, dont pi0.5 a besoin, présentes ;
- **entraînement :** 3 étapes d'ACT sur le processeur passent, avec la validation (241 épisodes appris,
  `eval_loss` calculée) ;
- **sources :** intactes.

Vendredi, on refait la même chose avec le cercle, sous le nom `formes_v1`.

### 8.4 Envoyer sur Hugging Face

Menu **7 → 3** (`so101 push`), une fois pour `_train` et une fois pour `_test`.
- **Destination :** l'envoi se fait en **privé**, dans l'organisation `Wall-E-Romo`.
- **Vérification :** chaque fichier est contrôlé après l'envoi (présent, même taille).
- **Copie locale :** elle ne part à la corbeille que si on le demande, et seulement si la vérification a
  réussi.

### 8.5 Pistes envisagées

| Piste | Statut | Pourquoi |
|---|---|---|
| Entraîner sur les jeux séparés (multi-jeux) | ❌ | Désactivé dans LeRobot 0.6.1 ✅. |
| Fusionner tel quel | ❌ | Refusé : AV1 et H.264 mélangés ✅. |
| Tout réencoder en AV1 | ❌ | Plus lent ; deux jeux sur trois sont déjà en H.264. |
| Garder les consignes en français | ❌ | Les parties langage ont surtout vu de l'anglais. |
| Consigne avec la case (« l'étoile de la case 5 ») | ❌ | Choix de l'équipe : consigne par forme, commande vocale plus tard. La vision choisit l'instance (§16.4). |
| Découpage 80/10/10 avec `lerobot-edit-dataset split` | 🔁 | `lerobot-train` ne lit qu'un jeu. La validation se fait donc avec `--dataset.eval_split` ; le test est mis de côté par notre programme (1 sur 10, réparti sur toute la session au lieu des derniers épisodes). |
| Recalculer les statistiques après la fusion | ⏸ | LeRobot agrège les quantiles de façon approchée ; à faire si pi0.5 se comporte bizarrement aux extrêmes. |
| Garder `STAR_1` | ❌ | Doublon de `STAR_2`, et en AV1. |
| Envoyer sur Hugging Face pendant l'enregistrement | ❌ | LeRobot écrit d'abord sur le disque ; le Wi-Fi de l'école ne doit pas bloquer une séance ; on trie avant de publier. |

---

## 9. Entraîner (Runpod ou serveur de l'école)

Menu **7 → 4** (`so101 train-commands`). On choisit le modèle et le jeu préparé. Le programme :
- affiche le nombre d'étapes, la durée et le coût estimés par carte ;
- écrit **`outputs/train/<modèle>_<nom>_runpod.sh`** : le script complet pour Runpod, par exemple
  `pi05_formes_v1_runpod.sh` ;
- écrit **`outputs/train/<modèle>_<nom>_commande_ecole.txt`** : la commande seule, pour le serveur de
  l'école.

**Les noms :**
- jeu de données : `Wall-E-Romo/so101_formes_v1_train` ;
- modèle : `Wall-E-Romo/pi05_formes_v1` (préfixes `act`, `smolvla`, `pi05`, `pi05lora`).

✅ Les 4 recettes ont été lancées dans le vrai `lerobot-train` 0.6.1, avec un jeu inexistant. Elles lisent
toute la configuration (dont `private: True`), puis s'arrêtent au téléchargement du jeu. Un
mini-entraînement ACT a aussi tourné en vrai (validation, transformations d'images, sauvegardes).

### 9.1 Ce que contient chaque commande

| Option | Rôle |
|---|---|
| `--dataset.repo_id=Wall-E-Romo/so101_<nom>_train` | le jeu préparé (sans le jeu de test) |
| `--dataset.eval_split=0.1` | 10 % des épisodes **de chaque consigne** mis de côté pour la validation (les derniers enregistrés) ✅ |
| `--eval_steps=…` (≈ 15 mesures) et `--max_eval_samples=1000` | erreur de validation calculée régulièrement, sur 1 000 images réparties entre les consignes |
| `--dataset.image_transforms.enable=true` | augmentation d'images contre l'apprentissage par cœur (§10.3) ✅ |
| `--save_freq=…` | **5 sauvegardes, la dernière sur la dernière étape**. LeRobot sauvegarde aussi toujours la dernière étape ✅ : sans ce réglage, on aurait une 6e sauvegarde presque identique de ~9 Go |
| `--policy.scheduler_decay_steps=…` | décroissance du taux d'apprentissage adaptée à la durée réelle |
| `--policy.push_to_hub=true --policy.repo_id=Wall-E-Romo/<modèle>_<nom>` | le modèle final est envoyé sur Hugging Face (forme validée par M. Baltus) |
| `--policy.private=true` | dépôt **privé**. Sans cette option, LeRobot le crée en public, comme `act_hexagone` ✅ |
| `--seed=1000` | même tirage aléatoire à chaque lancement (reproductibilité) |
| pi0.5 : `--policy.type=pi05 --policy.pretrained_path=lerobot/pi05_base --policy.dtype=bfloat16 --policy.gradient_checkpointing=true --policy.train_expert_only=true --policy.freeze_vision_encoder=true` | recette « expert seul » documentée sur SO-101 📖 |
| pi0.5 LoRA : `--peft.method_type=LORA --peft.r=16 --peft.lora_alpha=32 --policy.optimizer_lr=2.5e-4` | variante LoRA, taux ×10 selon le guide PEFT de LeRobot 📖 |
| SmolVLA : `--policy.path=lerobot/smolvla_base --rename_map={…globale→camera1, gauche→camera2, droite→camera3}` | ✅ **obligatoire** : `smolvla_base` attend des caméras `camera1/2/3`. Sans renommage, LeRobot refuse (« Feature mismatch ») |

**Deux pièges de pi0.5**, documentés et vérifiés :
- **Pas de `--rename_map` :** avec `--policy.pretrained_path`, les noms de caméras viennent de nos
  données. Un renommage casse le premier lot 📖.
- **Statistiques `q01`/`q99` :** pi0.5 normalise avec ces quantiles. ✅ Nos jeux les ont, et la
  préparation les conserve.

### 9.2 Avant de louer le GPU

1. ✅ **Licence PaliGemma** : acceptée le 6 octobre ; le tokenizer se télécharge avec le compte
   d'Arnaud ✅. Le jeton utilisé sur le pod doit venir d'un compte qui l'a acceptée
   (<https://huggingface.co/google/paligemma-3b-pt-224>).
2. **Jeton Hugging Face pour le pod :**
   - il doit avoir l'**écriture** sur `Wall-E-Romo`. Leçon apprise avec M. Baltus : un jeton en lecture
     seule ne peut pas créer le dépôt du modèle ;
   - avec un jeton « fine-grained », cocher aussi « Read access to contents of all public gated repos you
     can access ».
3. **Les données préparées sont sur Hugging Face** (§8.4).
4. **Le script est généré** (menu 7 → 4).

### 9.3 Runpod pas à pas

1. **Deploy a Pod** → GPU **L40S** (A100 si indisponible) → modèle de départ **Runpod PyTorch**.
2. **Volume disk : 150 Go** pour pi0.5 (50 Go suffisent pour ACT ou SmolVLA).
   - Il faut de la place pour 5 sauvegardes de ~9–10 Go ⚠, le modèle de base (14,5 Go ✅), les données
     et Python.
   - **Seul `/workspace` survit à l'arrêt du pod** 📖. Le script y place tout : Python, bibliothèques,
     cache Hugging Face, sorties.
3. Ouvrir le **terminal web** (ou Jupyter), coller le contenu du script `_runpod.sh` et l'exécuter. Il :
   - installe **Python 3.12** avec `uv` ✅. Les images Runpod PyTorch sont en Python 3.11, alors que
     LeRobot 0.6.1 exige 3.12 ;
   - installe `lerobot[dataset,training,pi,peft,smolvla]==0.6.1` ;
   - vérifie que le GPU est visible ;
   - demande le jeton Hugging Face (`hf auth login`) ;
   - lance l'entraînement **en arrière-plan** : fermer le navigateur ne l'arrête pas ;
   - lance en parallèle **l'envoi automatique de chaque sauvegarde sur Hugging Face** (§9.5).
4. Suivre l'entraînement : `tail -f /workspace/train_<modèle>_<nom>.log`. Les envois :
   `tail -f /workspace/upload_<modèle>_<nom>.log`.

### 9.4 Pendant l'entraînement

Toutes les 100 étapes, une ligne du journal donne ✅ :
- **`step` et `epch`** : l'étape et le nombre de passages faits ;
- **`loss`** : l'erreur d'entraînement, qui doit descendre ;
- **`updt_s` et `data_s`** : temps de calcul et temps de chargement par étape.

**Durée restante ≈ étapes restantes × (`updt_s` + `data_s`).** À calculer après 5 minutes pour confirmer
le coût. Si `data_s` est proche de `updt_s`, c'est le chargement des vidéos qui freine : augmenter
`--num_workers`.

Régulièrement, une ligne **`step N: eval_loss=…`** donne l'erreur de validation ✅. On lit la courbe
(§10.2).

**Si la projection dépasse le budget (passer à 2 passages au lieu de 3) :**
1. arrêter l'entraînement : `pkill -f lerobot-train` ;
2. renommer le dossier de sortie, car LeRobot refuse de réutiliser un dossier existant ✅ :
   `mv /workspace/outputs/pi05_formes_v1 /workspace/outputs/abandon_1` ;
3. dans le script, remplacer les nombres d'étapes :
   - `--steps` et `--policy.scheduler_decay_steps` : même valeur, les 2/3 de l'ancienne, arrondie à la
     centaine (8 600 → 5 700) ;
   - `--save_freq` : le nouveau nombre d'étapes divisé par 5 (1 140) ;
4. relancer le script.

### 9.5 Où vont les résultats : Hugging Face, pas un PC

**Tout part sur Hugging Face, en privé :**
- **le modèle final** : envoyé par LeRobot à la fin, dans `Wall-E-Romo/<modèle>_<nom>` ;
- **chaque sauvegarde, au fur et à mesure** : envoyée par le script, dans un dépôt privé
  `Wall-E-Romo/<modèle>_<nom>_step<N>`. Il contient le modèle seul, sans l'état de l'optimiseur.
  - ✅ Testé en simulation (fausses sauvegardes, fausse commande `hf`) : un envoi par sauvegarde,
    seulement quand elle est complète ; nouvel essai si l'envoi échoue ; arrêt tout seul à la fin.
  - **Rien n'est perdu** si le crédit s'épuise ou si le pod s'arrête.
  - **On peut tester 2 ou 3 sauvegardes** lundi (§10.2).
  - **Le pod peut être supprimé dès la fin.**

**Pourquoi pas sur un PC :**
- ~8 Go par sauvegarde de pi0.5 ⚠ : la télécharger sur un PC puis la recopier sur un autre, c'est
  deux transferts, sur le Wi-Fi de l'école ;
- le PC d'Arnaud ne peut pas faire tourner pi0.5 (8 Go, PyTorch processeur) ;
- Tim télécharge directement depuis Hugging Face, et le menu 6 le fait tout seul ;
- Hugging Face est privé, versionné, et accessible au prof.

**Le quota :**
- 100 Go privés gratuits par organisation 📖 ;
- une série pi0.5 ≈ 6 × 8 Go ≈ 48 Go ⚠, parce que la dernière sauvegarde existe en double : `_step8600`
  et le modèle final ;
- une fois le meilleur choisi, supprimer les dépôts `_step` inutiles (page du dépôt → Settings → Delete).

**Fin de location :**
- vérifier le journal `upload_…log` et la page Hugging Face, puis **Terminate** le pod ;
- **pas Stop** : un pod arrêté facture encore son volume, 0,20 $/Go/mois 📖, soit ≈ 1 $ par jour pour
  150 Go.

### 9.6 Au serveur de l'école

On envoie à M. Baltus le contenu de `<modèle>_<nom>_commande_ecole.txt`. C'est sa commande de référence,
enrichie des garde-fous. Son jeton doit avoir l'**écriture** sur l'organisation.

### 9.7 Entraîner sous Windows (PC de Tim) : possible, sous condition

✅ Testé : l'entraînement **plante à la première sauvegarde** sans le **Mode développeur**, parce que
LeRobot crée un lien symbolique `last` (erreur Windows 1314).
- **Activer :** Paramètres → Système → Espace développeurs → Mode développeur.
- **Utilité :** seulement pour entraîner ACT sur la 4070 (8 Go). pi0.5 ne tient pas dans 8 Go, ni à
  l'entraînement ni pour piloter.

### 9.8 Pistes envisagées

| Piste | Statut | Pourquoi |
|---|---|---|
| Rapatrier les sauvegardes sur le PC d'Arnaud | ❌ | Voir §9.5. |
| Laisser le pod arrêté (Stop) pour garder les fichiers | ❌ | ≈ 1 $ par jour pour 150 Go 📖, alors que tout est sur Hugging Face. |
| Volume de 80 Go (premier conseil) | 🔁 150 Go | ≈ 50 Go de sauvegardes pi0.5, plus le modèle de base, les données et Python ⚠. |
| Envoyer un zip du jeu de données au pod | 🔁 | Le pod télécharge depuis Hugging Face : plus rapide et versionné. |
| Script unique `train_gpu.sh` pour le prof, avec la clé en variable | ❌ | Refusé par l'équipe : on lui a donné les commandes de base, il lance lui-même. |
| Jeton en lecture seule pour le prof | 🔁 écriture | Il ne pouvait pas créer le dépôt du modèle. |
| `--policy.use_amp=true` pour ACT | ⏸ | Accepté par LeRobot ✅, mais absent de la commande de référence du prof ; gain non mesuré. |
| `--policy.compile_model=true` (utilisé par ViVi-AI) | ⏸ | Plusieurs minutes de compilation au démarrage et risque d'erreur ; gain non mesuré sur L40S. |
| Envoyer aussi l'état de l'optimiseur | ⏸ | Utile seulement pour **reprendre** un entraînement (~2 Go de plus par sauvegarde), pas pour tester. |
| Weights & Biases pour les courbes | ⏸ | Voir §10.8. |

---

## 10. Garde-fous MLOps contre le sur- et le sous-apprentissage

### 10.1 Trois jeux, séparés par épisode

| Jeu | Part | Rôle | Qui le crée |
|---|---|---|---|
| **Entraînement** | ~81 % | le modèle apprend dessus | préparation + `eval_split` |
| **Validation** | ~9 % | suivre les courbes, choisir la sauvegarde | `--dataset.eval_split=0.1` (par consigne) |
| **Test** | 10 % (1 épisode sur 10 par forme) | **un seul** chiffre honnête à la fin, jamais utilisé pour décider | `so101 prepare` |
| **Test sur le robot** | 10 essais par forme | **le vrai juge** | menu 6 |

**On sépare par épisode, jamais par image :** deux images voisines se ressemblent tellement que le test
serait faussé.

### 10.2 Lire les courbes

| Ce qu'on voit | Diagnostic | Action |
|---|---|---|
| `loss` et `eval_loss` descendent ensemble | ✅ apprentissage sain | continuer |
| `loss` descend, `eval_loss` **remonte** | **sur-apprentissage** | garder la sauvegarde d'avant la remontée ; la prochaine fois : moins de passages, plus d'augmentation, ou LoRA |
| les deux restent hautes et plates | **sous-apprentissage** | plus d'étapes, ou adapter plus de couches |

⚠ En robotique, une bonne `eval_loss` ne garantit pas la réussite : une petite erreur répétée suffit à
rater la saisie. **On teste les 2 ou 3 meilleures sauvegardes sur le robot**, pas une seule. C'est
possible parce qu'elles sont toutes sur Hugging Face (§9.5).

### 10.3 Régularisation : ce qui freine l'apprentissage par cœur

| Méthode | Où | Réglage | Statut |
|---|---|---|---|
| **Augmentation d'images** | toutes les recettes | jusqu'à 3 transformations par image (tableau ci-dessous) | ✅ activée (`--dataset.image_transforms.enable=true`) |
| **Moins de paramètres entraînés** | pi0.5 | vision et langage gelés : seul l'expert d'action (~300 M sur 3,6 Md) apprend | ✅ |
| **LoRA (rang 16)** | pi0.5, variante | la mise à jour est contrainte à de petites matrices | ⏸ recette prête |
| **Entraînement court** | toutes | 3 à 8 passages au lieu de ~39 ; on garde la sauvegarde d'avant une remontée de l'`eval_loss` (arrêt anticipé « à la main ») | ✅ |
| **Décroissance du taux d'apprentissage** | toutes | échauffement puis décroissance jusqu'à la fin réelle de l'entraînement | ✅ (raccourcie pour pi0.5 et SmolVLA) |
| **Pénalité sur les poids** (*weight decay*, AdamW) | réglages par défaut ✅ | ACT 1e-4 ; pi0.5 0,01 ; SmolVLA ≈ 0 (1e-10) | ✅ par défaut, non modifiée |
| **Dropout** | ACT | 0,1 dans les couches transformer ✅ | ✅ par défaut |
| **Objectif variationnel** (VAE, poids KL = 10) | ACT | régularise l'espace latent du « style » de geste ✅ | ✅ par défaut |
| **Écrêtage du gradient** | pi0.5, SmolVLA | norme max 1 (pi0.5), 10 (SmolVLA) ✅ | ✅ par défaut (stabilité plutôt que régularisation) |
| **Diversité des données** | enregistrement | 9 cases × ~10 épisodes, orientations variées | ✅ |

**Les transformations d'images** ✅ (valeurs par défaut de LeRobot 0.6.1) :

| Transformation | Plage | Intérêt |
|---|---|---|
| luminosité, contraste | ×0,8 à ×1,2 | lumière du labo qui varie |
| saturation | ×0,5 à ×1,5 | — |
| teinte | ±0,05 | — |
| netteté | ×0,5 à ×1,5 | mise au point des webcams |
| rotation et décalage | ±5°, ±5 % | **caméra pas tout à fait remise à sa place** |

⚠ L'augmentation est activée pour le modèle de geste. **Pas de variation de teinte ni de saturation pour
le YOLO qui juge les défauts de couleur**, sinon on lui apprend que « la couleur ne compte pas » (§16).

### 10.4 Le protocole de test sur le robot

- **Positions fixées :** une feuille avec les cases tirées pour chaque essai, les mêmes d'un modèle à
  l'autre.
- **Volume :** au moins 10 essais par forme.
- **Généralisation :** une ou deux cases **jamais utilisées à l'entraînement**.
- **Perturbation :** quelques essais où l'on passe la main devant une caméra, **loin du bras**, pour voir
  si le modèle s'affole (§5.8).
- **Réussite :** pièce posée dans la zone d'échange, bras revenu sans collision.
- **Notation :** menu 6 (réussi / échec) dans `robot_control_data/evaluations.csv`, échecs compris.
  L'énoncé demande la trace des essais ratés.

### 10.5 Un 7/10 n'est pas « 70 % » : l'intervalle de confiance

Le bilan (menu 6 → 2) affiche deux intervalles à 95 % ✅ (calculés par notre code) :
- **Wilson**, celui à citer : il reste juste avec peu d'essais ;
- **bootstrap** (rééchantillonnage, 10 000 tirages), la méthode d'abord retenue, montrée pour comparaison.

| Résultat | Wilson (à citer) | Bootstrap |
|---|---|---|
| 5/10 | 24–76 % | 20–80 % |
| 7/10 | **40–89 %** | 40–100 % |
| 9/10 | 60–98 % | 70–100 % |
| 10/10 | **72–100 %** | **100–100 %** ⚠ |
| 14/20 | 48–85 % | 50–90 % |
| 35/50 | 56–81 % | 58–82 % |
| 70/100 | 60–78 % | 61–78 % |

- **Pourquoi deux intervalles :** avec 10 essais, le bootstrap est trop étroit. À 10/10, il annonce
  « 100–100 % », comme si l'échec était impossible. Avec 50 essais ou plus, les deux méthodes
  concordent.
- **Le message pour la défense :** avec 10 essais, on ne peut pas départager deux modèles proches. On
  fait donc plus d'essais là où la décision compte.

**Le bagging** (plusieurs modèles moyennés), une fausse bonne idée pour le geste :
- 5 entraînements et 5 modèles à faire tourner en même temps, donc 5 fois le coût ;
- surtout, la **moyenne de deux gestes valides peut être absurde** : un modèle passe à gauche de
  l'obstacle, l'autre à droite, la moyenne fonce dedans ;
- pour YOLO, c'est défendable, mais un seul modèle bien validé suffira probablement.

### 10.6 Traçabilité

- **Configuration :** chaque modèle sur Hugging Face garde sa configuration complète (`train_config.json`).
- **Versions :** les jeux et les modèles sont versionnés sur Hugging Face, le code sur Git.
- **Journal d'expériences** (dans le rapport) : date, jeu, modèle, recette, étapes, coût, `eval_loss`
  finale, sauvegarde retenue, taux de réussite et intervalle.

### 10.7 MLOps : ce qui est déjà en place

| Besoin | Chez nous |
|---|---|
| Versionner données et modèles | Hugging Face : dépôts privés avec historique |
| Reproductibilité | versions figées (LeRobot 0.6.1, Python 3.12), graine `--seed=1000`, `train_config.json` dans chaque modèle, calibrations versionnées |
| Contrôle des données | vérification des jeux (index, moteurs, vidéos, statistiques) ; la préparation contrôle codecs et consignes |
| Suivi de l'entraînement | journal `loss` / `eval_loss` ; 5 sauvegardes envoyées sur Hugging Face |
| Évaluation | jeu de test, essais notés sur le robot, intervalle de confiance |
| Surveillance en service | le recalage des caméras (§13) détecte une scène qui a changé (dérive des entrées) ; bilan des essais |
| Boucle d'amélioration | correction au leader et clonage filtré (§12) |
| Tests du code | 158 tests automatiques (`pytest`) |
| Sécurité | garde-fou moteurs exigé avant tout mouvement du bras |

### 10.8 Pistes MLOps envisagées

| Piste | Statut | Pourquoi |
|---|---|---|
| Weights & Biases (courbes en ligne) | ⏸ | Pratique pour montrer les courbes au prof, mais demande un compte et une clé API sur le pod ; le journal suffit. Activer : `wandb login`, puis `--wandb.enable=true`. |
| MLflow, DVC | ❌ | Doublons : Hugging Face versionne déjà données et modèles (chaque jeu est un dépôt git), et LeRobot lit directement depuis Hugging Face ; DVC ajouterait un outil et un stockage sans rien apporter (re-discuté le 12 octobre). |
| Intégration continue (tests à chaque push, GitHub Actions) | ⏸ | Pas encore de dépôt distant ; à ajouter une fois sur GitHub. |
| Recherche d'hyperparamètres (Optuna, balayages) | ❌ | Chaque essai est un entraînement payant ; on suit les recettes documentées. |
| Validation croisée (k plis) | ❌ | k entraînements ; envisageable seulement pour YOLO. |
| Bagging / ensembles | ❌ geste · ⏸ YOLO | §10.5. |
| Évaluation en simulation (`lerobot-eval`) | ❌ | Pas de simulation de notre cellule. |
| Arrêt anticipé automatique | ❌ | N'existe pas dans LeRobot 0.6.1 ; on choisit la sauvegarde à la main. |
| Réglage du dropout ou du weight decay | ❌ | Un entraînement par essai ; valeurs par défaut des recettes. |
| Intervalle bootstrap seul | 🔁 Wilson + bootstrap | Trop étroit avec 10 essais, et « 100–100 % » à 10/10. |

---

## 11. Tester le modèle sur le bras

Menu **6 → 1** (`so101 test-model`) :
1. **Préparation :** garde-fou récent (menu 2), zone dégagée, main près de l'alimentation.
2. **Modèle :** on donne son nom, par exemple `Wall-E-Romo/pi05_formes_v1` ou une sauvegarde
   `…_step5160`. Le programme lit son type et ses caméras :
   - il **refuse** si le PC ne fournit pas les caméras attendues (modèle de l'ancienne installation) ;
   - il ajoute **le renommage des caméras** pour SmolVLA ;
   - pour un VLA, il **demande la consigne** (liste des formes ou texte libre).
3. **Matériel :** carte graphique si disponible, pi0.5 en **bfloat16**, **Real-Time Chunking** pour pi0.5
   et SmolVLA. pi0.5 est refusé sur processeur.
4. **Mode :** **1** = essais notés, **2** = correction au leader (§12).
5. **Essais :** pour chacun, placer la pièce, bras au repos, puis Entrée. Le bras agit **seul** pendant la
   durée choisie (40 s par défaut). On note **r** (réussi), **e** (échec) ou **a** (ne pas compter). Le
   taux et l'intervalle s'affichent.

**Bilan :** menu **6 → 2** (`so101 results`) : par modèle et par consigne, le taux de réussite avec les
deux intervalles.

✅ Les commandes `lerobot-rollout` générées (essais et correction) ont été passées au vrai programme : il
accepte toutes les options et ne s'arrête qu'à la connexion au bras (port fictif). Elles n'ont pas encore
tourné sur le bras.

### 11.1 Quel modèle sur quel PC

| | PC de Tim (8 Go, 32 Go de mémoire vive) | PC d'Arnaud (RTX 4060 portable, 8 Go) |
|---|---|---|
| ACT | ✅ | ✅ (même sur processeur) |
| SmolVLA | ✅ attendu ⚠ vitesse à mesurer | ✅ après installation de PyTorch CUDA |
| pi0.5 | ❌ trop juste (corrigé le 12 octobre : la carte a 8 Go, pas 12) | ❌ trop juste |

- **Installation :** PyTorch avec CUDA s'installe tout seul via `scripts/setup.ps1` si une carte NVIDIA est
  présente (✅ version 2.11.0 + CUDA 12.8 disponible pour Windows et Python 3.12).
- **Vitesse ⚠ :** un comparatif en ligne annonce ~0,5 s par décision pour pi0.5 sur A100. La 4070 sera
  plus lente, d'où le RTC.

### 11.2 Sécurité

- **Le bras bouge seul :** main près de l'interrupteur d'alimentation ; `Ctrl+C` dans le terminal pour
  arrêter.
- **Le Stäubli :** il ne doit pas travailler dans la zone d'échange pendant les essais.
- **Les premiers essais :** **sans pièce**, pour voir la trajectoire.

### 11.3 Préparer le PC de Tim (à la maison)

- **Compte :** Tim est connecté à Hugging Face (`Timdlz`, membre de `Wall-E-Romo`, jeton en écriture, un
  jeton par personne). La licence PaliGemma n'est plus nécessaire : elle ne servait qu'à pi0.5, écarté.
- **Téléchargement :** SmolVLA est léger (**≈ 0,9 Go** par sauvegarde ✅ mesuré sur Hugging Face, contre
  ~8 Go pour pi0.5). Un premier lancement du menu 6 le met en cache ; on peut annuler avant l'essai.

### 11.4 Pistes envisagées

| Piste | Statut | Pourquoi |
|---|---|---|
| Tester l'ancien `act_hexagone` | ❌ | Appris sur l'ancienne cellule ; le menu le refuse (caméras `trepied`/`statif`/`boite`). |
| pi0.5 sur processeur | ❌ | Beaucoup trop lent ; refusé par le menu. |
| Une seule sauvegarde testée | 🔁 2 ou 3 | La meilleure `eval_loss` ne garantit pas le meilleur geste. |
| Mesurer la mémoire et la vitesse de pi0.5 sur la 4070 **avant** de payer | ❌ (12 oct.) | Sans objet : pi0.5 est écarté (8 Go). À mesurer à la place : la mémoire et le temps par décision de **SmolVLA** sur la 4070, au premier essai du menu 6. |

---

## 12. Améliorer le modèle après les premiers tests

### 12.1 Correction au leader (DAgger), recommandé

Menu **6 → 1**, puis mode **2** (`lerobot-rollout --strategy.type=dagger`) :
1. Le modèle pilote le bras. Quand il se trompe, **Espace** met en pause, et le leader se place tout seul
   sur la position du follower.
2. **Tab** : on reprend la main avec le leader et on montre le bon geste. **Seule la correction est
   enregistrée**, comme un nouvel épisode.
3. **Tab** pour terminer la correction, **Espace** pour rendre la main au modèle, **Échap** pour finir.
4. Les corrections forment un nouveau jeu, avec les **mêmes réglages vidéo** que les démonstrations pour
   pouvoir les fusionner. On l'ajoute à la préparation, puis on réentraîne.

C'est la méthode la plus efficace : on enregistre **exactement** les situations où le modèle échoue.

### 12.2 « Renforcement léger » : l'humain donne la récompense

1. **Essais :** le modèle fait 30 essais seul. On les enregistre (`--strategy.type=episodic`) et on note
   chacun.
2. **Récompense :**
   - **réussi** = 1 : l'essai est **gardé** ;
   - **raté** = 0 : il est supprimé (`lerobot-edit-dataset --operation.type delete_episodes`) ou corrigé
     (§12.1).
3. **Réentraînement :** démonstrations + réussites + corrections.
4. **Mesure :** on remesure, pour une courbe « avant / après ».

En recherche, ça s'appelle du **clonage comportemental filtré par la récompense**, ou auto-imitation. Le
robot progresse à partir de **sa propre expérience**, sélectionnée par une récompense. Comptez **1 à
2 tours** dans nos délais : chaque tour est un entraînement.

### 12.3 Pistes envisagées

| Piste | Statut | Pourquoi |
|---|---|---|
| Correction au leader (DAgger) | ✅ | Intégrée au menu 6, mode 2. |
| Clonage filtré par la récompense | ✅ prévu | Après le premier modèle ; il manque seulement le tri des essais enregistrés. |
| **RA-BC** (« reward-aligned behavior cloning », présent dans LeRobot) | ⏸ | Un modèle de récompense (SARM) estime image par image si la tâche progresse, et l'entraînement pondère les bons moments. Il faut d'abord entraîner ce modèle de récompense : trop lourd pour nos délais. |
| **HIL-SERL** (renforcement en direct) | ❌ | Entraînement sur GPU pendant que le robot tourne, réglages délicats, beaucoup d'essais. Hors délais ; à citer. |
| Enregistrer des épisodes avec plusieurs pièces | ⏸ | Seulement si le masquage (§16.4) ne suffit pas. |

---

## 13. Les caméras : les remettre exactement en place

### 13.1 Pourquoi

Le modèle a appris **à partir des pixels**. Une caméra décalée lui montre un monde qu'il n'a jamais vu.
C'est pour ça que le premier modèle (table blanche) est devenu inutilisable.

### 13.2 Les références

Les fichiers `calibration/cameras/globale.jpg`, `gauche.jpg` et `droite.jpg` sont la **première image de
l'épisode 0 de `TRIANGLE_1`**, c'est-à-dire la scène sur laquelle le modèle s'entraîne. Ils sont
versionnés avec le code : **tous les PC comparent avec les mêmes images**.

### 13.3 Reconnaître et recaler

**Menu 3 → 1, reconnaissance automatique.**
- Chaque caméra branchée est comparée aux 3 références. Le programme en déduit laquelle est `globale`,
  `gauche` ou `droite`.
- La **webcam du portable est écartée**.
- Plus besoin de deviner les numéros, qui changent d'un PC à l'autre et à chaque rebranchement.
- ✅ Testé : les 3 vues sont bien attribuées, et la webcam du portable obtient un score de 0.

**Menu 3 → 2, recalage en direct.**
- Les **contours magenta** de la scène de référence sont dessinés sur l'image de chaque caméra. On bouge
  la caméra jusqu'à ce qu'ils se superposent au tapis, aux zones et à la boîte.
- Chaque vue affiche son décalage (px), sa rotation (degrés) et un statut **ok / proche / à corriger**.
  Le terminal dit quoi faire (« orientez la caméra un peu vers la droite »…).
- **Touches :** `o` change l'affichage (contours, mélange 50 %, direct), `q` quitte.
- **Le bras doit être en pose de repos.**

**La méthode :**
- des points caractéristiques (ORB) sont appariés entre l'image et la référence, puis une rotation et une
  translation sont ajustées par RANSAC ;
- les points sur ce qui a bougé (bras, main) sont écartés ;
- ✅ précision mesurée sur nos images : des décalages simulés jusqu'à 60 px et 5° sont retrouvés à
  **0,2 px et 0,05° près**.

**Les seuils :**
- **ok :** ≤ 15 px, ≤ 2°, échelle ±3 % ;
- **proche :** ≤ 30 px, ≤ 5°, échelle ±5 % ;
- **pourquoi ces valeurs :** l'augmentation couvre jusqu'à ~30 px et 5°. « ok » en est la moitié, « proche »
  reste dedans.
- **Une vue à la fois (12 octobre) :** le recalage n'ouvre qu'une caméra à la fois (au labo, `gauche` et
  `droite` restaient noires quand les 3 étaient ouvertes ensemble) ; **Entrée** valide la vue à l'œil,
  `n` la passe, et un bilan s'affiche à la fin.
- **Assoupli le 12 octobre :** les premiers seuils (5 px, 0,5°) étaient impossibles à atteindre à la main au
  labo. Sur la vue `globale`, la grille du tapis fait aussi sauter l'estimation d'environ un carreau
  (~40 px) d'une image à l'autre : se fier au mode « mélange » (touche `o`) et aux repères fixes (boîte,
  scotchs, pied du bras).

### 13.4 Mesures sur nos enregistrements

✅ Comparaison de la première image de chaque jeu avec la référence (`TRIANGLE_1`) :

| Jeu | globale | gauche | droite |
|---|---|---|---|
| `STAR_2` | ok | ok | ok |
| `HEX_1` | proche (dy +5 px, 0,5°) | **proche (+8 / −7 px)** | ok |

La caméra gauche a légèrement bougé entre l'hexagone et les deux autres formes. C'est faible et couvert
par l'augmentation, mais c'est la preuve qu'il faut **recaler à chaque session**.

### 13.5 Repères physiques

- **Repères au scotch :** sur la table et au sol, pour les pieds des statifs et du trépied.
- **Photos de l'installation :** sous plusieurs angles, avec un mètre visible. Elles serviront aussi au
  manuel d'intégration.
- **Nouvelles références :** les remplacer (menu 3 → 4 ou 5) seulement si la cellule est refaite
  **volontairement**, puis réenregistrer.

### 13.6 Pistes envisagées

| Piste | Statut | Pourquoi |
|---|---|---|
| Remettre les caméras « pile comme avant » à l'œil | ❌ | Impossible avec les anciens supports bricolés (boîtes, bouteille) : d'où le recalage chiffré. |
| Une caméra au-dessus de chaque zone (2 statifs) + trépied sur le côté | 🔁 | Étudiée avec la maquette 3D, mais le statif au-dessus de l'échange était dans la zone de passage du Stäubli. Retenu : une vue globale au-dessus et deux vues en diagonale. |
| Pas de vue du dessus (« statif + trépied ») | 🔁 | Proposée quand le matériel manquait. La vue globale a été ajoutée ensuite. Elle servira aussi aux coordonnées pour le P-Robo. |
| Fond blanc uni | ❌ | Le modèle doit apprendre dans la vraie cellule, avec ses zones. |
| Feuille blanche sous la zone d'alimentation (étoile verte sur tapis vert) | ⏸ | Pas nécessaire : l'étoile est vert menthe, plus claire que le tapis, et le tapis est mat. À reconsidérer si YOLO rate l'étoile. |
| Zones au scotch fin de couleur | 🔁 | Remplacées par le marqueur noir, qui se voit bien sur le vert. |
| Un PC qui filme, un autre qui pilote le bras | ❌ | Images et positions des moteurs décalées (deux horloges) ; à l'utilisation, le modèle a besoin des caméras sur le PC du bras ; réseau de l'école. |
| Configurer les numéros de caméras à la main | 🔁 reconnaissance automatique | Les numéros changent à chaque rebranchement. |
| Mode caméra Windows par défaut (Media Foundation) | 🔁 DirectShow + MJPG | ~30 s par caméra et images parfois absentes, contre ~7 s en tout. |
| Figer l'exposition et la balance des blancs des webcams | ⏸ | Les C310 règlent tout automatiquement, donc les couleurs peuvent varier. Important pour les défauts de couleur : à tester avec YOLO. |

---

## 14. Installer le PC de Tim (ou tout nouveau PC)

### 14.1 Installation

1. Installer **Python 3.12** (python.org, cocher « Add python.exe to PATH ») et **Git**.
2. Récupérer le dépôt (§14.4), puis, à la racine :
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
   .venv\Scripts\Activate.ps1
   hf auth login
   so101
   ```
   Le script installe tout, PyTorch avec CUDA si une carte NVIDIA est présente, et les calibrations des
   bras.
3. Menu **1, Installer ce PC** :
   - **calibrations** du dépôt ;
   - **ports :** reconnus par le numéro de série des adaptateurs, rien à faire ;
   - **caméras :** reconnues automatiquement ;
   - **moteurs :** la chaîne est testée.
4. Menu **2 → 3** (garde-fou), puis menu **4** (téléopération).

### 14.2 Ne jamais recalibrer sur un nouveau PC

- **Ce que fait la calibration :** elle traduit les « ticks » des moteurs en angles. Elle dépend de la pose
  tenue à la main ce jour-là et des butées atteintes.
- **Le problème :** une nouvelle calibration donne des angles **légèrement différents** pour la même
  position physique. Le modèle, qui a appris avec l'ancienne, viserait à côté : quelques degrés suffisent
  pour 1 à 2 cm au bout de la pince.
- **La solution :** ce sont **les mêmes bras physiques**. Il suffit de copier les fichiers, ce que fait le
  menu 1.
- **Seule exception :** un moteur remplacé ou un bras démonté. Il faut alors recalibrer **et**
  réenregistrer.

### 14.3 Ce qui est propre à chaque PC

- **Numéros COM :** retrouvés automatiquement par numéro de série.
- **Numéros des caméras :** reconnaissance automatique (menu 3 → 1).
- **Résultats et réglages locaux :** dans `robot_control_data/`, non versionné.

### 14.4 Le dépôt Git pour Tim

Le code est sur un dépôt GitHub **privé** : <https://github.com/arnvudl/wall-e> (branche `main`).
1. Arnaud invite Tim : page du dépôt → Settings → Collaborators → Add people.
2. Tim accepte l'invitation, puis clone :
   ```powershell
   git clone https://github.com/arnvudl/wall-e.git
   cd wall-e
   ```
3. Ensuite, **menu 9 → 8** (« Mettre à jour le programme », `git pull`) récupère les nouveautés.

⚠ Au début du projet, **github.com était inaccessible depuis le réseau utilisé** (échec d'un
`git clone`). Si c'est le réseau de l'école, faites le `clone` et les `push` depuis chez vous ou par
partage de connexion du téléphone.

### 14.5 Pistes envisagées

| Piste | Statut | Pourquoi |
|---|---|---|
| Recalibrer les bras sur le PC de Tim | ❌ | Angles différents, donc des modèles qui visent à côté (§14.2). |
| Passer le code par clé USB | ⏸ secours | GitHub privé est préféré : mises à jour avec `git pull`. |
| Fixer les ports COM en dur | ❌ | Windows change les numéros ; on utilise les numéros de série. |
| La machine Ubuntu prévue par l'école | ❌ | Toute l'équipe est sous Windows : scripts PowerShell. |
| Installer LeRobot depuis GitHub | 🔁 PyPI (0.6.1) | GitHub était bloqué sur le réseau. |

---

## 15. Enregistrer la dernière forme (vendredi)

1. **Avant :** menu 2 → 3 (garde-fou), puis menu 3 → 2 (**recaler** les caméras, bras au repos).
2. **Menu 5 :**
   - nom **`CERCLE_1`** ;
   - consigne proposée « Pick the circle and place it in the exchange zone », en ajoutant la couleur du
     cercle ;
   - Rerun : non.
3. **Volume :** ~100 épisodes, soit ~11 par case sur les 9 cases, en variant l'orientation de la pièce.
4. **Pendant :**
   - **1** = un épisode, **2** = stopper et sauvegarder, **d** = annuler un raté ;
   - un nouveau jeu utilise l'**encodage rapide** : la sauvegarde est quasi instantanée (✅ mesuré :
     0,1 s au lieu de ~15 s) ;
   - **quitter avec 3 tous les 10 à 15 épisodes**, puis relancer avec le même nom. ✅ Les fichiers des
     positions et de l'index ne sont finalisés qu'à la fermeture : un plantage avant peut rendre
     illisible toute la session.
5. **Après :** relire 2 ou 3 épisodes (menu 7 → 1), puis préparer les 4 formes ensemble (menu 7 → 2).

**Pistes envisagées**

| Piste | Statut | Pourquoi |
|---|---|---|
| Session guidée « 5 positions × 10 épisodes » | 🔁 | Remplacée par des positions variées, puis par les 9 cases (~10 épisodes chacune). |
| `lerobot-record` avec flèches et minuterie | 🔁 menu 1 / 2 / 3 | Demande de l'équipe : contrôle manuel et numéro d'épisode visible. |
| Un long enregistrement découpé ensuite | ❌ | LeRobot ne sait pas découper après coup ; le modèle apprend des gestes séparés. |
| Encoder les vidéos par lots de N épisodes | ❌ | ✅ Bug de LeRobot 0.6.1 : plantage à la fin de chaque lot et à l'arrêt (reproduit sur un jeu d'essai). |
| Encoder avec la carte graphique (`h264_nvenc`) | ❌ | ✅ Trop lent en continu (12,3 s pour 10 s d'images) et plantage `avcodec_open2`. |
| AV1 (réglage par défaut) | 🔁 H.264 `ultrafast` en continu | ✅ ~15 s d'attente par épisode, contre 0,1 s. |
| Rerun toujours affiché | 🔁 optionnel | Mémoire saturée (1 Go) et blocages ; images compressées quand on l'active. |
| Rerun à 3 images/s entre les épisodes | ❌ | Choix de l'équipe : garder 30. |
| Un seul jeu pour toutes les formes | 🔁 un jeu par forme | Permet de refaire une forme sans toucher aux autres ; on fusionne ensuite. |
| 50 épisodes par forme (doc LeRobot) | 🔁 ~100 | 9 cases × ~10 épisodes. |

---

## 16. Vision YOLO et plusieurs pièces à la fois

### 16.1 Le problème

Nos ~400 épisodes ont **une seule pièce** sur la table. Face à 3 pièces, un modèle de geste voit une scène
inconnue : il risque d'hésiter ou de viser entre deux pièces. C'est donc la **vision** qui choisit la
pièce.

### 16.2 YOLO : rapide d'abord, entraîné ensuite

**Test immédiat, sans entraînement :** YOLO-World et YOLOE (bibliothèque `ultralytics`) comprennent une
consigne en texte (« yellow hexagon ») et entourent ce qui correspond. Ils n'ont jamais vu nos pièces :
utile pour un premier aperçu, pas pour la version finale.

**YOLO entraîné sur nos pièces, sans annoter à la main :**
- **Images :** la première image de chaque épisode montre **une pièce seule**, sur une case connue, avec
  une forme connue (le nom du jeu).
- **Rectangles automatiques :** les caméras ne bougent pas. En comparant chaque image à la **table vide**,
  on trouve la pièce et on trace le rectangle tout seul. On obtient ~400 images annotées gratuitement.
- **Scènes à plusieurs pièces :** fabriquées par **copier-coller** de pièces découpées sur la table vide,
  une technique d'augmentation courante. Quelques vraies photos servent à vérifier (menu 8 → 1 en mode
  « scène », menu 8 → 3 pour annoter).
- **Pièces non conformes :** à photographier (menu 8 → 2), puisqu'elles sont absentes de nos épisodes.
- **Bonus P-Robo :** le même détecteur, avec le **quadrillage du tapis** comme règle (4 croisements
  connus), donne les positions en **cm**.

### 16.3 Seuils de confiance

YOLO donne un score de confiance par pièce. On le règle **en mesurant** sur des photos mises de côté,
pas au hasard. On propose trois zones (les chiffres ne sont que des exemples) :

| Confiance | Action |
|---|---|
| haute (ex. ≥ 0,7) | agir |
| moyenne (ex. 0,45–0,7) | regarder à nouveau : autre image, autre caméra |
| basse | ignorer |

**Les deux erreurs n'ont pas le même coût :** envoyer une pièce **défectueuse** au P-Robo est grave, en
jeter une bonne l'est moins. On exige donc une **confiance élevée pour « conforme »** ; dans le doute, on
met la pièce de côté.

### 16.4 Faire prendre UNE pièce parmi plusieurs

1. **Masquer les autres pièces** (astuce maison, à tester en premier).
   - On garde une image de la **table vide** par caméra. Avant de donner les images au modèle, on remplace
     les autres pièces (trouvées par YOLO) par le même morceau de table vide.
   - Le modèle voit **une seule pièce**, comme à l'entraînement : nos ~400 épisodes resservent tels quels.
   - À faire sur les 3 vues. Si la pince passe au-dessus d'une pièce masquée, elle est masquée aussi.
   - Les autres pièces restent **physiquement** là : risque de contact.
2. **Consigne par forme (VLA)** : « pick the green star ». S'il y a **deux étoiles**, la consigne ne
   suffit pas : YOLO choisit laquelle, et on masque l'autre.
3. **Commande vocale** (objectif final) : reconnaissance vocale → texte → consigne anglaise.

**Test gratuit à faire tôt :** poser 2 ou 3 pièces et regarder ce que fait le modèle actuel.

**Décision du 12 octobre : option A.** Plutôt que de masquer, on **donne au modèle la position (x, y)
de la pièce choisie** ; le masquage devient la solution de secours. Détail, coordonnées et premier essai
OpenCV : [roadmap-vision-tri.md](roadmap-vision-tri.md) §1 et §2.

**Décision du 12 octobre : enregistrer aussi des scènes à plusieurs pièces.** Plus la situation est
complexe, plus elle rapporte de points. On monte par niveaux :
1. pièces séparées (fait : `formes_v1`) ;
2. **plusieurs pièces dans l'alimentation**, une seule prise par épisode, la consigne nomme la forme ;
3. **pièces superposées** : on prend celle du dessus (l'orchestrateur la choisit).

Les niveaux 2 et 3 s'enregistrent **pendant** l'entraînement de `formes_v1`, puis entrent dans
`formes_v2`. Le masquage (point 1 ci-dessus) reste la solution de secours s'ils ne suffisent pas.

### 16.5 Pistes envisagées

| Piste | Statut | Pourquoi |
|---|---|---|
| Détection classique OpenCV (contours, couleurs) | ⏸ | Faisable en un jour, mais sensible au décor : rapporteurs imprimés, quadrillage. Bon point de comparaison. |
| Photos à l'iPhone | ❌ (sauf premiers essais) | Autres couleurs, netteté et angle que les webcams : un modèle appris dessus se trompe sur les images de webcam, surtout en couleur. |
| Trianguler avec les 3 caméras | ❌ | Inutile : chaque vue est une photo d'entraînement de plus. |
| 10 photos par forme | ❌ | Trop peu : par-cœur. Viser 20 à 30 positions par forme. |
| Annoter avec Paint | ❌ | Ne donne pas les coordonnées des rectangles → outil intégré (menu 8 → 3). |
| LabelImg ou CVAT | ❌ | Installation incertaine sur le réseau de l'école → outil intégré. |
| Bagging de plusieurs YOLO | ⏸ | Défendable (petit modèle), mais un seul YOLO bien validé suffira probablement. |
| Augmentation de teinte et de saturation pour YOLO | ❌ | Il doit juger les défauts de couleur. |
| Consigne avec la case | ❌ | Choix de l'équipe : consigne par forme. |
| Enregistrer des épisodes avec plusieurs pièces | ⏸ | Seulement si le masquage échoue. |
| Pièces entassées les unes sur les autres | ⏸ | V1 : pièces séparées. Question posée au prof (§20). |

---

## 17. Couche géométrique : poser précisément et donner les coordonnées

**La bibliothèque de LeRobot n'est pas utilisable chez nous.** ✅ `placo` n'existe **que pour Linux et
macOS** sur PyPI (version 0.10.1), et LeRobot 0.6.1 exige en plus une ancienne version (< 0.9.16).

**La solution maison :** pour des pièces posées à plat, c'est de la géométrie de lycée :
- **la base** : l'angle vers la pièce, `atan2(y, x)` ;
- **l'épaule et le coude** : un bras à deux segments dans un plan vertical, résolu par la loi des
  cosinus ;
- **le poignet** : calculé pour que la pince reste verticale ;
- **la rotation du poignet** : alignée avec l'orientation de la pièce, estimée par la vision.

**Étalonnage par mesures (rétro-ingénierie physique) :**
1. avec le leader, poser la pointe de la pince sur **10 à 15 croisements** du quadrillage (positions
   connues en cm) ;
2. le programme enregistre les angles des moteurs ;
3. un ajustement par **moindres carrés** donne les longueurs et décalages de **notre** bras ;
4. on vérifie sur des points non utilisés, ce qui donne la précision en cm.

Seuls `numpy` et `scipy` sont nécessaires.

**Usage prévu (une couche en plus, pas seulement un secours) :**
- le modèle appris **saisit** ; le mouvement calculé **dépose** à un emplacement précis de la zone
  d'échange ou de la poubelle ;
- le passage de l'un à l'autre se fait quand la pince est fermée sur la pièce (position du moteur de la
  pince) ;
- **pour le P-Robo :** la dépose est organisée, et les **coordonnées sont exactes**, puisque c'est nous
  qui choisissons l'emplacement ;
- **repère commun :** le quadrillage sert à la fois à la vision et au bras.

**Pistes envisagées**

| Piste | Statut | Pourquoi |
|---|---|---|
| Cinématique inverse de LeRobot (`placo`) | ❌ | Pas de version Windows ✅. |
| Compiler `placo` soi-même | ❌ | Toute une chaîne d'outils C++ (pinocchio) : trop lourd. |
| Modèle 3D officiel du bras (dépôt SO-ARM100) | ❌ | Sur GitHub, bloqué au labo ; l'étalonnage par mesures le remplace et colle à notre bras réel. |
| REA (« Reverse Engineer Anything ») | ❌ | Rétro-ingénierie de logiciels, rien à voir avec un bras robot ; macOS et Linux seulement. |
| Cinématique maison étalonnée | ✅ prévue | Windows, `numpy`/`scipy`, précision mesurée, facile à expliquer. |

---

## 18. Pièces non conformes

> Suite détaillée (règles de taille et de couleur, YOLO, poubelle, niveaux de difficulté) :
> [roadmap-vision-tri.md](roadmap-vision-tri.md).

- **Défauts (définis par le professeur le 12 octobre) :** pièce **plus grande**, **plus petite** ou
  **d'une autre couleur**.
- **Détection :** YOLO reconnaît **la forme**. Le reste se **mesure**, ce qui est simple, chiffrable et
  facile à justifier :
  - **taille** : surface de la pièce en cm² (caméra globale fixe, le quadrillage donne l'échelle),
    comparée à la taille attendue pour la forme ;
  - **couleur** : teinte mesurée sur la pièce, comparée à la couleur attendue (hexagone jaune, étoile
    verte, triangle rouge, cercle orange).
- **Geste vers la poubelle (décision du 12 octobre) : appris, pour les 4 formes.** ~25 à 30 épisodes par
  forme, consigne « Pick the defective <forme> and place it in the trash » (sans couleur : la couleur peut être le défaut), en variant les défauts. Chaque
  forme doit apparaître **avec les deux destinations** : sinon le modèle apprend « étoile = échange » au
  lieu de lire la consigne. Une pièce plus grande ou plus petite se saisit un peu différemment : ces
  épisodes l'apprennent aussi.
- **Données :** photographier les pièces défectueuses (menu 8 → 2), absentes de nos épisodes.
- **Dépose calculée (V3) :** elle reste prévue pour poser précisément dans la zone d'échange et donner
  les coordonnées au P-Robo ; la poubelle, elle, passe par le geste appris.

**Pistes envisagées**

| Piste | Statut | Pourquoi |
|---|---|---|
| Un entraînement séparé avec seulement des pièces non conformes, « vers la poubelle » (idée de départ) | 🔁 ⏸ (12 oct.) | Avec la dépose calculée, la destination change mais pas le geste. Il redeviendrait utile si une pièce déformée demande une autre prise. Décision du 12 octobre : pas avant d'avoir testé le geste de base sur les 4 formes. |
| Laisser le modèle de geste juger les défauts | ❌ | §4 : il n'a vu que des pièces conformes. |
| Contrôle de teinte en plus de YOLO | ✅ (12 oct.) | Retenu, avec la mesure de taille : ce sont exactement les défauts définis par le professeur. |
| YOLO entraîné à reconnaître « conforme / défaut » | ❌ | La taille est relative (plus grand que quoi ?) : une mesure en cm est plus fiable et s'explique mieux. |
| Poubelle seulement sur 1 ou 2 formes | ❌ | Le modèle associerait la forme à la destination au lieu de lire la consigne. |

---

## 19. Ce qu'on a appris en route

| Problème rencontré | Cause | Solution retenue |
|---|---|---|
| Plantage à l'encodage « tous les 11 épisodes » | ✅ **bug de LeRobot 0.6.1** : l'encodage groupé plante sur un nouveau jeu (reproduit sur un jeu d'essai) | ne pas l'utiliser |
| ~15–20 s d'attente après chaque épisode | encodage vidéo après l'épisode | ✅ encodage **pendant** l'épisode en H.264 `ultrafast` : 10 s d'images en 10,2 s, sauvegarde en 0,1 s |
| Encodeur de la carte graphique | trop lent en continu (12,3 s pour 10 s), plantage `avcodec_open2` | encodeur processeur |
| Rerun qui sature ou se fige | 3 vidéos brutes à 30 i/s | affichage optionnel, images compressées |
| Dossier créé dans des sous-dossiers | nom avec des `/` (`HEX_YELLOW_10/5/2026`) | noms nettoyés (lettres, chiffres, `_`, `-`) |
| Mauvaise consigne partout | valeur par défaut du menu | le menu la demande ; la préparation la corrige |
| Garde-fou qui bloquait à tort | balayage complet (bras qui se cogne lui-même), puis petit mouvement trop faible contre la gravité | petit mouvement autour de la pose ; il vérifie que le moteur répond (≥ 20 ticks), plus la calibration |
| Moteurs « absents » au premier essai | premier échange série raté | 3 tentatives automatiques |
| Le prof ne pouvait pas publier le modèle | jeton en **lecture seule** | jeton en **écriture** |
| `act_hexagone` public | LeRobot crée le dépôt en public par défaut ✅ | `--policy.private=true` dans toutes les commandes |
| Entraînement multi-jeux | ✅ désactivé dans LeRobot 0.6.1 | fusion |
| Fusion refusée | ✅ AV1 et H.264 mélangés | réencodage de la copie AV1 |
| SmolVLA refuse nos caméras | ✅ il attend `camera1/2/3` | `--rename_map` |
| pi0.5 ne démarre pas | ✅ tokenizer PaliGemma restreint (403) | accepter la licence ; jeton adapté |
| Installation sur Runpod | ✅ Python 3.11 dans l'image, LeRobot exige 3.12 | `uv venv --python 3.12` |
| Entraînement sous Windows | ✅ lien symbolique refusé (erreur 1314) | Mode développeur, ou Linux |
| Données perdues en cas de plantage | ✅ fichiers finalisés seulement à la fermeture | quitter avec 3 régulièrement |
| `placo` | ✅ pas de version Windows | cinématique maison |
| Caméra gauche décalée de ~10 px entre deux sessions | ✅ mesuré | recalage à chaque session (menu 3 → 2) |
| « 100–100 % » à 10/10 dans le bilan | bootstrap trop étroit avec peu d'essais | intervalle de Wilson affiché en premier |
| 6 sauvegardes au lieu de 5, dont 2 presque identiques | LeRobot sauvegarde aussi toujours la dernière étape ✅ | intervalle de sauvegarde qui tombe pile sur la fin |
| Disque du pod trop petit (80 Go conseillés au départ) | ~9–10 Go par sauvegarde pi0.5 ⚠, toutes gardées ✅ | 150 Go ; sauvegardes envoyées sur Hugging Face |

---

## 20. Risques et questions ouvertes

**Risques :**
- **Accès PaliGemma** : sans objet depuis que pi0.5 est écarté (12 octobre).
- **Budget Runpod :** SmolVLA a coûté ≈ 9,76 $ (§7.1), dont ≈ 1,7 $ de pod laissé allumé. Un nouvel
  entraînement (`formes_v2`, corrections) se paie : prévoir le crédit et **Terminate dès la fin**.
- **Vitesse de SmolVLA sur la 4070** ⚠ non mesurée (carte de 8 Go). Si c'est trop lent même avec RTC →
  ACT.
- **Coût réel** ±50 % → mesurer au début, s'arrêter si ça dérape.
- **Quota Hugging Face** : 100 Go privés → supprimer les sauvegardes inutiles après le choix.
- **Réseau de l'école** (GitHub, gros téléchargements) → préparer depuis la maison.
- **Caméras déplacées** entre l'enregistrement et les tests → recaler (menu 3 → 2) à chaque session.
- **Calibration refaite par erreur** → les modèles visent à côté ; la calibration du dépôt fait foi.
- **Étoile verte sur tapis vert** : contraste plus faible ; à surveiller dans les résultats par forme.
- **Une main ou un objet dans le champ pendant que le bras agit seul** : situation jamais vue par le
  modèle → règle de sécurité, test de perturbation, limite de vitesse possible (§5.8).
- **Statistiques de quantiles :** LeRobot les agrège de façon approchée lors de la fusion. C'est son
  comportement normal ; à garder en tête si pi0.5 se comporte bizarrement aux extrêmes.

**Réponses du professeur (12 octobre) :** défaut = plus grand, plus petit ou autre couleur ; pièces
séparées **et** superposées, plus la situation est complexe, plus il y a de points.

**Questions pour le professeur (lundi) :**
1. La démo finale comporte-t-elle des **pièces entassées** (énoncé général), ou seulement des pièces
   séparées à des positions aléatoires (énoncé IA) ?
2. Le plan **pi0.5 (Runpod) + ACT (serveur de l'école)** et la comparaison sont-ils acceptés ? Peut-on
   entraîner pi0.5 sur le serveur de l'école (≥ 24 Go par carte) ?
3. Quel format pour le protocole TCP/IP ? À rédiger avec le P-Robo **avant** de développer la zone
   d'échange.
4. Combien d'essais par forme pour l'évaluation finale ?

---

## 21. Le programme et son menu

`so101`, sans argument :

```
 PRÉPARER
  1. Installer ce PC (première fois)        calibrations du dépôt, ports, caméras, moteurs
  2. Test moteurs                           1 chaîne follower, 2 chaîne leader, 3 garde-fou
  3. Caméras                                1 reconnaître, 2 recaler, 3 voir en direct,
                                            4 / 5 remplacer les références
 UTILISER
  4. Téléopération
  5. Enregistrer des démonstrations         nom, consigne, Rerun ; puis 1 / 2 / d / 3
  6. Tester un modèle                       1 essais notés ou correction au leader, 2 bilan
 DONNÉES ET MODÈLES
  7. Données et entraînement                1 relire, 2 préparer, 3 envoyer, 4 commandes d'entraînement
  8. Vision : photos et annotation          1 pièces conformes, 2 non conformes, 3 annoter
  9. Avancé                                 1 ports, 2-3 IDs moteurs, 4-5 calibration, 6 calibrations
                                            du dépôt, 7 caméras à la main, 8 mise à jour
  h. Aide   q. Quitter
```

Chaque entrée affiche la commande équivalente (`so101 …`), utilisable directement :

| Commande | Rôle |
|---|---|
| `so101 install` | installer un PC |
| `so101 motors --id …` / `so101 check --id …` | chaîne de moteurs / garde-fou |
| `so101 cameras --auto` / `--align` / `--references-from NOM` / `--capture-references` | caméras |
| `so101 rec --follower-id … --leader-id … --name … --task …` | enregistrer |
| `so101 prepare` / `so101 push` / `so101 train-commands` | données et entraînement |
| `so101 test-model --follower-id … --leader-id …` / `so101 results` | tester et bilan |
| `so101 photo --state defaut_couleur` / `so101 annotate` | vision |
| `so101 calibrations [--force]` / `so101 update` | calibrations du dépôt / mise à jour |

**Pistes envisagées pour le programme**

| Piste | Statut | Pourquoi |
|---|---|---|
| Lancer les commandes LeRobot en sous-processus pour tout | 🔁 | On appelle LeRobot directement en Python : le garde-fou a besoin de lire les moteurs bas niveau, ce que les commandes ne permettent pas. |
| Scripts d'installation Linux | ❌ | Toute l'équipe est sous Windows. |
| Garde-fou par balayage complet de chaque articulation | 🔁 petit mouvement | Les articulations sont couplées : le bras se cognait lui-même et le moteur de l'épaule passait en surcharge. |
| `lerobot-find-port` à chaque session | 🔁 numéros de série | Les ports COM changent ; les numéros de série, non. |
| Entrées « Tout enchaîner », « Contrôle clavier », « Garde-fou complet » | ❌ retirées | Doublons ou risques pour le bras ; commandes encore disponibles à la main. |
| Menu pensé pour un seul PC | 🔁 | Réorganisé pour tout PC : installation guidée, ports et caméras retrouvés automatiquement, calibrations du dépôt. |

---

## 22. Glossaire

- **Épisode** : une démonstration complète, du repos au repos.
- **Paquet d'actions (action chunk)** : la suite de mouvements prédite en une fois.
- **VLA** : modèle vision-langage-action, qui comprend une consigne en texte.
- **Expert d'action** : la partie d'un VLA qui produit les mouvements.
- **Affinage (fine-tuning)** : adapter un modèle pré-entraîné à nos données.
- **LoRA** : affinage par petites matrices ajoutées. QLoRA : la même chose avec un modèle en 4 bits, non
  pris en charge par LeRobot.
- **Époque / étape / lot** : un passage sur les données / une mise à jour / les images traitées ensemble.
- **Taux d'apprentissage (« le pas »)** : la taille des corrections à chaque étape.
- **Validation / test** : données mises de côté pour suivre l'entraînement / pour le chiffre final.
- **Régularisation** : tout ce qui freine l'apprentissage par cœur (augmentation, couches gelées,
  entraînement court, pénalité sur les poids, dropout…).
- **Augmentation** : petites variations aléatoires des images à l'entraînement.
- **Weight decay** : pénalité qui pousse les poids du modèle à rester petits.
- **Dropout** : désactivation aléatoire de neurones pendant l'entraînement.
- **Intervalle de Wilson / bootstrap** : deux façons d'estimer l'incertitude d'un taux de réussite.
- **Bagging** : moyenne de plusieurs modèles entraînés sur des tirages différents.
- **DAgger** : l'humain corrige le modèle pendant qu'il agit ; les corrections deviennent des données.
- **RTC (Real-Time Chunking)** : calculer le paquet suivant pendant l'exécution du précédent.
- **bfloat16** : nombres sur 16 bits au lieu de 32 : deux fois moins de mémoire.
- **Tokenizer** : découpe la consigne en morceaux que le modèle comprend.
- **Accès restreint (gated)** : modèle téléchargeable seulement après acceptation d'une licence.
- **Pod (Runpod)** : machine louée avec GPU. Stop = arrêtée (volume encore facturé) ; Terminate =
  supprimée.

---

## 23. Sources

- LeRobot, guide matériel (mémoire et temps par modèle) : <https://huggingface.co/docs/lerobot/en/hardware_guide>
- LeRobot, pi0.5 (recettes, `pretrained_path`, quantiles, VLM gelé « at some cost in success rate ») : <https://huggingface.co/docs/lerobot/pi05>
- LeRobot, SmolVLA (affinage, 50 épisodes) : <https://huggingface.co/docs/lerobot/smolvla>
- LeRobot, PEFT / LoRA : <https://huggingface.co/docs/lerobot/peft_training>
- SmolVLA, billet Hugging Face : <https://huggingface.co/blog/smolvla>
- Entraînement pi0.5 sur SO-101 publié (RTX 4090, 22 Go, 2 h 46) : <https://huggingface.co/ViVi-AI/pi05_so101_pick_place>
- PaliGemma (licence à accepter) : <https://huggingface.co/google/paligemma-3b-pt-224>
- Real-Time Chunking (Physical Intelligence) : <https://physicalintelligence.company/research/real_time_chunking>
- Runpod, stockage des pods : <https://docs.runpod.io/pods/overview>
- Runpod, prix du stockage : <https://docs.runpod.io/pods/storage/types>
- Image Runpod PyTorch 2.8 (Python 3.11) : <https://www.runpod.io/articles/guides/pytorch-2-8-cuda-12-8>
- Hugging Face, limites de stockage (100 Go privés gratuits) : <https://huggingface.co/docs/hub/storage-limits>
- SARM / RA-BC : <https://arxiv.org/abs/2509.25358>
- FLUX 3 (Black Forest Labs, juillet 2026) : <https://datanorth.ai/news/black-forest-labs-releases-flux-3>
- FluxVLA Engine : <https://arxiv.org/pdf/2609.17210>
- Comparatifs VLA 2026 : <https://www.roboticscenter.ai/vla-models/best-2026>, <https://particula.tech/blog/openvla-vs-pi0-vs-smolvla-vs-groot-n1>
- Affiner SmolVLA sur SO-101 (OpenELAB) : <https://openelab.io/blogs/learn/how-to-fine-tune-smolvla-on-so-101-with-lerobot>
