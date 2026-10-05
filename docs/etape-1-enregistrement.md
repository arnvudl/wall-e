# Étape 1 — Apprendre au bras à prendre une pièce conforme

> **Note (octobre 2026)** : document de la première étape (installation table blanche). L'enregistrement se fait désormais par le menu 5 du programme, avec l'encodage rapide ; la suite (préparation, entraînement, tests) est dans [roadmap-entrainement.md](roadmap-entrainement.md).

## Objectif

Obtenir un premier modèle qui, **sans le bras leader**, prend une pièce
conforme posée dans la zone d'alimentation et la dépose dans la zone
d'échange.

On commence volontairement petit :

- **une seule forme** (par exemple le triangle), **uniquement des pièces
  conformes** ;
- **une pièce à la fois** dans la zone d'alimentation ;
- un emplacement de dépose fixe dans la zone d'échange.

**Critère de réussite du jalon :** le bras réussit au moins 7 saisies-déposes
sur 10, la pièce étant posée à des positions déjà vues pendant l'enregistrement.
Ensuite seulement, on ajoute les autres formes, puis les positions nouvelles,
puis les défauts (vers la poubelle).

## Ce qu'on enregistre (ce ne sont pas juste des vidéos)

Chaque démonstration s'appelle un **épisode**. Pendant un épisode, un opérateur
bouge le bras **leader** à la main et le **follower** reproduit le geste.
`lerobot-record` enregistre environ 30 fois par seconde, en même temps :

- l'image de **chaque caméra** (les trois vues sont synchronisées dans la même
  boucle) ;
