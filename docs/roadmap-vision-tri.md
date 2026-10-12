# Feuille de route — vision, pièces non conformes et poubelle

Pôle IA · état au **12 octobre 2026** · complète [roadmap-entrainement.md](roadmap-entrainement.md)
(le geste appris) et [architecture.md](architecture.md) (les schémas). Mêmes conventions : ✅ vérifié,
📖 documenté, ⚠ estimation ; pistes ✅ retenue, 🔁 remplacée, ⏸ plus tard, ❌ écartée.

---

## 0. En bref

- **Le problème posé par le professeur :** une pièce conforme en (x₁, y₁), une non conforme en (x₂, y₂),
  d'autres encore… La vision sait lesquelles sont bonnes, mais **comment le bras sait-il aller chercher la
  pièce n° 2 plutôt que la n° 1 ?**
- **La réponse (option A) :** l'orchestrateur **donne au modèle de geste la position (x, y) en cm de la
  pièce choisie**, en plus des images et des angles des moteurs. Le modèle a appris « va chercher la pièce
  qui est là ». Les positions d'entraînement se calculent **automatiquement** sur nos enregistrements.
- **Qui fait quoi :**
  - **YOLO** : trouve chaque pièce et sa forme, même collée ou superposée à une autre ;
  - **OpenCV** : mesure, pour chaque pièce, la **position en cm**, la **taille** et la **couleur** ;
  - **l'orchestrateur** (Python) : juge conforme / non conforme, choisit la pièce, écrit la consigne,
    transmet la position ;
  - **SmolVLA** : fait le geste vers la zone d'échange ou la poubelle.
- **Défauts (définis par le professeur) :** plus grande, plus petite, ou d'une autre couleur.
- **Points en plus pour les situations complexes :** pièces séparées → plusieurs pièces → superposées.

---

## 1. Les coordonnées des pièces (x, y en cm)

### 1.1 Le principe

La caméra `globale` voit la table d'en haut, un peu de biais. Pour passer d'un **pixel** à des **cm sur la
table**, il suffit de **4 points dont on connaît la position réelle** : 4 croisements du quadrillage, ou
les 4 coins intérieurs de la zone d'alimentation mesurés une fois à la règle. OpenCV en déduit une
**homographie** (`cv2.findHomography`), qui convertit ensuite n'importe quel pixel de la table en cm.

- Fonctionne sous **Windows**, sans `placo` ni modèle 3D du bras : ce n'est **pas** la cinématique
  (qui calcule les angles des moteurs), seulement une conversion image → table.
- Si la caméra `globale` bouge un peu, on **refait** les 4 points en quelques secondes ; les positions en
  cm restent justes, puisque la table, elle, ne bouge pas.
- **Repère proposé :** origine au coin intérieur haut-gauche de la zone d'alimentation (vu par la caméra
  globale), x vers la droite, y vers le bras. Pour le P-Robo, le même calcul donne les cases de la zone
  d'échange.

### 1.2 Premier essai sur une photo du labo (12 octobre)

⚠ **Estimation à la main**, en lisant le quadrillage de la photo (1 cm ≈ 30 px en largeur et ≈ 25 px en
hauteur dans la zone, à cause de la perspective). Précision ±1 cm. La zone d'alimentation mesure
≈ 15 × 15 cm.

| # | Pièce (couleur trouvée par OpenCV ✅) | x (cm) | y (cm) | Remarque |
|---|---|---:|---:|---|
| 1 | étoile verte | ≈ 2,5 | ≈ 0,5 | collée à l'étoile 2 |
| 2 | étoile verte | ≈ 3 | ≈ 3 | OpenCV seul fusionne les deux étoiles |
| 3 | cercle orange | ≈ 8 | ≈ 3,5 | |
| 4 | hexagone jaune | ≈ 11,5 | ≈ 0,5 | |
| 5 | triangle rouge | ≈ 22 | ≈ 11,5 | **hors** de la zone d'alimentation |

Le programme fera la même chose automatiquement, avec l'homographie et le centre de chaque pièce trouvé
par la vision.

### 1.3 Ce qu'OpenCV a donné sans aucun entraînement (✅ testé sur cette photo)

