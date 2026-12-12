# ADR-006 : Direction artistique du site de présentation

- **Statut :** accepté. Décisions prises par Arnaud les 08/12 et 09/12, consignées le 09/12.
- **Périmètre :** `presentation/` uniquement, sur la branche `feat/presentation`.

## Contexte

Le site était sur fond graphite et montrait un film Blender très réaliste en six étapes, sur fond noir. Pour Arnaud, ce réalisme est justement le problème : il faut viser autre chose. La référence est serverobotics.com : un objet par écran, des images fixes de studio plutôt qu'un film, et un défilement doux.

Le site sert de vitrine : il doit d'abord donner envie, puis présenter le contexte du cours, puis la partie technique. Il ne vend rien.

## Décisions

1. **Fond blanc.** Le rouge signal `#ef2b2d` est retiré.
2. **Couleurs :**
   - saumon `#ffc3a3` pour les surfaces, les traits, et comme surligneur derrière un texte en encre `#08090a` ;
   - terracotta `#bb531b` pour le texte en couleur, les liens et les étiquettes ;
   - `#df6220` pour les grands titres et les gros chiffres ;
   - `#ee9266` pour le côté humain de la fresque uniquement (`--human-art`).
3. **Le héros est Wall-E,** la cellule de Tim et Arnaud : le SO-101 avec la pince V90. Romo appartient à Pierre et n'apparaît qu'au moment où la pièce lui est passée.
4. **Ouverture :** la fresque de Michel-Ange déjà présente (`adam.js`). Pas de photo de main.
5. **Matières réelles :**
   - bras blanc mat, moteurs noirs mats, pince noire mate ;
   - lumière placée là où il faut, avec une ombre douce au sol ;
   - aucune pièce inventée.
6. **Accueil sans film.** La section film sur fond noir (« Étape 1 sur 6 » à « Étape 6 sur 6 ») est remplacée par un parcours en images fixes, sur fond blanc :
   - une vue éclatée de la cellule ;
   - un trait saumon qui suit le vrai trajet de la pièce ;
   - les étapes (voir, choisir, prendre, déposer, échanger avec Romo) en images fixes et douces.
7. **Ordre des pages :** accueil d'abord, puis contexte du cours, puis technique. Les cellules 3D d'Andrej restent dans la partie technique, en images fixes et douces.
8. **Textes en dernier,** réécrits avec le skill `anti-slop-copywriting`.

## Alternatives écartées

- **Fond noir avec lumière de contour :** proposé par Werner, refusé par Arnaud.
- **Photo d'une vraie main assemblée avec la pince :** refusée, on garde la fresque.
- **Garder le film réaliste :** c'est précisément ce qu'Arnaud veut quitter.

## Conséquences

- Le film AVIF de 330 images et son rendu ne servent plus sur l'accueil. On les garde dans le dépôt tant qu'Arnaud ne demande pas de les supprimer.
- Dans `so101.glb`, les moteurs noirs sont presque entièrement cachés par les supports blancs : peu de noir visible sans modifier le modèle.
- Les poses du bras dans les images doivent venir de poses enregistrées quand c'est possible, et être signalées sinon.

## Fait au 09/12

- Palette blanche, surligneur et terracotta : commits `70c432c` et `d6bf06c`.
- Fresque en orange plus soutenu : commit `f792b94`.
- Rendu test de Wall-E sur blanc : `tools/render-walle.py`.
- **Reste à faire :**
  - remplacer le film (point 6) ;
  - parcours de l'accueil ;
  - textes.