- les angles des 6 moteurs du **follower** (où est le bras) ;
- les angles du **leader** (ce que l'opérateur demande au bras de faire).

Le modèle (ACT) apprend ensuite une seule chose : « avec ces images et le bras
dans cette position, quels sont les prochains mouvements ». Il n'y a aucune
coordonnée ni calcul 3D à fournir : il apprend directement depuis les pixels.

**Conséquence importante :** les caméras ne doivent plus jamais bouger entre
l'enregistrement et l'utilisation du modèle. Une caméra déplacée rend les
enregistrements inutilisables.

## 1. Préparer la cellule (avant d'allumer quoi que ce soit)

- [ ] Identifier le modèle des webcams (écrit sur l'étiquette du câble, près de
      la prise USB).
- [ ] Placer les caméras selon la maquette 3D (trépied en bout de table,
      statif sur le côté de l'alimentation, troisième caméra optionnelle).
- [ ] **Serrer toutes les fixations** et marquer au scotch la position au sol
      du trépied, du statif et de la table.
- [ ] Brancher chaque caméra sur **un port USB différent du PC** (trois webcams
      sur le même hub saturent souvent la bande passante).
- [ ] Délimiter au scotch la zone d'alimentation, la zone d'échange et
      l'emplacement de dépose.
- [ ] Marquer au scotch **5 positions de départ** pour la pièce dans la zone
      d'alimentation (numérotées 1 à 5).
- [ ] Éclairage : lumière constante, fermer les stores si le soleil tape sur la
      table. Pas de passage de personnes dans le champ pendant l'enregistrement.

## 2. Vérifier le bras

Activer l'environnement, puis vérifier les deux chaînes de moteurs :

```powershell
.venv\Scripts\Activate.ps1
so101 motors --id mon_bras_follower
so101 motors --id mon_bras_leader --leader
```

Les 6 moteurs doivent être `OK` sur les deux bras. Les calibrations existent
déjà (`mon_bras_follower`, `mon_bras_leader`) : ne pas les refaire, sinon les
enregistrements déjà faits ne correspondent plus.

Retrouver les ports si besoin :

```powershell
lerobot-find-port
```

Dans la suite, remplacer `COMX` par le port du follower et `COMY` par celui du
leader.

## 3. Trouver les caméras

```powershell
lerobot-find-cameras opencv
```

La commande liste les caméras détectées avec leur **index** (0, 1, 2…) et
enregistre une image de chacune dans `outputs/captured_images`. Ouvrir ces
images pour savoir quel index correspond à quelle caméra. Attention : la
webcam intégrée du portable apparaît aussi dans la liste.

Les index peuvent changer après un redémarrage ou un rebranchement :
**refaire cette vérification au début de chaque session.**

## 4. Tester la téléopération avec les trois vues

Nommer les caméras selon leur rôle (`trepied`, `statif`, `boite`) et remplacer
les index par ceux trouvés à l'étape 3 :

```powershell
lerobot-teleoperate --robot.type=so101_follower --robot.port=COMX --robot.id=mon_bras_follower --robot.cameras="{ trepied: {type: opencv, index_or_path: 1, width: 640, height: 480, fps: 30}, statif: {type: opencv, index_or_path: 2, width: 640, height: 480, fps: 30}, boite: {type: opencv, index_or_path: 3, width: 640, height: 480, fps: 30} }" --teleop.type=so101_leader --teleop.port=COMY --teleop.id=mon_bras_leader --display_data=true
```

`--display_data=true` affiche les trois flux et les positions des moteurs en
direct. Vérifier que :

- les trois vues s'affichent sans figer ;
- la pièce et la pince sont visibles pendant tout le geste sur au moins deux
  vues ;
- la cadence annoncée à la fin est proche de 30 Hz.

Si une caméra fige ou si la cadence s'effondre, la brancher sur un autre port
USB. En dernier recours, passer à deux caméras.

## 5. Le geste à répéter

Un épisode = un geste complet, toujours le même :

1. **Départ** : bras en position de repos, pièce sur une des 5 positions.
2. Aller au-dessus de la pièce.
3. Descendre, fermer la pince.
4. Remonter.
5. Aller au-dessus de l'emplacement de dépose.
6. Descendre, ouvrir la pince.
7. **Revenir en position de repos.**

Règles pour de bonnes démonstrations :

- même vitesse, même trajectoire, pas d'hésitation ;
- un geste raté (pièce lâchée, collision) se **refait** : ne jamais le garder ;
- varier légèrement l'orientation de la pièce d'un épisode à l'autre ;
- **10 épisodes par position × 5 positions = 50 épisodes** (conseil de la
  documentation LeRobot pour un premier essai).

## 6. Enregistrer

```powershell
lerobot-record --robot.type=so101_follower --robot.port=COMX --robot.id=mon_bras_follower --robot.cameras="{ trepied: {type: opencv, index_or_path: 1, width: 640, height: 480, fps: 30}, statif: {type: opencv, index_or_path: 2, width: 640, height: 480, fps: 30}, boite: {type: opencv, index_or_path: 3, width: 640, height: 480, fps: 30} }" --teleop.type=so101_leader --teleop.port=COMY --teleop.id=mon_bras_leader --display_data=true --dataset.repo_id=helmo-ia/so101_triangle_good --dataset.single_task="Prendre le triangle et le poser dans la zone d'échange" --dataset.num_episodes=10 --dataset.episode_time_s=25 --dataset.reset_time_s=15 --dataset.push_to_hub=false
```

- `num_episodes=10` : une série de 10 épisodes, soit une position de départ.
- `episode_time_s=25` : durée maximale d'un épisode. Terminer plus tôt avec la
  flèche droite.
- `reset_time_s=15` : temps pour remettre la pièce sur la position suivante.
- `push_to_hub=false` : le jeu de données reste sur le PC (le réseau de l'école
  bloque une partie d'Internet).

Touches pendant l'enregistrement (terminal au premier plan) :

| Touche | Effet |
|---|---|
| Flèche droite ou `n` | terminer l'épisode maintenant et passer à la suite |
| Flèche gauche ou `r` | annuler l'épisode en cours et le refaire |
| Échap ou `q` | arrêter la session et sauvegarder |

**Ajouter des épisodes au même jeu de données** (position suivante) : relancer
exactement la même commande avec `--resume=true`. `num_episodes` compte alors
les épisodes **à ajouter**, pas le total.

Tenir un journal (même un fichier texte) : date, position, nombre d'épisodes
gardés et ratés, remarques. L'énoncé demande de garder la trace des essais,
y compris ceux qui échouent.

## 7. Que deviennent les enregistrements

Le jeu de données est écrit dans :

```
%USERPROFILE%\.cache\huggingface\lerobot\helmo-ia\so101_triangle_good\
```

Il contient les angles des moteurs (fichiers de données) et **une vidéo par
caméra et par épisode**. Ensuite :

1. **Relire les épisodes** pour repérer les ratés :

   ```powershell
   lerobot-dataset-viz --repo-id helmo-ia/so101_triangle_good --episode-index 0
   ```

2. **Copier le dossier sur le serveur GPU de l'HELMo** (clé USB, `scp`, ou
   partage réseau selon ce que le serveur permet).

3. **Entraîner ACT sur le serveur** (plusieurs heures : à lancer le soir) :

   ```bash
   lerobot-train --dataset.repo_id=helmo-ia/so101_triangle_good --policy.type=act --policy.device=cuda --policy.push_to_hub=false --output_dir=outputs/train/act_triangle_good --job_name=act_triangle_good
   ```

4. **Rapatrier le modèle entraîné** sur le PC du labo et le tester sur le bras
   (commande détaillée à l'étape suivante).

5. **Réutiliser les images pour la vision** : les vidéos des épisodes servent
   aussi de données pour entraîner la détection et la classification des
   pièces. Chaque épisode enregistré sert donc deux fois.

## Pièges connus

- **Caméra qui bouge** après le début des enregistrements : tout est à refaire.
- **Index de caméra qui change** après un rebranchement : toujours revérifier
  avec `lerobot-find-cameras opencv`.
- **Surcharge d'un moteur** : ne pas forcer le bras contre la table ni contre
  lui-même. Pour descendre l'épaule, déplier d'abord le coude.
- **Câble USB ou d'alimentation tiré** en bougeant le bras : fixer les câbles.
- **Recalibrer un bras** en cours de route change la correspondance entre les
  angles enregistrés et les vrais mouvements : ne le faire qu'avant de
  commencer, ou recommencer les enregistrements.

## Suite

1. Tester le modèle sur le bras et mesurer le taux de réussite (jalon ci-dessus).
2. Ajouter les autres formes conformes.
3. Ajouter des positions de départ nouvelles.
4. Ajouter les pièces défectueuses et la dépose en zone poubelle.

## Avec le menu (`so101`)

Les commandes de ce guide sont regroupées dans le menu `so101` :

1. **Configuration → Configurer les caméras** : détecte les webcams et mémorise quel index est quelle vue.
2. **Mode Photo** : les caméras en direct côte à côte. ESPACE = une photo par caméra, rangée dans
   `photos/<forme>_<état>/`. `f` change de forme, `e` change d'état (bon / défaut couleur / défaut déformation).
   Deux types de photos : `m` bascule entre **pièce seule** (rangée par forme/état, pour des premiers tests) et
   **scène** (plusieurs pièces en désordre, `photos/scene/`, à annoter ensuite avec des rectangles). L'énoncé
   demande de gérer plusieurs pièces à positions aléatoires : la scène est le cas principal. Visez 20 à 30 positions par forme.
3. **Pick and Place** : session guidée, 5 positions × 10 épisodes. La première série crée le jeu de données,
   les suivantes le reprennent. Un journal est tenu dans `robot_control_data/journal.txt`.

Les caméras ne servent qu'à un mode à la fois : Photo puis Pick and Place, sans les déplacer entre les deux.

**Annoter (menu 5)** : ouvre chaque photo de `photos/scene/`. On trace un rectangle autour de chaque pièce à la souris, on choisit sa forme avec 1 à 4 (1=triangle, 2=cercle, 3=hexagone, 4=étoile), `u` annule, ESPACE enregistre et passe à la suivante, `q` quitte. Les rectangles sont sauvegardés à côté de chaque photo (`.txt`, format YOLO).