| Mesure | Résultat |
|---|---|
| Couleur | ✅ les 4 couleurs ressortent, **même l'étoile verte sur le tapis vert** (beaucoup plus saturée) |
| Position (centre) | ✅ pour chaque tache de couleur |
| Surface | ✅ en pixels, à convertir en cm² avec l'homographie |
| Forme | ❌ peu fiable : les pièces sont en 3D, vues de biais (le cercle a « 8 coins », le triangle paraît creux) |
| Pièces qui se touchent | ❌ les 2 étoiles collées sont vues comme **une seule** |

**Conclusion :** OpenCV pour **mesurer** (position, taille, couleur), YOLO pour **reconnaître et séparer**
les pièces.

---

## 2. Option A : dire au modèle quelle pièce prendre

### 2.1 Le principe

En plus des 3 images et des 6 angles des moteurs, le modèle reçoit **(x, y) de la pièce cible**. Pendant
l'entraînement, il apprend que le geste dépend de cette position ; pendant le test, l'orchestrateur lui
donne la position de la pièce choisie.

```
YOLO + OpenCV : pièce 1 (x₁, y₁) conforme, pièce 2 (x₂, y₂) trop grande, …
Orchestrateur : « je prends la 2 » → consigne « … in the trash » + position (x₂, y₂)
SmolVLA       : images + angles + (x₂, y₂) → va chercher la pièce 2
```

### 2.2 Les positions d'entraînement, sans réenregistrer

Dans nos 390 épisodes, il n'y a **qu'une pièce**. Sur la **première image** de chaque épisode :
1. comparer avec une image de la **table vide** → la pièce ressort ;
2. prendre son centre, le convertir en cm (homographie) ;
3. ajouter (x, y) à **toutes** les images de l'épisode (la cible ne change pas pendant le geste).

Pour les nouveaux enregistrements à plusieurs pièces, on note la pièce prise (ou on la retrouve : c'est
celle qui a disparu de l'alimentation à la fin de l'épisode).

### 2.3 Côté LeRobot

- **ACT** accepte nativement une entrée « état de l'environnement » (`observation.environment_state`) ✅
  vérifié dans LeRobot 0.6.1.
- **SmolVLA** ne l'accepte pas ✅ vérifié : on **ajoute x et y à la suite des 6 angles** de
  `observation.state` (le modèle complète cet état jusqu'à 32 valeurs, il y a la place). ⚠ À tester.
- Les deux se font à la **préparation des données** (`formes_v2`) : rien à changer dans les
  enregistrements.

### 2.4 Pistes envisagées

| Piste | Statut | Pourquoi |
|---|---|---|
| **A. Position (x, y) donnée au modèle** | ✅ | Répond exactement à « aller chercher la pièce n° k » ; positions d'entraînement calculées automatiquement. |
| B. Masquer les autres pièces dans les images | ⏸ secours | Marche avec un modèle déjà entraîné, mais masquage sur 3 vues et les autres pièces restent physiquement là (contact possible). |
| C. Approche calculée au-dessus de (x, y), puis saisie apprise | ⏸ V3 | Le plus prévisible, mais demande d'abord notre cinématique maison (`placo` n'existe pas sous Windows). |
| La consigne seule (« pick the orange circle ») | ❌ | Ne distingue pas deux cercles orange (un normal, un trop grand). |
| Coordonnées écrites dans la consigne (« pick the piece at 8, 3 ») | ❌ | Avec 390 épisodes, le modèle n'apprend pas à lire des nombres dans une phrase. |
| Dessiner une marque sur la pièce cible dans l'image | ⏸ | Idée valable (« pointage visuel »), mais à faire sur les 3 vues ; plus lourd que l'option A. |

---

## 3. YOLO

### 3.1 Ce qu'il apprend

**4 classes : la forme** (hexagone, étoile, triangle, cercle). Pas « conforme / défaut » : la taille et la
couleur se mesurent mieux (§4).

### 3.2 Les données, presque sans annoter

- **~390 images gratuites :** première image de chaque épisode (une pièce seule, forme connue par le nom du
  jeu) ; rectangle trouvé tout seul par comparaison avec la table vide.
- **Scènes à plusieurs pièces :** photos réelles (menu 8) + copier-coller de pièces découpées sur la table
  vide.
- **Pièces non conformes :** photos (menu 8 → 2), avec les mêmes classes de forme.
- **Contrôle :** quelques photos annotées à la main (menu 8 → 3), jamais utilisées pour l'entraînement.

### 3.3 Seuils et coût des erreurs

Envoyer une pièce **défectueuse** au P-Robo est plus grave que jeter une bonne : on exige une confiance
élevée pour « conforme » ; dans le doute, poubelle ou nouvelle image. Les seuils se règlent en mesurant sur
les photos de contrôle.

### 3.4 Pistes envisagées

| Piste | Statut | Pourquoi |
|---|---|---|
| YOLO entraîné sur nos 4 formes | ✅ | Rapide, sépare les pièces collées ou superposées. |
| OpenCV seul (couleur + contour) | 🔁 | Testé ✅ : bon pour la couleur et la position, mauvais pour la forme et les pièces collées. |
| YOLO-World / YOLOE sans entraînement | ⏸ | Utile pour un premier aperçu ; ne connaît pas nos pièces. |
| YOLO qui classe aussi « conforme / défaut » | ❌ | « Plus grand » est relatif : une mesure en cm² est plus fiable et s'explique mieux. |

---

## 4. Pièces non conformes

### 4.1 Les règles (mesurées, chiffrables)

| Défaut | Mesure | Décision |
|---|---|---|
| Plus grande | surface en cm² (homographie) | > taille attendue de la forme + marge |
| Plus petite | surface en cm² | < taille attendue − marge |
| Autre couleur | teinte (HSV) au centre de la pièce | ≠ couleur attendue (hexagone jaune, étoile verte, triangle rouge, cercle orange) |

Les **tailles attendues et les marges** se mesurent sur nos pièces conformes (la moyenne et l'écart sur
les 390 premières images) : pas de chiffre au hasard.

### 4.2 Évaluation

Sur des photos mises de côté : **précision et rappel** pour « défaut », avec un **intervalle de Wilson**
comme pour le bras. On rapporte surtout les pièces défectueuses **laissées passer** (le cas grave).

---

## 5. La poubelle

- **Geste appris, pour les 4 formes :** ~25 à 30 épisodes par forme, pièces plus grandes / plus petites /
  d'une autre couleur, consigne « Pick the defective <forme> and place it in the trash ».
  Enregistrement nommé `POUBELLE_<FORME>_1` (ex. `POUBELLE_HEX_1`) : le programme propose cette consigne
  tout seul, à l'enregistrement comme à la préparation.
- Chaque forme apparaît **avec les deux destinations**, sinon le modèle associe la forme à la destination
  au lieu de lire la consigne.
- Une pièce plus grande ou plus petite se saisit un peu différemment : ces épisodes l'apprennent aussi.
- **Pas de couleur dans la consigne poubelle** : la couleur peut être justement le défaut. La forme suffit,
  et la position (x, y) désigne la pièce (option A). L'orchestrateur écrit exactement les mêmes mots.

---

## 6. Les niveaux de difficulté (points en plus)

| Niveau | Scène | Ce qu'il faut |
|---|---|---|
| 1 | une pièce, séparée | ✅ `formes_v1` |
| 2 | plusieurs pièces dans l'alimentation | démonstrations à plusieurs pièces + option A |
| 3 | pièces superposées | YOLO sépare, l'orchestrateur prend celle du dessus, démonstrations dédiées |

On mesure chaque niveau séparément (10 essais, intervalle de Wilson) : la progression est un résultat en
soi.

---

## 7. Plan, dans l'ordre

1. **Maintenant :** SmolVLA sur `formes_v1` (Runpod) ; ACT au serveur de l'école.
2. **Pendant l'entraînement :** enregistrer la poubelle (4 formes) et les scènes à plusieurs pièces ;
   photos pour YOLO ; image de la **table vide** par caméra.
3. **Code :** homographie (4 points) ; positions automatiques des épisodes ; mesures taille / couleur ;
   préparation `formes_v2` avec (x, y) ; YOLO entraîné.
4. **Orchestrateur :** la boucle de [architecture.md](architecture.md) §3, d'abord sans le P-Robo.
5. **Réentraîner** sur `formes_v2`, comparer à v1 sur le même jeu de test, puis tester les niveaux 2 et 3.

## 8. Risques

- **Pièces collées ou superposées** : dépend de YOLO ; l'option B (masquage) reste en secours.
- **Lumière** : la teinte change avec l'éclairage → mesurer les couleurs attendues dans les conditions du
  labo, lampe allumée.
- **(x, y) pour SmolVLA** : ajouté à l'état, ⚠ pas encore testé ; ACT l'accepte nativement.
- **Point de mesure** : une pièce en 3D vue de biais a son centre apparent décalé de quelques mm ; la
  table vide et l'homographie se refont si la caméra globale bouge.
