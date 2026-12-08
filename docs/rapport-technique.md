# WALL-E : cellule de tri automatique avec un bras SO-101 et SmolVLA. Architecture et fonctions actuelles

**Arnaud, Tim**, Pôle IA, projet « Intégration Robotique & IA », HELMo (Liège). Encadrement : G. Baltus.
Détail et mesures, état au 17 novembre 2026, corrigé le 4 décembre. **Le fonctionnement actuel, processus par processus, est dans
les [schémas d'architecture](architecture/00-carte.md)** ; ce rapport garde le détail, les mesures et les sources. Ce qui a changé depuis le
17/11 et n'est décrit que dans les schémas : la fin de prise v4 « serrage » par défaut et le retrait après un raté ([04](architecture/04-prendre.md)),
le tri orchestré par Romo et l'angle lu sur tout le contour ([06](architecture/06-echanger-romo.md)). L'historique est dans `CHANGELOG.md` et dans Git.

---

## Résumé

La cellule trie des pièces colorées. Un bras SO-101 prend une pièce dans une zone d'alimentation et la dépose soit dans une case de la zone
d'échange, où un bras industriel Stäubli la reprendra, soit dans une poubelle si elle n'est pas conforme. **La vision décide quelle pièce et
où** : des filtres OpenCV classiques lisent l'image de la caméra du dessus, jugent chaque pièce (couleur, forme, taille) et une file d'attente
choisit la suivante. **Un modèle appris décide comment la saisir** : SmolVLA [1], affiné par imitation, reçoit les trois caméras, l'état des
six moteurs et, en plus, une **posture cible** (quatre angles) qu'un traducteur calcule à partir de la position de la pièce ; les autres pièces
sont effacées des trois images. Dès que la pince tient la pièce, le modèle est coupé et un **trajet enregistré** la porte à sa case ou à la
poubelle. Une page locale affiche les trois caméras, la file d'attente et le journal, et règle en direct la vitesse, les essais, la
tolérance, le hasard du modèle, la force de la pince et le reste.

Ce qui est mesuré et ce qui ne l'est pas est dit à la section 10. En particulier, **aucun taux de réussite sur le bras n'est encore mesuré** :
les mesures portent sur la détection, les trajets et le calcul, hors du bras.

---

## 1. La cellule

**Matériel.** Un bras follower SO-101 (six moteurs Feetech, bibliothèque LeRobot 0.6.1 [2]) ; un bras leader, seulement pour enregistrer des
démonstrations et téléopérer ; trois caméras USB en 640 × 360 (16:9), 30 images par seconde : **dessus** (indice 1), **pc** (indice 2),
**paysage** (indice 0), ouvertes en DirectShow, format MJPG. Un PC Windows avec une carte graphique NVIDIA.

**Repère.** Quatre marqueurs ArUco 4 × 4 [10] de 48 mm (bordure blanche de 8 mm) aux angles du tapis. Origine : centre du marqueur 0, x vers la
droite et y vers le haut sur la vue du dessus, z vers le haut, surface du tapis à z = 0. Le pied du bras est en (0,270 ; 0,035) m, orienté à
-96,5°, mesuré sur 363 points avec une erreur quadratique de 9,9 mm (23 octobre) : `calibration/twin/arm_base.json`.

| Élément | Position dans le repère (m) |
|---|---|
| Zone d'alimentation (prise) | carré de 15 cm : x de 0,0375 à 0,1875 ; y de -0,2385 à -0,0885 |
| Zone d'échange | carré de 10 cm : x de 0,4375 à 0,5375 ; y de -0,1885 à -0,0885, divisé en 2 × 2 cases `case_ligne_colonne` (ligne 1 la plus haute sur la vue du dessus, colonne 1 à gauche) |
| Poubelle (boîte) | x de 0,205 à 0,325 ; y de -0,390 à -0,306 ; hauteur 6 cm |

**Pièces.** Quatre pièces conformes, chacune d'une forme et d'une couleur : cercle orange (diamètre 29,1 mm), hexagone jaune (rayon circonscrit
13,1 mm), étoile verte à cinq branches (rayon extérieur 15,9 mm, rapport intérieur 0,382), triangle rouge isocèle (deux côtés de 31 mm et une
base de 28 mm, mesurés à la règle ; le fichier de scène en donne 31,3 mm de côté). Hauteur 13,4 mm. Une pièce est **non conforme** si elle est
plus petite, plus grande, d'une autre couleur, ou si un bord est plus long ou plus court. Surfaces de référence mesurées par la caméra du dessus :
cercle 527 mm², hexagone 458, étoile 332, triangle 322 (`REFERENCE_AREA_MM2`).

**Destination.** Une pièce conforme va dans la case fixe de sa forme, réglable depuis la page (défaut : étoile 1-1, triangle 1-2, hexagone 2-1,
cercle 2-2). Une pièce non conforme va à la poubelle.

---

## 2. Architecture logicielle

**Point d'entrée.** Le programme `so101` (dossier `robot_control/`) : un menu de quatre entrées (Lancer la cellule, Calibrer les caméras, Annoter,
Plus) et des sous-commandes. Lancer la cellule enchaîne le recalage des caméras, la photo du tapis vide, puis `so101 auto` ; les tests des moteurs et le
garde-fou `check` sont dans Plus → 4 depuis le 23/11 ([01](architecture/01-preparer-seance.md)).

**Un seul processus pour le mode automatique.** `so101 auto` lance `scripts/rollout_v2.py --session` : la boucle de contrôle de LeRobot [2]
tourne à 30 Hz et chacun de ses pas est confié à un `SessionLoop` (l'appel d'inférence de LeRobot est remplacé au démarrage). Le modèle est
chargé **une seule fois** pour toute la séance. Quatre fils d'exécution se partagent un objet `Bridge` :

| Fil | Rôle | Fichier |
|---|---|---|
| Boucle de contrôle | à chaque pas : lit les caméras et les moteurs, joue l'ordre suivant, applique les réglages en direct, enregistre | `auto/session.py` (`SessionLoop`) |
| Modèle | calcule les paquets d'ordres en arrière-plan (asynchrone) | `auto/chunker.py` (`LiveChunker`), `scripts/rollout_v2.py` (`chunk_predictor`) |
| Contrôleur | regarde le tapis, choisit la pièce, la confie à la boucle, attend le résultat, gère les reprises | `auto/controller.py` (`AutoController`) |
| Page | serveur HTTP local, état et commandes | `auto/web.py` |

`Bridge` garde les sept dernières images du dessus (la détection utilise leur médiane, qui supprime le bruit et le scintillement), la dernière
image des deux autres caméras (encodée seulement quand la page la demande), la demande en cours (pièce et case) et le résultat. La page et le
programme dialoguent par des fichiers JSON dans `robot_control_data/auto/` : `state.json` (état, file, compteurs, journal), `control.json`
(marche, arrêt, forme demandée, relâcher), `tuning.json` (réglages demandés), `record.json` et `clear.json`, `settings-history.jsonl`
(historique des réglages), `saved-settings.json` (réglages gardés par défaut), `deliveries.jsonl` (une ligne par livraison mesurée), `view.jpg` et `raw.jpg`
(image annotée et image brute du dessus).

| Module | Contenu |
|---|---|
| `target/conformity.py`, `target/masking.py`, `target/crosscheck.py` | détection, jugement, effacement, contrôle par la caméra paysage |
| `target/translator.py`, `target/live_scene.py` | position vers posture cible, effacement en direct |
| `target/trial.py`, `target/drops.py`, `twin/grasps.py` | phases d'un essai, règle de prise, trajets de dépose |
| `auto/queue.py`, `auto/cells.py`, `auto/runtime.py` | file d'attente, cases par forme, réglages validés |
| `auto/recorder.py`, `auto/state.py` | enregistrement, fichiers d'état |
| `auto/delivery.py`, `target/drops.py` (`center_drop`) | centrage du lâcher dans la case, mesure après livraison |
| `twin/camera.py`, `twin/store.py` | modèle de caméra et calibrations |

---

## 3. Perception

### 3.1 Caméras et coordonnées

Chaque caméra est un modèle sténopé avec une distorsion radiale à un coefficient (`twin/camera.py`) [11] : focale f, coefficient k1, rotation et
translation. Les poses sont dans `calibration/twin/cameras.json`. `backproject_to_plane` rend, pour des pixels, le point où leurs rayons coupent
un plan horizontal : à z = 13,5 mm pour le dessus d'une pièce, on obtient sa position en mètres. Les caméras sont recalées sur des images de
référence (`calibration/cameras/*.jpg`) avant la séance (`so101 cameras --align`). La **photo de la cellule vide** de chaque caméra (`so101 vide`,
tapis sans pièce, bras au repos) sert de fond à la détection et à l'effacement ; elle est refaite quand une caméra a bougé.

### 3.2 La chaîne de filtres du dessus

Les valeurs sont celles du code (`conformity.py`, `masking.py`), les mesures viennent des 25 pièces conformes des images locales (premières
images des jeux `MULTI_*` et neuf photos guidées de l'étoile). Principe : **la forme décide si c'est une pièce, la couleur dit laquelle.**
Cercle et hexagone se ressemblent trop (remplissage 0,87 contre 0,83) pour se passer de la couleur.

| Étape du programme | Nom usuel | Fonction OpenCV [12] ou principe |
|---|---|---|
| 0. Éclairage | correction d'éclairage (flat-field), normalisation multiplicative ; par canal : correction diagonale de von Kries [13] | rapport image / fond, `resize` (INTER_AREA), `medianBlur`, `GaussianBlur` |
| 1. Ce qui diffère de la cellule vide | soustraction de fond, seuillage binaire [14] | différence absolue, seuil de 25 niveaux |
| 1. Points isolés, trous | morphologie mathématique : ouverture puis fermeture [14] | `morphologyEx` (MORPH_OPEN 3 × 3, MORPH_CLOSE 5 × 5) |
| 1. Contours | suivi de contour (Suzuki et Abe [15]) ; aire par la formule de Green | `findContours`, `contourArea` |
| 2. Couleur | segmentation chromatique dans l'espace HSV, seuillage de teinte et de saturation | `cvtColor`, distance de teinte circulaire |
| 2. Une pièce par couleur | étiquetage en composantes connexes | `connectedComponentsWithStats` |
| 2. Contour fin | croissance de région par distance couleur en CIELAB (écart euclidien) [16] | `cvtColor` (Lab), `connectedComponents` |
| 3. Largeur, allongement | rectangle englobant, rapport d'aspect | `boundingRect` |
| 3, 4. Solidité | aire / aire de l'enveloppe convexe (Sklansky [17]) | `convexHull` |
| 4. Remplissage | rapport à l'aire du cercle minimal englobant (Welzl [18]) | `minEnclosingCircle` |
| 4. Coins du triangle | approximation polygonale (Douglas et Peucker [19]) | `approxPolyDP` |
| Pointe du triangle | plus petit triangle englobant (O'Rourke et al. [20]) | `minEnclosingTriangle` |
| 4. Étoile | signature radiale puis descripteur de Fourier [21] : harmonique 5 | `moments`, `numpy.fft.rfft` |
| 4. Contraste du vert sur le tapis | contraste de Weber : rapport objet / fond local | médiane dans un anneau autour de la pièce |
| 5. Contrôle par la caméra paysage | cohérence multi-vues : projection d'un point 3D par le modèle sténopé [11] dans une seconde caméra calibrée | `Camera.project`, masque de teinte, différence au fond |

**Étape 0, éclairage (`match_brightness`).** Le rapport image / photo vide est, loin des pièces, l'éclairage (pièce plus sombre, fenêtre d'un côté, spot,
lampe chaude, exposition qui change). Il est estimé sur une image huit fois plus petite, avec une médiane de 9 pixels (plus large qu'une pièce, donc une
pièce ou l'ombre du bras n'est pas prise pour de la lumière), lissé (sigma 2), et l'image est divisée par cette carte, canal par canal. Forme, taille
et couleurs sont lues après. Mesure : 25/25 pièces reconnues avec la même lumière, ×0,6, ×0,75, un dégradé 0,6 → 1,1 et un éclairage froid et faible ;
24/25 avec une lampe chaude ; 19/25 à ×1,3 et 20/25 avec un spot lumineux (pixels saturés à 255 : l'information est perdue). Un gain global unique donnait
15/25 avec une fenêtre d'un côté et 0/25 avec un spot ; sans correction presque aucune pièce n'était vue dès que la lumière changeait, parce que
l'étoile verte ne diffère du tapis que d'environ 30 niveaux, tout près du seuil de 25. Au-delà de ±30 %, refaire la photo de la cellule vide.

**Étape 1, ce qui diffère du fond.** Un pixel est « changé » si l'un de ses canaux diffère de la photo vide de plus de 25 niveaux ; ouverture 3 × 3,
fermeture 5 × 5, contours extérieurs, surface de 60 à 12 000 pixels. Des pièces qui se touchent forment une seule tache.

**Étape 2, couper une tache en pièces.** Les pixels de chaque famille de teinte (orange 14, jaune 28, vert 82, rouge 0, en teinte OpenCV de 0 à 179,
écart admis ±9), saturés à au moins 60, sont isolés ; une famille doit couvrir au moins 70 pixels pour compter. Le contour est ensuite repris d'après
la couleur propre de la pièce (distance Lab de 22, jamais plus de 4 pixels au-delà de la tache).

**Étape 3, filtres communs à toute pièce, dans cet ordre.**

| Filtre | Seuil | Écarte |
|---|---|---|
| Saturation de la pièce | au moins 60, sauf une pièce jaune brûlée par la lumière (saturation 20 à 60, valeur au moins 220, teinte 22 à 42) | le bras blanc, le câble noir, la boîte |
| Zone de prise | x de 0 à 0,26 m, y de -0,26 à -0,06 m | tout ce qui est hors de la zone d'alimentation |
| Dégagement du bras | plus de 5 cm de l'axe pied du bras / pince au repos | morceaux de pince, câbles du bras |
| Surface | de 120 à 1500 mm² | poussière, grandes taches |
| Largeur et allongement | côté court au moins 8 pixels, long au plus 3,5 fois le court | un ruban adhésif, un fil |
| Solidité | au moins 0,5 | un câble qui serpente (moins de 0,4) |

**Étape 4, identité et verdict.** La couleur annonce la forme (orange cercle, jaune hexagone, vert étoile, rouge triangle) ; le contour doit la confirmer.

| Forme | Contrôle de forme | Valeurs mesurées |
|---|---|---|
| Cercle, hexagone | « rond » : solidité au moins 0,88 et remplissage au moins 0,65 | solidité 0,94 à 0,98 |
| Cercle | remplissage au moins 0,83, sinon refusé (« forme ») | 0,87 à 0,91 |
| Hexagone | remplissage au plus 0,86, sinon refusé | 0,82 à 0,84 |
| Triangle | pas rond (remplissage sous 0,65), solidité au moins 0,80, au plus 4 coins à 4 % du périmètre | solidité 0,90 à 0,96, remplissage 0,49 à 0,53, 3 coins |
| Étoile | harmonique 5 du rayon au moins 0,06 | 0,094 à 0,141 ; triangle, hexagone, cercle au plus 0,03 |

Entre 0,83 et 0,86 de remplissage, une pièce ronde est acceptée comme cercle ou comme hexagone : seuls les cas nets sont refusés. La **taille** compare la
surface à la référence de la forme avec la tolérance réglée sur la page (défaut 20 %, 17 % en séance le 17 novembre ; +2 mm sur chaque dimension
donnent environ +16 % de surface). Les raisons d'une non-conformité sont `couleur`, `forme`, `taille`. Ce qui est vu mais pas pris pour une pièce est listé sur la page, dans « Écartées », avec sa position et sa raison.
Un jaune brûlé par la lumière (mesuré : teinte 36, saturation 27, valeur 255, contre saturation 61 et valeur 123 pour le tapis) ne se distingue plus que par sa luminosité : il faut
éviter la surexposition, qui dégrade aussi l'image reçue par le modèle.

**L'étoile verte** est le cas difficile : le tapis est vert aussi, une ombre ou une frange de couleur peut y ressembler. Une pièce verte doit donc
(1) avoir une forme d'étoile : la distance du centre au contour en fonction de l'angle (90 secteurs) a une harmonique 5 d'au moins 0,06 du rayon moyen
(les 13 étoiles locales en ont 0,094 à 0,141 et exactement cinq pointes), et (2) se détacher du tapis alentour **en rapport**, pas en valeur absolue :
luminosité au moins 1,10 fois et saturation au moins 1,35 fois celles d'un anneau de tapis autour d'elle (réel : 1,21 à 1,36 et 1,62 à 2,69, identiques à
+30 % de lumière). Sinon la tache est écartée sans passer par la poubelle. Le réglage « Handle stars » de la page permet de laisser les étoiles sur le tapis.

### 3.3 Le triangle et sa pointe

Pour viser la pointe principale (le sommet opposé à la base), `triangle_apex` prend les trois coins du plus petit triangle qui enveloppe le contour,
compare les trois côtés (divisés par leur moyenne) au gabarit 31 / 31 / 28 mm pour chacun des trois coins pris comme sommet, et ne conclut que si le
meilleur coin bat le suivant d'au moins 0,10. La base et les côtés ne diffèrent que de 3 mm, soit **2,4 pixels** (7,9 pixels par centimètre sur le tapis).
Simulation avec un bruit de contour de 0 / 0,5 / 1 / 1,5 pixel : pointe trouvée 100 / 56 / 40 / 34 % du temps, juste quand trouvée 100 / 100 / 65 / 13 %.
Sur les quatre triangles locaux, elle est trouvée deux fois sur quatre. **La caméra seule ne suffit donc pas** à reconnaître la pointe ; quand elle
hésite, la visée reste au centre. Une marque de contraste sur la pointe (point blanc) rendrait la détection fiable.

**Orientation du triangle et roulis du poignet (`target/grasp_roll.py`).** L'orientation du triangle **modulo 120°** se lit sans reconnaître la pointe : c'est
l'angle de ses trois coins vus du centroïde (plus petit triangle englobant), et les trois coins sont semblables. Sur les 63 démonstrations de `so101_TRIANGLE_V2`
(lecture seule), la direction horizontale des mâchoires à la prise (de la charnière à la pointe de la pince) suit le triangle avec une cohérence de 0,79 (0,13 au hasard)
et un écart de 1,0° à une droite « pointe et milieu du bord opposé » (30° serait parallèle à un bord) : **l'opérateur a systématiquement pris le triangle par
une pointe et le bord opposé**. Le roulis du poignet à la prise vaut `roulis = orientation - azimut - α0` (modulo 120°), l'azimut étant la direction de la pièce vue du
pied du bras et α0 = -8,3° ; ajusté sur la moitié des épisodes, l'autre moitié est prédite avec une erreur médiane de 3° (90e centile 13,5°, pire cas 56°). Le réglage
« Triangle roll » ramène le roulis demandé par le modèle à la valeur équivalente la plus proche (elles sont espacées de 120°, dans l'intervalle 20 à 180° des démonstrations),
de 2,5° au plus par pas, pendant l'approche seulement et sans toucher aux autres moteurs. Désactivé par défaut ; **pas essayé sur le bras**. La voie qui n'oblige pas à
forcer un moteur est de donner ce roulis au modèle comme cinquième angle cible et de réentraîner (état de 11 valeurs).

### 3.4 Contrôle par la caméra paysage

Une pièce vue du dessus doit aussi apparaître dans la vue de côté (`crosscheck.py`). Le centre de la pièce, à mi-hauteur (7 mm), est projeté dans
la caméra paysage ; dans un cercle de 22 pixels, on compte les pixels de la bonne famille de teinte, saturés, qui diffèrent de la photo vide de plus
de 25 niveaux (en Lab). Pièces orange, jaune et rouge réelles : 154 à 654 pixels ; endroits sans pièce : 0 à 40 ; seuil 90. Le vert n'est pas jugé (tapis
vert ; étoiles réelles 92 à 267 pixels, endroits vides jusqu'à 150). La caméra PC n'est pas utilisée : elle est déplacée de temps en temps et sa pose n'est
pas celle enregistrée. Si la vue paysage ne confirme aucune pièce jugeable, la caméra a sans doute bougé : le contrôle est ignoré et le journal le dit.
Réglable (« Cross-check »).

---

## 4. Choix de la pièce et modes

**File d'attente (`queue.py`).** Une pièce déjà dans la zone d'échange ou dans la boîte (marge de 1 cm) sort de la file ; les autres sont triées de la plus
proche du pied du bras à la plus éloignée. Une pièce qui a échoué autant de fois que le nombre d'essais réglé (défaut 2, de 1 à 10 ; pièces à moins de 3 cm
l'une de l'autre = la même) est **mise de côté**. Le bouton « Effacer » du journal oublie ces échecs et la remet en jeu.

**Modes de la page.** L'interrupteur **ON / OFF** donne accès aux modes.
- **Auto** : traite tout, conformes à leur case, non conformes à la poubelle.
- **Étoile, Triangle, Hexagone, Cercle** : une pièce conforme de cette forme (la demandée passe en première position de la file), puis arrêt.
- **Poubelle** : jette les pièces non conformes l'une après l'autre jusqu'à ce qu'il n'en reste plus.
- **Pause** : termine l'essai en cours, revient au repos, le bras reste sous tension.
- **OFF** : la pince s'ouvre là où elle est (une pièce tenue tombe) et reste ouverte 0,7 s, puis le bras revient à sa position de repos (90 pas, à la
  vitesse de la zone d'échange), pince ouverte jusqu'à la fin du trajet. Le bras reste alimenté.

**Reprise après un raté.** Si la pince s'est ouverte puis refermée à vide, ou si le délai de prise est dépassé, le bras revient au repos ; le programme
attend que les articulations atteignent cette position et que les images soient renouvelées, puis cherche la même forme, couleur et conformité à moins
de 6 cm de l'ancienne position. S'il n'y a pas exactement un candidat, le mode s'arrête.

---

## 5. Le modèle

**SmolVLA** [1] est un modèle vision-langage-action d'environ 450 millions de paramètres, dont la partie visuelle est gelée à l'entraînement (recette de `docs/guides/entrainement-runpod.md`). Entrées : les trois images (dessus, pc, paysage), l'état et une instruction. Sortie : un **paquet de 50 ordres** de six angles de moteurs, soit
1,67 s à 30 Hz. La génération est un **flow matching** [3] : un bruit initial est transformé en gestes en `num_steps` étapes (10 à l'entraînement).

**Instruction.** Une phrase par forme (`Pick the orange circle`, `Pick the yellow hexagon`, `Pick the green star`, `Pick the red triangle`) ; pour une
pièce non conforme, `Trash the defective piece`. L'instruction est lue par le modèle, mais le modèle choisit comment saisir, pas laquelle des pièces.

**Posture cible.** Le modèle « cible » reçoit un état de **10 valeurs** : les six angles mesurés, plus quatre angles (`shoulder_pan` la base, `shoulder_lift` l'épaule,
`elbow_flex` le coude, `wrist_flex` le poignet) qui sont la posture du bras quand il saisira la pièce désignée. Le **traducteur** (`translator.py`) la calcule
à partir de la position de la pièce : un polynôme de degré 2 en (x, y), ajusté par moindres carrés régularisés (crête 1e-3) sur 294 postures de saisie
des démonstrations (`calibration/traducteur_v2.json`). Le roulis du poignet est laissé de côté (il dépend de l'orientation, pas de la position). Erreur sur des
zones jamais vues : 1,65° (base), 5,25° (épaule), 7,92° (coude), 7,81° (poignet) ; sur le jeu du cercle, deux positions voisines diffèrent d'environ 7,9° à la base. Le
traducteur reste valable tant que la calibration du bras et la position de son pied ne changent pas ; les caméras peuvent bouger.

**Effacement des autres pièces.** Dans les trois vues, les pièces autres que la cible sont remplacées par la cellule vide (`live_scene.py`,
`masking.py`) : les pièces sont trouvées dans la vue du dessus ; dans les vues de côté, leur contour est projeté à la hauteur d'une pièce par les caméras
calibrées (pas de détecteur dans les vues de côté) ; dans la région d'une pièce, les pixels qui ressemblent encore à ceux de la première image
reviennent à la cellule vide, ceux qui ont changé (le bras qui passe) sont gardés. Le calcul n'est fait que dans la boîte englobante de la zone effacée,
avec repli sur le calcul complet quand la boîte couvre plus de 60 % de l'image (mêmes pixels, vérifiés ; 20,8 ms contre 4,7 ms pour deux petites zones, mesure de Tim).
L'effacement se désactive depuis la page pour comparer.

**Données et entraînement.** Enregistrements locaux et sur Hugging Face (organisation `Wall-E-Romo`, dépôts privés) : une pièce seule par forme (cercle,
hexagone, étoile, triangle), poubelle, et quatre jeux à plusieurs pièces (les `MULTI_*`, copies effacées pour l'entraînement). Fusion `formes_v2` : 326 épisodes
(294 d'entraînement, 32 de test). `formes_v2_cible_{train,test}` : épisodes coupés juste après la prise, état à 10 valeurs (51 352 images à l'entraînement) ;
74 épisodes d'entraînement sur 294 reçoivent la posture du traducteur, les autres la vraie posture lue sur le moteur de la pince au moment de la prise.
`formes_v2_coupe_*` : mêmes épisodes avec un état de 6 valeurs. Entraînement sur Runpod (procédure et erreurs à éviter : `docs/guides/entrainement-runpod.md`) ;
la recette « régularisée » apprend tous les épisodes (`eval_split` à 0), ajoute un weight decay de 0,01 et choisit la sauvegarde sur notre jeu de test
(`scripts/eval_checkpoints.py`). **Modèle utilisé en séance : `Wall-E-Romo/smolvla_formes_v2_cible_reg_step2000`.**

---

## 6. Inférence en temps réel

Le modèle est chargé une fois (`chunk_predictor`). En mode **asynchrone** (défaut), un fil calcule le paquet suivant pendant que le bras joue le courant :
un nouveau calcul est demandé quand il reste 70 % des ordres du paquet (`threshold`), et l'ancien et le nouveau paquet sont fondus (`ramp_merge`) pour
éviter un saut (le raccord de paquets d'actions est un problème connu [4], [5]). En mode **synchrone**, le bras attend la fin du calcul à chaque paquet. Réglages en direct (section 8) : bruit initial, étapes de calcul,
nombre de pas joués avant de recalculer (`horizon`, 10 à 50), seuil de redemande, vitesse d'approche (le paquet est rééchantillonné dans le temps).

**Bruit initial.** Le bruit de départ du flow matching est multiplié par un facteur de 0 à 1. 1 est le comportement d'entraînement. **La valeur retenue est 0,55**,
jugée « beaucoup mieux » que 1 par l'opérateur le 16 novembre ; elle se règle autour de 0,50 à 0,60 (boutons 0,50 / 0,55 / 0,60). Un profil progressif, qui réduit le
bruit près de la posture cible, existe comme expérience désactivée.

**Temps de calcul.** Mesure de Tim (RTX 4070 portable, 8 Go, sauvegarde finale `reg` et non `step2000`, poids en 32 bits, 10 étapes, bruit 0,55, hors matériel) : prédicteur complet 442 ms en médiane
(496 ms au 95e centile) pour un paquet de 50 ordres, soit 1,67 s de mouvement ; préparation des images et transfert vers la carte 1,9 ms. Il n'est donc pas
nécessaire de calculer un paquet en 33 ms en asynchrone.

---

## 7. Exécution

**Phases d'un essai (`trial.py`).** `modele` : le modèle approche et saisit. `depose` : le trajet enregistré porte la pièce. `fini` : le bras est au repos.
`retour` : retour au repos après un échec ou un arrêt (90 pas, soit 3 s, à la vitesse réglée).

**Règle de prise** (état du 17/11 ; depuis le 25/11 les seuils suivent la lecture de la pince fermée au repos, une seule fermeture par essai et retrait
vertical après un raté, ADR-002 ; depuis le 02/12 la plage « pièce tenue » dépend des doigts montés ; voir [04](architecture/04-prendre.md)). La pince est considérée fermée sur une pièce quand, pendant 6 pas consécutifs (0,2 s) : l'ouverture mesurée est entre 5 et 20, l'ordre
de pince est sous 10, l'ouverture dépasse l'ordre de plus de 3 (la pièce bloque la pince), et l'ouverture ne varie pas de plus de 0,5 sur 4 pas. Le modèle est alors
coupé. Une prise **vide** est déclarée quand la pince, après s'être ouverte, reste sous 3 avec un ordre sous 3 pendant 12 pas. Un **délai de prise** (10 à 90 s,
30 par défaut) abandonne l'essai si rien n'a été saisi.

**Dépose.** Un trajet par case et pour la poubelle (`calibration/depose/*.json`) a été extrait des démonstrations : 108 à 144 ordres à 30 par seconde, lâcher
entre le 41e et le 58e. Il démarre à la posture où le bras tient la pièce (décalage estompé sur 15 pas) et se rejoue à une vitesse réglable (zone d'échange,
poubelle). **Hauteur de transport** (`raise_path`) : entre la prise et le lâcher, la pince est montée de 0 à 6 cm (3 par défaut) en changeant ensemble
`shoulder_lift` et `elbow_flex` (résolution 2 × 2 sur un jacobien par différences finies pour monter sans déplacement latéral), avec une montée sur 30 % du
trajet et une descente sur 35 % avant le lâcher ; le lâcher et tout ce qui suit restent tels qu'enregistrés. Le trajet vers la case 2-2 passait à 25 mm du
tapis au milieu (pièces de 13,5 mm) ; avec 3 cm, le milieu monte de 29 à 30 mm, le déplacement latéral reste sous 2,5 mm, le changement d'articulation sous 11,4
unités. Les limites des articulations ne sont pas vérifiées. Position de repos : (0 ; -106 ; 96 ; 65 ; 25 ; 0,5).

**Centrage du lâcher et mesure après livraison (Tim, conception archivée : `docs/archive/depose-orientee-et-tcp-ip.md`).** `drops.center_drop` copie les trajets des quatre cases et corrige,
à la pose de lâcher, les trois premiers axes pour amener la pince au centre de la case (cinématique directe, hauteur et angles de poignet conservés) : au
plus 8° par axe et 30 mm de translation, résidu calculé sous 0,5 mm (une borne de calcul, pas une précision réelle). La correction croît avant l'ouverture, la
posture est tenue jusqu'à l'ordre d'ouverture (20 % de la pince) plus six pas, et le retour rejoint l'enregistrement en vingt pas au plus. La poubelle et les fichiers
de `calibration/depose` ne changent pas. En séance, le contrôleur **vérifie que la case est libre** avant de prendre ; si elle est occupée, il s'arrête (deux pièces
de la même forme ne se déposent donc pas dans la même case sans qu'on retire la première). Après le trajet, il attend des images neuves (sept appels de caméra,
2 s au plus), cherche **exactement une pièce conforme de la bonne forme dans la case**, et note la position mesurée, l'écart au centre, un identifiant et un horodatage
dans `deliveries.jsonl` (repère `mat_aruco_0`, et ancien repère local `exchange_bottom_left`, qui n'est pas celui de Romo : voir 10.1). L'angle de pointe est estimé si identifiable ; l'incertitude reste vide.
Une mesure X/Y impossible arrête les essais sans compter la livraison. L'angle peut rester inconnu avec X/Y valides (section 10.1). Ce journal
n'est pas envoyé à Romo ; depuis le 03/12, une dépose confirmée est seulement la condition pour que Romo soit prévenu ([06](architecture/06-echanger-romo.md)).
Ce n'est pas encore une précision validée.

**Pince.** La **vitesse** (0,2 à 1 ; 1 laisse les ordres du modèle) limite la progression de la cible de la pince à 6 unités par pas multiplié par la vitesse
(99e centile des démonstrations : 4 unités par pas). La **force** (20 à 100 %) écrit le registre `Torque_Limit` de la pince [6] : 100 % vaut 500, la limite que LeRobot
règle déjà, jamais au-dessus ; rien n'est écrit tant qu'on reste à 100 %. Ces deux réglages ne sont pas encore essayés sur le bras.

**Enregistrement.** Les boutons Rec et Stop de la page enregistrent (`recorder.py`) l'état, les ordres et les images des trois caméras, non effacées, une image
sur deux, encodées en JPEG par un fil à part ; les images en retard sont perdues et comptées, la boucle n'est jamais ralentie. À l'arrêt, une fenêtre propose
**Garder** (l'enregistrement est déplacé dans `robot_control_data/recordings/`) ou **Supprimer** (envoyé à la corbeille). Sans décision, rien n'est gardé. Le but est
de réentraîner sur les bonnes prises ; la conversion en jeu LeRobot reste à écrire.

---

## 8. Interface

La page (`auto/dashboard.html`, `dashboard.js`, règles de style dans `DESIGN.md`) est servie sur `127.0.0.1:8765` seulement (contrôle de l'hôte et de l'origine,
politique de sécurité de contenu). Colonne de gauche : les réglages ; au centre : l'interrupteur ON / OFF, les modes, les trois caméras (le dessus toujours, paysage et pc à la
demande, encodées seulement quand affichées) ; à droite : compteurs, file d'attente, journal avec « Effacer ». Le groupe « Performance » donne le calcul du modèle,
la préparation des images, la réserve d'ordres, le rythme de la boucle, les paquets calculés, les pas sans ordre, la période des pas (95e centile et maximum), la durée de notre pas et
le nombre de pas en retard de plus de 40 ms.

| Réglage | Plage | Défaut | Effet | S'applique |
|---|---|---|---|---|
| Noise | 0 à 1 | 0,55 | hasard de départ du modèle | prochain calcul |
| Inference | async / sync | async | le bras continue ou attend pendant le calcul | prochaine pièce |
| Compute steps | 5, 10, 20, 30 | 10 | étapes du flow matching | prochain calcul |
| Horizon | 10 à 50 pas | 50 | ordres joués avant de recalculer | prochain calcul |
| Refill threshold | 0,5 à 0,9 | 0,7 | part restante qui déclenche un nouveau calcul | en continu |
| Approach speed | 0,4 à 1 | 1 | vitesse du bras à l'approche et à la prise (jamais au-dessus de 1) | prochain calcul |
| Exchange drop, Trash drop | 0,3 à 1 | 0,6 et 0,7 | vitesse des trajets de dépose et de retour | prochaine dépose |
| Max attempts | 1 à 10 | 2 | essais avant de mettre une pièce de côté | prochaine pièce |
| Gripper speed, Gripper force | 0,2 à 1 ; 20 à 100 % | 1 ; 100 | voir section 7 | en continu |
| Carry lift | 0 à 6 cm | 3 | hauteur de transport | prochaine dépose |
| Grasp lower | 0 à 30 mm | 0 | posture cible donnée au modèle abaissée de cette valeur (shoulder_lift et elbow_flex, sans déplacement latéral) | prochaine pièce |
| Grasp timeout | 10 à 90 s | 30 | délai avant d'abandonner un essai | en continu |
| Size tolerance | 5 à 40 % | 20 | écart de taille accepté | prochaine pièce |
| Star, Triangle, Hexagon, Circle cell | 1-1, 1-2, 2-1, 2-2 | voir section 1 | case de chaque forme | prochaine pièce |
| Triangle aim | 0 à 1 | 0 | cible déplacée du centre vers la pointe principale ; expérimental | prochaine pièce |
| Triangle roll | oui / non | non | roulis du poignet ramené à la prise démontrée (pointe et bord opposé) | prochaine pièce |
| Erase other pieces | oui / non | oui | effacement des autres pièces | prochain calcul |
| Cross-check (Paysage) | oui / non | oui | contrôle par la caméra paysage | prochaine pièce |
| Handle stars | oui / non | oui | traiter les étoiles ou les laisser sur le tapis | prochaine pièce |

Les demandes passent par `POST /settings` avec un numéro de révision et un identifiant de session, sont **validées** (`validate_settings`) et écrites dans un historique.
« Garder comme défaut » enregistre les réglages affichés dans `saved-settings.json` (fichier local) ; chaque nouvelle session les relit.

---

## 9. Sécurité et exploitation

- Le garde-fou `so101 check` (petit mouvement de chaque articulation) se lance depuis Plus → 4 après un choc, un câble rebranché ou un doute ; il n'est
  plus imposé à chaque démarrage ni limité à 30 minutes depuis le 23/11 (décision d'Arnaud, `historique-idees.md`).
- Aucun agent logiciel ne fait bouger le bras, ne recalibre, ne remplace les références des caméras, ne modifie un enregistrement ni ne supprime quoi que ce soit
  sans l'accord d'un humain ; les suppressions vont à la corbeille. Pas de jeton dans le code, un fichier ou une conversation (`hf auth login` est tapé par l'humain).
- Vitesses limitées à 1 ; force de pince jamais au-dessus de la limite réglée par LeRobot ; OFF et Pause ramènent le bras au repos sans le mettre hors tension (Ctrl+C dans le terminal, lui, relâche les moteurs).
- La page n'écoute que la boucle locale. La liaison TCP avec Romo (protocole texte de Pierre, sans authentification : réseau de confiance seulement)
  tourne dans le même processus ; tant qu'elle est allumée, aucun bouton de la page ne fait bouger le bras ([06](architecture/06-echanger-romo.md)).
- Dépôt Git : les données, les modèles et `robot_control_data/` n'y vont jamais ; tests verts (`pytest`) avant tout commit, et approbation d'un humain avant tout `push` (`AGENTS.md`).

---

## 10. Mesures, protocole d'essai et limites

**Ce qui est mesuré (hors du bras).**

| Mesure | Résultat | Condition |
|---|---|---|
| Traducteur, erreur sur zones jamais vues | 1,65° / 5,25° / 7,92° / 7,81° | 294 saisies, `formes_v2_train` |
| Modèle, irrégularité des commandes avec bruit 0,3 | -84 % par rapport au bruit 1 | 17 observations réelles de test, 136 paquets ; **pas un taux de réussite** |
| Détection : pièces conformes reconnues | 25/25 | 4 jeux `MULTI_*` et 9 photos guidées, même lumière |
| Détection sous éclairages modifiés | 25/25 (cinq éclairages), 24/25, 20/25, 19/25 | section 3.2 |
| Étoiles reconnues | 13/13 ; harmonique 5 de 0,094 à 0,141 | pièces locales |
| Contrôle paysage | 154 à 654 px (vraies), 0 à 40 (vides) | section 3.4 |
| Trajets de dépose | milieu de la case 2-2 à 25 mm du tapis ; +29 à +30 mm avec 3 cm | cinématique du bras |
| Calcul du modèle | 442 ms (médiane), 496 ms (p95) pour 50 ordres | RTX 4070 portable, hors matériel [9] |
| Effacement | 22,4 ms (médiane) ; 4,7 ms dans la boîte pour deux petites zones | images réelles, masques synthétiques |

**Triangle, série du 17 novembre (10 enregistrements, lus hors du bras).** Avec Triangle roll et Triangle aim actifs : 1 prise réussie sur 12 approches ; sans eux : 3 sur 6, toutes à l'essai
ou au second essai après un retour au repos. Avec ces réglages, le roulis valait la valeur voulue à 3° près et la pince arrivait à 1-11 mm du centre (cinématique), mais les mâchoires se
fermaient à 1-2 cm de côté (images). La hauteur de fermeture est de -4 à -14 mm dans la série sans réglages, contre +1 à +6 mm en médiane dans les démonstrations, et la posture demandée par le
traducteur (+5 mm) correspond à celle des démonstrations (écart médian +0,3 mm) : pas de prise trop haute dans ces chiffres. Les deux réglages restent désactivés.

**Observations sur le bras (qualitatives).** L'hexagone a été livré une fois (14:40, 16 novembre, asynchrone, bruit 1, sauvegarde `step2000`). Le bruit 0,55
est jugé nettement meilleur que 1. Le triangle est la pièce la plus difficile à saisir. Des fausses détections d'étoile ont été vues et corrigées (3.2) ; l'une
d'elles n'a pas pu être reproduite hors du bras. **Aucun taux de réussite n'est mesuré.**

**Protocole d'essai.** Changer **une seule chose à la fois**, avec les mêmes pièces aux mêmes positions : d'abord le bruit (0,50, 0,55, 0,60), puis
l'effacement oui / non, puis la visée du triangle, puis la hauteur de transport. Pour chaque réglage, noter le nombre de prises réussies, manquées et le temps ;
relever les prises avant les tremblements ; un taux de réussite se donne avec son intervalle de confiance de Wilson [8]. Un modèle se nomme explicitement (`--model`). Un enregistrement (Rec) avec « Garder » sur les bonnes prises prépare un
réentraînement.

**Limites connues.** Le modèle voit l'image brute : la correction d'éclairage ne protège que la détection, pas la prise ; il est sensible à la position des caméras
et à l'éclairage éloigné de celui des démonstrations. Deux pièces de même forme vont dans la même case (empilement possible). L'étoile verte n'est pas
vérifiée par la caméra paysage. La pointe du triangle n'est pas fiable par la caméra seule. La force et la vitesse de pince, la hauteur de transport et le
contrôle par la caméra paysage n'ont pas été essayés sur le bras. La précision de la dépose centrée n'est pas mesurée sur le bras (seule la vérification par cinématique l'est). Le jumeau numérique ne juge pas une prise (images différentes, détection court-circuitée,
contacts approchés) : il sert à vérifier des trajets. L'apprentissage par renforcement n'est pas prévu.

**Travaux prévus.** Dépose unique centrée et orientée, mesure après retrait et échange TCP avec l'autre robot (fait le 03/12, voir [06](architecture/06-echanger-romo.md)) ; repère de
contraste sur la pointe du triangle ; mesure des taux de réussite par forme ; réentraînement sur les bonnes prises enregistrées ; optimisation du calcul
(`docs/archive/audit-cpu-gpu-2026-11-17.md`).

---

### 10.1 Détection allégée, décalage de livraison et repère receveur

La session recherche explicitement l'union prise/échange avant prise, puis l'échange seul
après livraison. Elle ne réutilise plus la restriction `WORK_AREA_M` pour vérifier une
pièce déposée. La vérification finale ne rejoue pas le contrôle Paysage. Les blobs hors
des zones projetées sont écartés avant raffinement (marge conservatrice 24 pixels).
Les pixels ne sont pas recadrés : même compensation d'éclairage et mêmes voisinages.
HSV, Lab et familles de teintes sont calculés une fois par analyse ; la distance couleur
du raffinement n'est évaluée que dans son voisinage utile. Ce travail reste hors du tick
pour la mesure de livraison ; aucune image fournie à SmolVLA n'est modifiée ici.

Comparaison hors matériel avec `c728529`, PC de Tim, scène synthétique de quatre disques,
640 × 360, 8 répétitions après échauffement :

| Analyse | Avant médiane / p95 | Après médiane / p95 |
|---|---:|---:|
| Image entière | 110,0 / 114,9 ms | 52,8 / 58,4 ms |
| Zone d'échange seule | 97,9 / 115,1 ms | 33,1 / 37,3 ms |

Tous les champs et contours sont identiques sur la scène de comparaison et 17 images
réelles du diagnostic local. Pour ces dernières, la référence disponible n'est pas la
photo vide appariée : cela vérifie l'absence de changement des sorties, pas leur justesse.
Ce benchmark ne mesure pas la fréquence réelle du bras. Résultats bruts locaux :
`outputs/delivery-adjustment-benchmark.json`, script `outputs/bench-delivery-adjustments.py`.

Les paramètres `drop_dx_mm` / `drop_dy_mm` (-10 à +10 mm, défaut 0) décalent les quatre
destinations de pince, pas les centres géométriques des cases ni la cible de prise.
`DropPlanner` prépare les copies dans le fil contrôleur avant `Bridge.submit` et garde
16 variantes en cache. `SessionLoop` reçoit le trajet déjà préparé. Cible non atteignable :
refus avant prise. Les paramètres et réglages triangle sont figés/accusés à la prochaine
pièce, même si une nouvelle demande arrive pendant la préparation. Aucune calibration écrite.
Le JSON distingue `target_mm`, `commanded_target_mm`, `drop_offset_mm` et `measured_mm`.

**Repère de Romo : le point rouge** (ADR-003). Romo reçoit des coordonnées dont l'origine est le point rouge,
`calibration/link/romo_frame.json` : (438,8 ; -172,8) mm dans `mat_aruco_0`. +X vers la droite, +Y vers le haut,
millimètres entiers. L'origine de `calibration/twin/scene.json` est mesurée 16 mm plus bas en Y que ce point rouge,
**non vérifié à la règle** ([06](architecture/06-echanger-romo.md)). Le journal `deliveries.jsonl` garde un champ
`exchange_pose` dans l'ancien repère `exchange_bottom_left` (coin du rectangle d'échange configuré, (437,5 ; -188,5) mm,
[schéma archivé](archive/repere-echange.svg)) : ce champ n'est plus envoyé à Romo. L'angle à plat est compté de +X vers +Y :
0° à droite, 90° en haut. Il ne constitue pas à lui seul une orientation Euler RX/RY/RZ du contrôleur Stäubli.

Le triangle utilise uniquement sa pointe principale estimée (`tip_xy`), jamais l'orientation
modulo 120° utilisée pour aider la prise. Direction centre→pointe, angle normalisé dans
[-180°,180°[, coordonnées de pointe globales/locales. Si la pointe est ambiguë, angle null
et `orientation_valid: false`, même avec X/Y valides. Dans ce journal, hexagone et étoile utilisent les
sommets/pointes équivalents avec périodes 60° et 72°, avec contrôle de régularité ; cercle
sans angle utile. **Pour Romo, depuis le 03/12 (`83dc575`), l'angle de l'hexagone et de l'étoile
n'est plus obtenu en comptant les coins** : il est lu sur tout le contour (phase des 6 ou 5 bosses de la distance au
centre), avec un seuil de netteté, sur 5 images sur 7 au moins ; l'hexagone est envoyé sur un côté plat
([06](architecture/06-echanger-romo.md), `link/camera_pose.py`, `contour_angle`). Le calcul réutilise le contour reprojeté, sans nouvelle analyse d'image.
Les indicateurs de validité sont des critères de vision, pas des incertitudes métrologiques.
Les bras n'ont pas été actionnés et aucun protocole TCP n'a été exécuté pour ces changements.

## 11. Reproduire

```powershell
.venv\Scripts\python.exe -m pytest                                  # tests
.venv\Scripts\python.exe -m robot_control.cli                      # le menu (équivaut à : so101)
.venv\Scripts\python.exe -m robot_control.cli vide                 # photo de la cellule vide (bras au repos, tapis sans pièce)
.venv\Scripts\python.exe -m robot_control.cli cameras --align      # recaler les caméras sur la référence
.venv\Scripts\python.exe -m robot_control.cli auto --model Wall-E-Romo/smolvla_formes_v2_cible_reg_step2000 --inference async --noise-scale 0.55
.venv\Scripts\python.exe -m robot_control.cli auto --jumeau        # le cycle complet dans le jumeau, sans bras
```

Documentation : `docs/README.md` (l'index), `docs/architecture/` (un schéma par processus), `docs/strategie.md` (le principe, simplement),
`docs/guides/entrainement-runpod.md` (entraîner sans refaire nos erreurs), `docs/guides/outils.md` (outils d'analyse, dont le visualiseur Rerun [7]),
`DESIGN.md` (la page), `CHANGELOG.md` (historique). Archivés : `docs/archive/audit-cpu-gpu-2026-11-17.md`, `docs/archive/depose-orientee-et-tcp-ip.md`.

---

## Références

1. M. Shukor, R. Cadene *et al.* SmolVLA: A Vision-Language-Action Model for Affordable and Efficient Robotics.
   [arXiv:2506.01844](https://arxiv.org/abs/2506.01844), 2025.
2. R. Cadene *et al.* LeRobot: State-of-the-art Machine Learning for Real-World Robotics in PyTorch.
   <https://github.com/huggingface/lerobot>, 2024 (version 0.6.1 installée : code source de `lerobot.rollout`, `lerobot.motors.feetech`).
3. Y. Lipman, R. T. Q. Chen, H. Ben-Hamu, M. Nickel, M. Le. Flow Matching for Generative Modeling. *International Conference on Learning
   Representations (ICLR)*, 2023. [arXiv:2210.02747](https://arxiv.org/abs/2210.02747).
4. K. Black, M. Y. Galliker, S. Levine. Real-Time Execution of Action Chunking Flow Policies. *NeurIPS*, 2025.
   [arXiv:2506.07339](https://arxiv.org/abs/2506.07339) (exécution continue de paquets d'actions ; notre fondu `ramp_merge` répond au même problème de raccord, sans implémenter cette méthode).
5. T. Z. Zhao, V. Kumar, S. Levine, C. Finn. Learning Fine-Grained Bimanual Manipulation with Low-Cost Hardware (ACT). *Robotics: Science and
   Systems (RSS)*, 2023. [arXiv:2304.13705](https://arxiv.org/abs/2304.13705) (paquets d'actions).
6. Feetech. Registres du moteur STS3215 : voir `lerobot/motors/feetech/tables.py` (`Torque_Limit`, `Max_Torque_Limit`, adresses 48 et 16).
7. Rerun. *The Data Layer for Physical AI* (SDK 0.33). [rerun.io/docs](https://rerun.io/docs/overview/what-is-rerun).
8. E. B. Wilson. Probable Inference, the Law of Succession, and Statistical Inference. *Journal of the American Statistical Association*,
   22(158):209-212, 1927 (intervalle de confiance d'un taux de réussite, commande `results`).
9. Tim. *Audit CPU/GPU, 17 novembre 2026.* `docs/archive/audit-cpu-gpu-2026-11-17.md` ; *Dépose centrée, orientation et TCP/IP.* `docs/archive/depose-orientee-et-tcp-ip.md`.
10. S. Garrido-Jurado, R. Muñoz-Salinas, F. J. Madrid-Cuevas, M. J. Marín-Jiménez. Automatic generation and detection of highly reliable fiducial
    markers under occlusion. *Pattern Recognition*, 47(6):2280-2292, 2014.
11. R. Hartley, A. Zisserman. *Multiple View Geometry in Computer Vision*, 2e éd. Cambridge University Press, 2003 (modèle sténopé, projection).
12. G. Bradski. The OpenCV Library. *Dr. Dobb's Journal of Software Tools*, 2000. <https://docs.opencv.org/>.
13. M. D. Fairchild. *Color Appearance Models*, 3e éd. Wiley, 2013 (adaptation chromatique, transformation de von Kries).
14. R. C. Gonzalez, R. E. Woods. *Digital Image Processing*, 4e éd. Pearson, 2018 (seuillage, morphologie mathématique, soustraction de fond).
15. S. Suzuki, K. Abe. Topological structural analysis of digitized binary images by border following. *Computer Vision, Graphics, and Image
    Processing*, 30(1):32-46, 1985.
16. CIE. *Colorimetry*, publication 15 (espace CIE 1976 L\*a\*b\*), Commission internationale de l'éclairage.
17. J. Sklansky. Finding the convex hull of a simple polygon. *Pattern Recognition Letters*, 1(2):79-83, 1982.
18. E. Welzl. Smallest enclosing disks (balls and ellipsoids). *New Results and New Trends in Computer Science*, LNCS 555:359-370, Springer, 1991.
19. D. H. Douglas, T. K. Peucker. Algorithms for the reduction of the number of points required to represent a digitized line or its caricature.
    *Cartographica*, 10(2):112-122, 1973.
20. J. O'Rourke, A. Aggarwal, S. Maddila, M. Baldwin. An optimal algorithm for finding minimal enclosing triangles. *Journal of Algorithms*,
    7(2):258-269, 1986.
21. C. T. Zahn, R. Z. Roskies. Fourier descriptors for plane closed curves. *IEEE Transactions on Computers*, C-21(3):269-281, 1972.


### Compatibilité après changement de branche (4 décembre)

`link/star_tracking.py` est conservé sur `dev` pour satisfaire l’import différé du suivi d’étoile d’une session chargée avant le changement de branche. Le module produit une copie corrigée ; il ne modifie ni les pixels sources ni les couleurs hors masque. Le service natif de cette version de `dev` ne l’appelle pas : cela ne réintègre pas automatiquement les fonctions de l’autre branche. Un changement de branche exige toujours un arrêt complet puis un redémarrage de la cellule, les deux robots hors échange. Aucun angle ni coordonnée fictif n’est envoyé ; validation logicielle seulement.


### Dépose Romo automatique et mesure différée (4 décembre)

`AutoController._report_delivery` délègue à `RomoAutomation.verify_delivery` pendant une dépose Romo :
plus de refus terminal parce que la pièce n'est pas reconnue dans le quart de case prévu. Après le trajet,
`_begin_delivery` verrouille le bras et marque la dépose en attente. `_offer` exige une seconde de repos mesuré
continu (toute perte du repos réinitialise ce délai), puis appelle `measure_offer` et `confirm_offer`.
Ce dernier réutilise la seconde acquisition fraîche, les seuils de cohérence et le contrôle de zone du dialogue.
Les sept images de chaque lot et les contraintes de forme/angle restent inchangées. Un refus est journalisé,
puis le prochain essai commence au moins deux secondes après la fin du précédent. Aucun clic en mode automatique.
`_sent`, la phase du dialogue et la demande empêchent une répétition ; la correction explicite de Romo autorise
une nouvelle mesure. Le compteur de déposes est incrémenté après trajet réussi, une seule fois ; la notification ne le réincrémente pas.
Les échecs de prise, erreurs matérielles et ruptures de liaison restent distincts des refus temporaires de vision.
Validation : tests de temps simulé, contrôleur complet et TCP local ; aucune validation matérielle par l'agent.


### Allègement ciblé de l’attente Romo (4 décembre)

Le profilage de sept captures locales confirme le coût des appels répétés à `analyse` et au recalage ArUco.
`AutoController.turn` court-circuite désormais la vision de prise quand `RomoAutomation.awaiting()` est vrai :
seuls la mesure Romo à sa cadence, l’actualisation de la vue brute et les compteurs continuent. Dès qu’une nouvelle
prise est autorisée, une observation complète est recalculée ; aucune ancienne cible n’est réutilisée.
`camera_pose.validate_frame` partage la validation par image entre le service et la validation finale du lot.
Un lot déjà invalide s’arrête immédiatement ; une mesure acceptée requiert toujours sept images neuves et les mêmes
contrôles de centre/angle. Les refus multiples listent jusqu’à quatre formes et leurs X/Y relatifs au carré.
La variable `_correction` devenue inutilisée est retirée du coordinateur, sans suppression de fichiers.

Commande sans caméra, bras ni réseau : `python scripts/profile_vision.py <dossier-capture>` ; options `--scene`,
`--shape`, `--rounds`. Référence locale : `outputs/diagnostic-vision/tim-20261204-085553-d70e56`.
Sur trois répétitions après échauffement : étoile-1 refusée dès image 1, calcul médian 0,4079 s pour sept images
contre 0,0581 s pour une ; même refus. Rond-1 accepté : 0,4123 s contre 0,4119 s, sept images analysées dans les deux
cas. Ces temps excluent l’acquisition des images, le GPU et les mouvements ; ils ne constituent pas une mesure du
cycle réel ni une preuve que les tremblements sont résolus. Aucun réglage caméra ou moteur changé.


### Triangle non retrouvé après un raté et remise à zéro (4 décembre)

L’état local à 12:30:17 décrit une pince fermée sur rien, puis une reprise prévue ; à 12:30:18, aucune pièce
réservée conforme n’est trouvée et l’ancien sélecteur déclenche `ABANDON_IA`. Le terminal joint ne contient pas
le dialogue Romo, donc c’est l’état local qui établit cette succession ; il ne dit pas si la pièce était masquée,
déplacée ou rejetée par le classement. `RomoAutomation.select` attend maintenant six secondes d’observations,
bras verrouillé, avant `_unavailable`. Si la pièce revient, une observation actuelle sert à la reprise.
Une indisponibilité persistante ou des prises récupérables épuisées émet `PICK_FAILED` local, transmis en
`FORME_ABSENTE@`, puis `ATTENTE_DEMANDE`. TCP exige le repos et le verrou avant cette notification ; une phase
incompatible ne peut pas annoncer cette absence. Ne pas utiliser cette transition après une dépose déjà réalisée.

`POST /reset-stats` enregistre une demande identifiée dans `stats-reset.json`. Le contrôleur la consomme une seule
fois au début d’un tour et remet seulement ses compteurs déposées/jetées/échecs à zéro. L’essai bloquant en cours
finit avant ce tour, l’index de case et les limites de tentatives restent conservés ; aucun enregistrement n’est
effacé et aucune commande de marche n’est émise. Les messages de mesure donnent la cause en français, les X/Y des
objets multiples et les seuils de stabilité, sans multiplier les calculs. Validation logicielle uniquement.


### Validation manuelle de conformité (4 décembre)

`POST /validate-piece` accepte uniquement le numéro et l’identifiant d’observation affichés. La file courante doit
encore contenir cette pièce non conforme, de forme connue et en attente ; l’image de `comparison_snapshot` doit avoir
exactement le même identifiant. Une requête périmée, en cours de prise ou répétée est refusée. Le serveur conserve
le JPEG original, le verdict/motifs initiaux, le centre tapis et la boîte pixel avec `operator_conform=true` dans
`manual-validations/labels.jsonl` ; aucune image n’est envoyée à un service externe. Les 32 dernières demandes servent
de boîte de réception locale. Le contrôleur ne considère que les demandes postérieures à son démarrage et datant
de 30 secondes au plus. Une correspondance unique de même forme/couleur dans un rayon de 10 mm crée une copie validée
de la détection fraîche, sans modifier la détection source ni les seuils. L’autorisation est consommée avant un essai,
y compris raté : revalider si une nouvelle correction est nécessaire. Les duplicatas proches sont consommés ensemble.
Une pièce manquante ou ambiguë annule la correction, pas le verrou de zone. La validation n’est pas un bouton de marche
et ne force ni portée, ni nombre d’essais, ni réservation Romo. Ces exemples sont destinés à un examen ultérieur ;
aucun apprentissage en ligne ou entraînement SmolVLA n’est ajouté. Tests sans matériel seulement.

La validation de la prise est également portée au contrôle de sa dépose hors Romo : la conformité manuelle dispense seulement de rejuger le même verdict, jamais de retrouver une unique pièce de la bonne forme dans la case. L’événement conserve `operator_validated`.

### Compteurs de prise et de confirmation (7 décembre)

Quand le runner réussit mais `_report_delivery` refuse la confirmation hors attente Romo, `AutoController` incrémente `unconfirmed`, sans incrémenter `failed`. L’interface affiche « prises ratées » et une indication séparée des déposes à vérifier. `delivered` compte les trajets conformes terminés, avant toute confirmation caméra ; une mesure refusée hors Romo ne coupe pas le tri. Aucune mesure, coordonnée ou confirmation Romo n’est inventée. Les quatre compteurs sont réinitialisés ensemble. Régression testée sur une dépose exécutée mais non reconnue par la caméra.


### Démonstration locale chronométrée (7 décembre)

`POST /demo` enregistre dans `control.json` une commande identifiée avec `seconds` égal à 0, 120 ou 300 uniquement.
Le point d’entrée est soumis au même refus de mouvement quand Romo est actif. `_demo_mode` démarre une échéance
monotone à la première observation de la commande et la vérifie entre essais bloquants ; le trajet en cours finit
avant tout arrêt chronométré. Une commande Pause, mode normal ou OFF remplace la commande et annule la démo.
Les quatre formes reconnues sont prises indépendamment de leur verdict de conformité, sur une copie de la détection.
La démo conserve les réglages et verdicts Auto : les conformes vont à leur case de forme habituelle,
les non-conformes à la poubelle. Elle attend si la case visée est occupée, sans changer de destination.
La limite de tentatives reste active. Une reprise ambiguë revient à une observation fraîche.
La démo ne communique pas avec Romo.

Après un trajet réussi, l’événement de dépose est `demo_executed` et non une mesure confirmée : aucune mesure de
coordonnées ni confirmation de qualité n’est prétendue. Le compteur « déposées » compte dans ce mode les trajets
exécutés ; le journal des essais garde `demo=true` et le verdict automatique initial. Aucun label d’opérateur ou
apprentissage en ligne n’est créé. Interface : durée, démarrage, arrêt et temps restant ; arrêt effectif après la
pièce en cours. Validation sans matériel : échéance, attente sans pièce, cases libres, limite d’essais et refus Romo.

### Comparaison DJI en condition de dépose (7 décembre)

Option `so101 auto --compare-dji CONFIG`, jamais activée implicitement. Le processus conserve les trois
caméras et les entrées SmolVLA, remplace uniquement l’étape de contrôle après dépose conforme par une
comparaison indépendante, puis force la pause. `run_session` n’instancie aucun lien Romo dans ce mode.
Les acquisitions dessus/DJI démarrent en parallèle après 1 s de repos mesuré ; la DJI est ouverte par son
nom DirectShow dans un sous-processus limité à 15 s pour qu’un blocage du pilote ne bloque pas la session.
Les sept images et les règles de validation sont celles de `camera_pose`, sans relâcher les exigences
quand une caméra refuse. Chaque caméra a sa propre référence vide et ses propres paramètres optiques.

La préparation DJI est expérimentale : quatre ArUco du tapis (géométrie déjà connue), hauteur verticale
63 cm fournie par Tim, ajustement focale/distorsion radiale/pose. La hauteur du dessus des pièces à
13,4 mm est prise en compte par le détecteur existant. Flux USB observé : 1920 × 1088 avec portrait utile
608 × 1080 ; retrait des seules bandes noires, aucun agrandissement artificiel. Erreur de reprojection
sur la nouvelle référence : environ 0,53 px. Le centre principal est supposé au milieu du cadrage utile ;
ce modèle n’est pas une calibration métrologique indépendante sur mire, et les côtés visibles d’une pièce
peuvent encore biaiser le contour. Aucune calibration existante n’est remplacée.

Le bilan compte chaque dépose testée une fois : reconnaissance correcte sur 7 images, mesure complète,
paires comparables, médiane/max de l’écart XY et nombre de paires à moins de 3 mm et 5°. Les angles sont
comparés selon leur symétrie (étoile 72°, hexagone 60°, triangle 360° ; cercle sans angle). Les refus sont
conservés, pas remplacés par des coordonnées théoriques. Les images et le journal JSONL hors Git permettent
une reprise hors matériel. Les déposes où une seule caméra réussit restent dans le dénominateur mais ne
permettent pas de conclure sur l’erreur de coordonnées. `accuracy_validated=false` reste explicite.

Premiers tests caméra seule : le simple seuil rouge était stable mais le détecteur complet DJI refuse le
triangle (double objet sur un lot, confusion cercle sur un autre ; ce dernier ne reconnaît correctement
la forme que sur 1/7 images). Le mode comparatif sert justement à mesurer cette limite. Pas de promesse
de 100 % ni de précision absolue à ce stade. Le test complet avec prise/dépose et positions connues reste
à effectuer par les opérateurs. Sources : modules et commandes listés dans le [processus 5](architecture/05-deposer-verifier.md).


Correction de synchronisation du comparatif : le signal de fin du trajet précède d’un tour de contrôle
la mise à jour du repos mesuré. Le comparatif attend désormais jusqu’à 5 s pour obtenir 1 s de repos
continu avant l’acquisition. Un délai dépassé conserve l’événement avec `attempted=false` et augmente
`not_acquired`, sans augmenter le nombre `camera_attempts` utilisé comme dénominateur des succès caméra.
Les vrais refus de détection/orientation restent des échecs de mesure. Le contrôleur ne commande aucun
mouvement supplémentaire pour atteindre ce repos. Correction vérifiée sans matériel ; nouveau cycle réel à tester.

### DJI rapprochée, repère fixe sur carré (7 décembre)

Tim a placé la DJI à 26 cm, sans gêner le bras de Pierre. Le triangle passe d’environ 20 × 24 à
56 × 76 pixels dans le portrait utile ; un seul ArUco (ID 1) reste visible. Variante expérimentale
`--fixed-square --square-mm 100 100` de `scripts/dji_compare.py prepare` : le carré mesuré fournit
quatre coins métriques, et le marqueur de 48 mm contraint la focale et la distorsion. Une homographie
sur le marqueur ne sert qu’à trouver et ordonner le carré. Les lignes du bord intérieur sont ajustées
robustement (Huber), puis intersectées ; les coins bruts variaient jusqu’à 10 px avec les reflets.
La position et l’orientation du marqueur par rapport au carré sont ajustées, au lieu de contraindre
le ruban à une ancienne position de marqueur approximative. La hauteur verticale de 26 cm lève une
ambiguïté d’échelle du modèle perspective ; les projections utilisent la hauteur de pièce existante.

La pose est ensuite fixe : garde sur les coins ArUco (3 px maximum), les coins ajustés du carré
(4 px maximum) et la résolution de transport. Une origine Romo modifiée exige une nouvelle préparation.
Un marqueur ou un bord masqué fait refuser le lot. Cette variante ne modifie pas `camera_pose` ni
le parcours normal d’envoi à Pierre. Les profils et références de la DJI à 63 cm sont conservés.

La nouvelle référence à 26 cm, confirmée vide, a été analysée ; l’erreur de reprojection du profil
avec lignes ajustées est environ 0,58 px. Les sept images suivantes passent les gardes du repère,
mais le détecteur complet retourne jusqu’à trois objets sur un triangle : la face est classée orange,
les flancs rouges sont raffinés en contours qui se recouvrent. Aucun lot validé ni angle fiable n’est
annoncé. Le repère fixe est testé géométriquement sans matériel et sur images réelles ; sa précision
absolue et le cycle robot à cette hauteur restent non validés.


### Résolution du découpage de mesure DJI (7 décembre)

Le détecteur d’origine utilise une couleur pour nommer une forme : une face du triangle vue orange
est donc nommée cercle, et ses flancs rouges raffinés séparément produisent deux triangles. Le nouveau
chemin réservé au comparatif fixe (`auto/dji_measure.py`, `geometry_topface_v1`) part des composantes
chromatiquement différentes du fond, sépare déterministement face claire/flanc sombre en Lab, puis
borne la distance à la couleur médiane de la face. Cette borne corrige l’inclusion de pixels de flancs
qui déformait la pointe dans la troisième pose. Il ne fusionne pas les composantes pour satisfaire la
forme demandée. La géométrie dans le plan du dessus de pièce, et non la couleur orange/rouge, nomme
la forme. Les trois côtés d’un triangle sont ajustés robustement et intersectés ; la pointe est
choisie selon 31/31/28, avec marge de quantification adaptée aux pixels (0,10 à environ 20 px, plancher
0,05 à partir de 40 px). Un triangle équilatéral ne reçoit pas de pointe inventée. Le détecteur natif
et le chemin Romo de production sont conservés.

Le garde sur ArUco reste à 3 px maximum. Les reflets font parfois varier un seul coin de ruban d’un
peu plus de 4 px sans mouvement du marqueur : le contrôle du carré utilise désormais l’écart médian
≤ 4 px, avec un plafond individuel de 8 px. Un déplacement cohérent du carré, un déplacement du
marqueur ou un ruban illisible reste refusé ; aucun recalage silencieux n’est appliqué.

`measure_images` expose séparément une position si les sept images contiennent une seule pièce de la
bonne forme, à moins de 2 mm d’écart, dans le carré. L’échec de pointe ne supprime plus ces X/Y du
comparatif ; `ok` reste faux tant que les règles complètes d’orientation ne passent pas. Le bilan
distingue paires de positions et paires de poses complètes. Ni cette position partielle ni l’angle
refusé ne sont envoyés à Pierre.

Rejeu avant/après sur les mêmes fichiers : `python scripts/dji_compare.py replay CONFIG DOSSIER_IMAGES...`.
Trois lots réels du triangle (21 images, trois orientations) passent : environ (73,70,24°),
(72,73,84°), (75,75,−134°) dans le repère du carré, variations maximales internes ≤ 0,32 mm et 1,7°.
Un lot frais suivant passe (75,74,−134°), variation 0,09 mm et 0,44°. Ces mesures démontrent une
stabilité sur ces scènes, pas leur vérité métrique ni angulaire : aucune orientation de référence
n’a été mesurée au rapporteur. Le gain après cycle automatique et l’accord avec la caméra actuelle
restent à mesurer ; cercle/hexagone/étoile ne sont vérifiés que sur synthèse. Tests : couleur orange
sur triangle, flanc rouge, rotations sur 360°, équilatéral ambigu, deux pièces distinctes, autres
formes et fond vide. Aucun mouvement de bras ni transmission n’a été exécuté pendant cette correction.


### Garde ArUco et premier comparatif après cycle (7 décembre)

Le cycle réel prise/dépose a enregistré sept images par caméra. Le maximum de déplacement des coins
ArUco DJI varie seulement de 3,003 à 3,045 px, affiché « 3,0 px » ; le garde initial `max > 3` refusait
tout le lot. La médiane est environ 2,6 px et le déplacement est cohérent. Le garde utilise désormais
médiane ≤ 3 px, maximum ≤ 5 px et résidu autour de la translation médiane ≤ 1,5 px. Un déplacement
cohérent de 3,5 px est explicitement testé et refusé, ainsi que les grandes déformations. Le contrôle
du ruban et la caméra figée sont conservés : aucun étalonnage n’est déplacé pour faire coïncider les mesures.

Rejeu strict avec ces gardes : DJI détectée sur 7/7, position locale (67,27 ; 85,18 mm), angle −94°,
variation 0,12 mm / 0,47°. La caméra actuelle donne (66,57 ; 81,89 mm), angle −91°. Écart signé DJI −
dessus : (+0,70 ; +3,29 mm), distance 3,364 mm ; écart d’angle 3°. Les coordonnées entières du protocole
masquent une partie de cet écart (3 mm après arrondi). Le comparatif conserve les positions décimales
pour son bilan. Cette paire dépasse légèrement la cible XY de 3 mm et ne valide pas encore la précision
absolue. Pas de compensation à partir d’une seule pose. Acquisition nouvelle après correctif à faire
par les opérateurs ; le rejeu a conservé l’événement de refus original et écrit un diagnostic séparé.


### Bilan quatre formes et correction du cercle (7 décembre)

Session réelle enregistrée : triangle, cercle, hexagone, étoile. Mesures complètes : dessus 1/4,
DJI 3/4. Triangle et étoile ont des positions valides sur le dessus mais pas d’angle valide ;
le dessus découpe l’hexagone en deux objets. La DJI refuse le cercle d’abord sur le ruban ;
le rejeu révèle ensuite une forme ronde classée inconnue sur six images. Le cercle a une solidité
≈ 0,96 mais un remplissage par cercle englobant de 0,81–0,85 : quelques points saillants du contour
rendent le critère non robuste.

Corrections réservées au comparatif : `fixed_batch_camera` exige les sept gardes ArUco, trouve le
ruban sur les sept images puis contrôle la médiane des quatre coins. Les limites numériques du
ruban sont conservées ; une translation réelle persistante est testée et refusée. Le cercle est
reconnu après normalisation elliptique de l’analyse de contour (axes de rapport ≤ 1,35), test
prioritaire de l’hexagone, remplissage fondé sur le rayon au percentile 95 (> 0,85), et coefficient
de variation radiale < 0,04. Cette normalisation ne transforme ni le centre envoyé au comparatif
ni l’angle métrique de l’hexagone. Tests spécifiques : ellipse légère, hexagone conservé, cercle
avec point saillant, reflet isolé sur ruban et déplacement cohérent.

Rejeu strict des mêmes sept images par forme, avec garde et mesure corrigés : DJI 4/4. Poses :
triangle (66,83,−89°), cercle (73,30,0°), hexagone (22,29,38°), étoile (20,72,56°).
Écarts XY décimaux DJI − dessus : triangle (+1,35 ; +3,99) mm, distance 4,212 mm ; cercle
(−0,22 ; +2,17), distance 2,181 mm ; étoile (−0,89 ; +3,76), distance 3,864 mm. Pas de paire
hexagone et pas de paire angulaire orientée valide dans cette session. Le Y est décalé dans le
même sens, mais varie selon la pose/forme : pas de compensation automatique déduite de trois paires.
La précision absolue reste à contrôler avec des positions mesurées ; le 4/4 après ajustement sur
ces mêmes images est un résultat de rejeu, à confirmer sur de nouvelles acquisitions.


### Recalage borné et exploitation complémentaire des caméras (7 décembre)

La série suivante refusait les quatre lots avant reconnaissance : translation ArUco médiane
3,05 à 3,16 px, déformation seulement 0,29 à 0,38 px, stable pendant chaque lot. Un seuil de rejet
seul rendait le pipeline sensible aux petites translations. `register_fixed_batch` compense désormais
la translation observée (médiane des quatre coins sur sept images), par transformation inverse sur
les images de calcul seulement. Translation maximale 6 px, déformation du marqueur maximale 1 px,
variation inter-images maximale 0,75 px. Les captures originales, le modèle optique, le repère et
les trajets restent intacts ; la translation est journalisée. Pour cette vue quasi fixe, la différence
de parallaxe entre marqueur sur tapis et face de pièce peut encore produire une petite erreur :
ce recalage n’est pas une garantie métrologique et doit être confirmé sur positions connues.

Une photo du cercle montre qu’il masque le ruban : chercher un trou blanc quadrilatéral complet
après dépose était une mauvaise condition d’acquisition. Le carré reste utilisé à vide pour
calibrer et guider, pas pour bloquer la mesure occupée. Les sept lectures du marqueur contrôlent
le recalage. Sur le vert, les ratios sont calculés par rapport à une médiane du fond (filtre 7 px)
pour ne pas découper l’étoile avec les lignes jaunes brillantes ; la géométrie conserve la décision
de forme. Régressions sur étoile à faible contraste et grille, déplacement fort, dérive pendant
le lot, ruban occupé et absence de modification de la calibration.

Sur les huit lots conservés (deux séries de quatre formes), le rejeu corrigé donne 8/8 DJI.
Cinq paires XY sont disponibles : distances 2,338 / 0,971 / 2,447 / 0,470 / 2,046 mm. Les propositions
combinées de test sont 8/8 : cinq positions natives et trois positions DJI en repli ; orientation
DJI lorsque nécessaire. Ce résultat porte sur des données de développement et ne remplace pas
une nouvelle campagne indépendante ni un contrôle à la règle/au rapporteur.

`hybrid_proposal` ne moyenne pas les coordonnées. Il exige une position DJI confirmée, choisit la
position native lorsqu’elle existe et concorde à 3 mm, puis l’angle DJI (ou natif si seul valide).
Un désaccord angulaire > 5° modulo 60/72° selon la forme bloque la proposition ; triangle modulo
360°, cercle sans orientation. Le résultat est limité au journal du comparatif, sans connexion
Romo et sans modification du mode normal de production. Une ROI native guidée par la DJI n’est
pas implémentée à ce stade : la sélection des mesures existantes évite de relancer inutilement la vision.

### Référence DJI de remise en place

`auto/dji_alignment.py` réutilise ORB/RANSAC et les contours de `vision/camera_alignment.py` sur
la zone du tapis proche du carré et du marqueur. La référence copiée provient de la photo vide
exacte de l’étalonnage, et non d’un nouveau cadrage légèrement décalé. Metadata : source, empreinte,
profil, hauteur, recadrage et réglages à conserver. `dji_compare.py align CONFIG` ouvre la seule
DJI avec contours magenta/mélange/direct, écarts dx/dy/rotation/échelle et contrôle du repère.
Vert : ≤ 2 px, ≤ 0,4°, ≤ 1 % et garde métrique valide. Aucune sauvegarde de nouvelle calibration
n’est proposée par le guide. La référence et un aperçu ont été enregistrés et inspectés ; le
recalage manuel réel du lendemain reste à vérifier par les opérateurs.

Série réelle du 7 décembre (journal utilisateur 17:17–17:18) : Logitech 6/10 mesures complètes, DJI 8/10, dont triangles 2/4 contre 4/4. Les six paires de positions diffèrent de 0,3 à 2,5 mm ; les trois paires d’angles non circulaires de 1 à 3°. Les deux refus DJI (forme inconnue sur étoile et cercle) ont une mesure Logitech complète. Le secours Logitech couvre ces refus de reconnaissance dans le comparatif, mais ne couvre pas défaut technique, calibration ou objets multiples. La couverture rétrospective est 10/10 ; la nouvelle sélection reste à confirmer en direct. Le comparatif journalise une proposition non envoyée ; le transport réel journalise les coordonnées uniquement après sendall réussi, sans prétendre à un accusé de réception.


## DJI Osmo Action 6 — preuve PIA du 7 décembre 2026

### Ce qui est livré et ce qui ne l’est pas

La DJI est une caméra de mesure supplémentaire, montée à 26 cm (objectif/tapis), en portrait,
USB Webcam `OsmoAction6`. Son ajout ne change pas les trois images de SmolVLA. Les commandes
exactes de préparation, remise en place et mesure sans bras sont dans
[le guide des outils](guides/outils.md#dji-osmo-action-6-à-26-cm--essai-immobile-et-preuve-pia).
La commande `measure CONFIG --shape triangle` acquiert un seul lot de sept images, ne connecte
ni bras ni TCP et conserve le résultat dans un nouveau dossier ignoré. Une mesure valide sort
avec le code 0, un refus avec le code 2. Les erreurs de capture restent des refus, pas des coordonnées.

La production Romo utilise toujours **la Logitech du dessus pour X, Y et angle**. Le chemin DJI
est pour l’instant un comparatif sans TCP, après dépose, et un diagnostic statique caméra seule.
Le comparatif sélectionne des sources indépendantes : X/Y Logitech si valides, angle DJI si valide,
sinon angle Logitech valide ; DJI seule si la position Logitech manque. La Logitech complète peut
servir seule en cas de non-reconnaissance DJI (forme inconnue ou absence), mais ne masque pas un
problème technique/calibration ou plusieurs objets. Deux positions présentes doivent s’accorder
à 3 mm et deux angles à 5 degrés selon la symétrie. Rien n’est moyenné pour cacher un désaccord.

### Flux et étalonnage vérifiables

Demande DirectShow : 1920 × 1080, 30 images/s. Résolution effectivement décodée et enregistrée :
**1920 × 1088**. Recadrage sauvegardé `[656,0,1264,1080]` : **608 × 1080** pixels utiles.
Le JSON distingue les dimensions attendues du profil des dimensions réellement reçues sur un lot valide.
Profil local : `robot_control_data/dji-comparison/f8427a683f2947fcbffb25ecf9acd6ce/config.json`.
SHA-256 du profil au moment de ce relevé :
`f14cae8532e885e0f0f979aa9b4b528f553dc020dff4867160e92be1ddd43400`.

Ce profil expérimental `fixed_square` contient sa propre focale (437,078 px), distorsion radiale
(k1 = −0,04048), pose et référence vide. Le carré intérieur de 100 × 100 mm, l’ArUco 1 (48 mm)
et la hauteur de 26 cm servent à ajuster le modèle. Résidu de reprojection : 0,584 px ; cela ne
certifie pas l’exactitude physique. Le champ `calibration_validated=false` reste correct.
Les sept observations du marqueur permettent une translation d’image bornée : maximum 6 px,
variation inter-images ≤ 0,75 px, déformation ≤ 1 px. Les images originales restent intactes.
Ce réglage n’utilise pas un décalage choisi à partir de la Logitech. Le carré n’est pas obligé
d’être entièrement découvert après dépose ; sa géométrie est établie sur la scène vide.

La projection se fait dans le plan du dessus de pièce à Z = 0,0135 m, puis en millimètres du tapis.
Conversion de la position vers le repère Romo :
`X_Romo = X_tapis − 438,8` et `Y_Romo = Y_tapis + 172,8`.
Zéro au point rouge (coin intérieur bas gauche du carré), +X droite, +Y haut sur la vue du dessus.
Le protocole utilise des millimètres entiers dans [0,100]. Pour l’exemple [63,83,161], X/Y sont
la position du centre et 161° la direction de la pointe principale, pas les angles articulaires du SO-101.
Triangle : −180..179° ; étoile : une pointe modulo 72° ; hexagone : un côté modulo 60° ; cercle : 0°.

### Mesure illisible, panne et journal

Sept positions stables et cinq angles cohérents sur sept sont requis (cercle excepté).
Un angle illisible peut laisser des X/Y valides, mais aucune pose complète n’est inventée.
En comparatif, l’autre angle valide peut compléter la position ; sinon le refus est conservé,
le bras reste en pause et rien n’est transmis. En production Logitech, un refus reste en attente
et déclenche une nouvelle mesure après deux secondes, sans nouvelle prise.
Une capture DJI bloquée est interrompue au bout de 15 s. Le message indique USB/mode Webcam/aperçus
à vérifier ; ce défaut technique ne déclenche pas le secours de reconnaissance Logitech.
La production actuelle Logitech reste indépendante de la connexion DJI.

Exemple réel de la deuxième série, première dépose :

```text
Comparatif Dessus : X=63 Y=81 mm, angle=163°
Comparatif DJI : X=63 Y=83 mm, angle=161°
Pour Pierre — TEST NON ENVOYÉ : X=63 mm, Y=81 mm, angle=161° ; origine=point rouge ; position=dessus, angle=dji.
```

Exemple de refus :

```text
DJI sans réponse après 15 s : vérifier USB, mode webcam et autres aperçus caméra. Aucun envoi à Pierre.
```

En production, un journal `Coordonnées transmises à Pierre` est écrit seulement après l’écriture
TCP `FORME_PRESENTE,<forme>,<x>,<y>,<angle>@` réussie. Cela atteste l’écriture, pas un accusé
indépendant de réception de Pierre. Le comparatif dit toujours TEST NON ENVOYÉ.

### Résultats réels et pièces jointes

| Série réelle du 7 décembre | Logitech complète | DJI complète | Proposition combinée |
|---|---:|---:|---:|
| Première série, avant secours Logitech | 6/10 | 8/10 | 8/10 en direct ; 10/10 en rejeu après ajout du secours |
| Deuxième série neuve, après secours | 6/10 | 9/10 | **10/10 en direct** |

La deuxième série contient sept paires XY à 0,1–2,2 mm d’écart et quatre paires d’angles non
circulaires à 1–2°. Le compteur `paired=5` inclut un cercle dont l’angle n’est pas comparable.
Cinq tentatives de prise vide figurent aussi au journal : **10/10 est la disponibilité de mesure
après dépose**, pas une réussite de prise sur chaque tentative. Échantillon limité, poses surtout
regroupées près des cases habituelles ; pas une couverture exhaustive du carré ni un taux garanti.
La précision absolue reste à mesurer avec un gabarit et un rapporteur indépendants.

Preuves locales réunies dans `outputs/pia-dji-2026-12-07.zip` : `carre-vide.png` (608 × 1080),
`triangle-mesure.png` (transport original 1920 × 1088), profil, journal JSON des dix cas,
manifest des sources et SHA-256, notice. Ces photos/données restent **hors Git**, conformément
à AGENTS.md ; l’archive est à joindre séparément aux livrables PIA.
Source de la deuxième série : profil ci-dessus, sous-dossier
`runs/65163c0c2b8844728be752e9fecacdd7/results.jsonl`.
Triangle illustré : événement `843b5b6c473b4616b800e028f71899f5` ; DJI mesurée [63,83,161],
Logitech mesurée [63,81,163], proposition [63,81,161] non envoyée.
**Aucune photo retrouvée ne possède une pose indépendamment connue.** Cette capture montre une pose
mesurée, pas une vérité terrain. Le prochain essai statique doit enregistrer aussi les cotes et
l’orientation au rapporteur pour certifier l’exactitude ; elles ne sont pas déduites des caméras.

### Validation logicielle de ce commit

Les tests de `test_dji_static_measure.py` ont d’abord échoué (commande absente, puis délai non traduit),
puis passé : persistance du profil/pose, conservation d’un refus et absence de réponse après 15 s.
Tests ciblés : `python -m pytest -q tests/robot_control/test_dji_static_measure.py tests/robot_control/test_camera_comparison.py`
(22 tests). L’aide réelle `python scripts/dji_compare.py measure --help` a été exécutée avec succès.
Suite complète exécutée : `.venv\Scripts\python.exe -m pytest -q`, **1 065 tests réussis,
9 ignorés**, code de sortie 0. Le rejeu CLI du lot triangle enregistré retrouve [63,83,161],
avec sept images reconnues et variation interne de 0,087 mm / 0,397° ; ce n’est pas une
précision absolue. La commande statique a été testée avec acquisition simulée, pas en live.
Le SHA du commit est fourni avec la livraison ; `git show --stat <SHA>` retrouve les sources.
Aucun bras ni caméra live n’a été commandé lors de cette préparation de commit ; les séries réelles
ci-dessus ont été exécutées auparavant par les opérateurs et les images enregistrées ont été inspectées.


## Production DJI/Logitech et nouvelle référence — 8 décembre 2026

La section PIA du 7 décembre décrit l’état historique avant intégration TCP. Depuis ce commit,
`rollout_v2.py` construit le fournisseur `link/dual_camera.py:production_camera_measure` pour
le mode normal. Un profil local explicite active la sélection commune au comparatif. Sans
profil activé, le journal indique Logitech seule. La production ne dépend pas du fichier de
référence de remise en place : elle lit le profil fixe et sa propre image vide.
Le fichier local `robot_control_data/link/dji.json` choisit le nouveau profil
`robot_control_data/dji-comparison/176edf3b175247689a8d4ecba25fbb1b/config.json`.

Nouvelle référence capturée avec confirmation humaine (tapis vide, 26 cm, bras immobiles) :
1920 × 1088 reçus, recadrage [0,0,1920,1080], 1920 × 1080 utiles en paysage, ArUco 1,
carré 100 × 100 mm, résidu 0,984 px. L’ancien profil portrait reste intact. Le modèle reste
expérimental et `calibration_validated=false` : l’exactitude absolue n’est pas certifiée.
Un nouveau lot live triangle donne X=72,33 Y=71,05 mm, pose arrondie [72,71,−37] ; sept images
reconnues, dispersion 0,0776 mm / 0,2078°. Résultat local :
`robot_control_data/dji-comparison/static/edeb976ff6db47d187070d6537ae5305/measurement.json`.
Ce sont des variations internes, pas une erreur par rapport à une vérité terrain.

La mesure native n’est plus un préalable obligatoire à la DJI : les acquisitions se font en
parallèle. Un défaut de la Logitech peut donc laisser une mesure DJI valide. Les règles de
sélection restent celles testées : X/Y Logitech si valides, angle DJI si valide ; DJI seule
si nécessaire ; Logitech complète en secours de non-reconnaissance DJI, pas de panne technique.
Deux positions présentes doivent s’accorder à 3 mm et deux angles à 5° selon la symétrie.
Un angle absent n’est jamais remplacé par zéro, sauf cercle. Le repère et les unités ne changent pas.

Le service Romo appelle `fresh` à la proposition puis à la confirmation : chaque appel écrit un
nouveau lot dans `robot_control_data/link/measurements/`, avec sources, refus et SHA-256 du profil.
La pose proposée reste non envoyée dans ces fichiers ; seul le journal du transport confirme
une écriture `FORME_PRESENTE`. Le contrôle de session/demande, la limite de fraîcheur 30 s,
la cohérence entre les deux propositions à 2 mm / 5°, le repos mesuré et la zone restent ceux
de `service.py`/`panel.py`. En cas de refus, l’automate retente après deux secondes sans nouvelle
prise. La capture DJI a un délai maximum de 15 s ; une panne laisse l’échange en attente.

Tests sans matériel : indépendance des acquisitions, secours validé, refus technique/désaccord/
angle absent, repos avant/après, deux acquisitions au service avant mise en file de la pose,
configuration locale absente et profil activé introuvable. Le lot triangle live ne connecte aucun
bras ni TCP. Le cycle réel complet avec Pierre après ce changement reste à valider.

Validation finale du 8 décembre : suite complète `.venv\Scripts\python.exe -m pytest -q`, **1 075 réussis, 9 ignorés**, code 0. Le fournisseur de production rejoué sur les dix événements réels du 7 décembre retrouve les dix poses sélectionnées du comparatif, sans TCP ni moteurs. Les sources live du nouveau profil ne sont pas une validation du cycle complet des deux bras.


### Validation DJI intégrée au démarrage (8 décembre)

Le recalage de démarrage (`modes/camera_check.py:run_align`) vérifie désormais la DJI après les
vues dessus/paysage/PC, lorsque le même profil local que la production est activé. Le guide
`auto/dji_alignment.py:run_guide(require_confirmation=True)` affiche les indicateurs d’alignement
(dx/dy ≤2 px, rotation ≤0,4°, échelle ±1 %) et du repère à titre d’aide. Sur demande des opérateurs,
Entrée confirme manuellement le placement même si ces indicateurs ne sont pas verts. Les contrôles
métrologiques de production ne sont pas modifiés. Annulation, fermeture, défaut de flux ou
profil illisible renvoient un code non nul : le menu 1 ne photographie ni ne démarre alors la cellule.
Le flux DJI est libéré avant la suite. Les trois références natives et le profil DJI sont séparés ;
aucune référence n’est automatiquement remplacée par cette validation. Les contrôles moteurs
restent dans Plus → 4 et aucune quatrième entrée n’est ajoutée au modèle entraîné.

Tests TDD : validation explicite du profil activé, annulation/erreur, configuration absente ou
désactivée, ordre des trois vues puis DJI, touches et simulation de la boucle GUI sur sept images
avec contrôle de la fermeture du flux. L’essai réel de cette nouvelle étape avec Entrée par
l’opérateur reste à faire ; pas de mouvement ni de GUI matériel lancé pendant les tests.

Validation logicielle de cette étape : suite complète **1 082 tests réussis, 9 ignorés**, code 0. Le contrôle visuel par l’opérateur sur les quatre caméras réelles reste à confirmer ; les tests GUI emploient un flux simulé.


### Paquet vidéo DJI invalide au démarrage (8 décembre)

Le journal réel confirme les trois vues natives validées et l’ouverture de la quatrième DJI,
puis `Invalid data found when processing input: avcodec_send_packet()`. Le lancement est
correctement annulé, mais un paquet isolé pouvait donc interrompre tout le guide. PyAV installé
15.1.0 expose `InputContainer.demux` et `Packet.decode` ainsi que `av.error.InvalidDataError`.
Le lecteur partagé `hardware/dji.py:decoded_frames` décode désormais chaque paquet, ignore
uniquement `InvalidDataError` et laisse remonter les autres erreurs. Trente paquets invalides
sans image valide font échouer le flux. Le compteur est remis à zéro après une image valide.
La capture de mesure garde en plus son délai externe de 15 s. Le guide efface tampon et
statut vert dès qu’un paquet est rejeté : sept nouvelles images valides précèdent la validation.
Tests : corruption isolée puis reprise, remise à zéro du budget, corruption persistante,
erreur matérielle propagée et contrôles du guide. Aucun nouveau flux matériel ouvert ni
mouvement commandé pendant cette correction ; reprise réelle à confirmer par l’opérateur.


### Recalibration après dérive de référence et marges en pixels (8 décembre)

Le journal du premier échange réel confirme la communication et la dépose de l’hexagone ;
la DJI refuse ensuite une translation stable 33,80–33,87 px, déformation 4,05–4,08 px. Ce refus
n’est pas un échec TCP. La référence a été reprise à vide sur confirmation des opérateurs,
bras immobiles, objectif toujours à 26 cm : profil `a0800855df3340ae98b61fd73ce01ad5`, image utile
1920 × 1080, ArUco 1, carré 100 × 100 mm, résidu de reprojection 1,84 px. Le précédent profil
reste conservé ; le fichier local de production choisit le nouveau et impose un redémarrage.

Les nouveaux profils fixes enregistrent `registration_limits_px` : translation stable 12 px,
déformation 2,5 px et variation inter-images 1,5 px, contre 6/1/0,75 dans les anciens profils.
Le lecteur vérifie des nombres finis strictement positifs, plafonnés à 20/4/3 ; le résultat
conserve les marges effectivement appliquées. Ces choix opérationnels tolèrent davantage de
bruit à la résolution de 1920 pixels ; ils ne sont pas un certificat d’erreur métrique ni une
compensation numérique choisie pour faire coïncider les caméras. Le déplacement de 34 px reste
refusé, même avec ces marges : la nouvelle préparation traite la dérive observée. La géométrie,
les exigences de forme/angle et l’absence de coordonnées fictives sont conservées.

Premier test live hexagone avec le nouveau profil : 7/7, [21,21,12], centre [20,84;21,34] mm,
dispersion 0,0643 mm/0,5494°, translation résiduelle 0,709 px, déformation 0,214 px.
Second test statique des deux caméras : Logitech refusée (deux objets), DJI 7/7, [21,21,12],
centre [20,78;21,35] mm, dispersion 0,1117 mm/0,4209°, translation 1,06 px, déformation 0,298 px.
La sélection combinée retient position et angle DJI. Aucun bras ni TCP n’a été ouvert par ces
tests caméra ; aucune mesure envoyée à Pierre. Les deux poses arrondies sont identiques, mais
une vérité terrain indépendante et le nouveau cycle réel de production restent à valider.
Les résultats sont sous `robot_control_data/dji-comparison/static/1c88a62c03a049bdb8d067dbb44b96a3/`
et `outputs/dji-recalibration-check/` (hors Git).

Tests TDD des marges : cas 8 px de translation/2 px de bruit auparavant refusé, déplacement
34 px toujours refusé, valeurs invalides/non finies/excessives rejetées ; tests de sélection
et production conservés. Le motif d’échec DJI est propagé dans le refus combiné pour permettre
un diagnostic sans rechercher une autre ligne du journal.

### Optimisation et concurrence du 8 décembre

Le calcul couleur/forme DJI est limité au rectangle entourant le carré projeté, avec marge de
filtrage et restitution des coordonnées pixels originales avant projection. Aucun redimensionnement
ni changement d’intrinsèques. Six lots de production rejoués : 3,46–4,04 s avant, 0,61–0,73 s après,
poses identiques pour les trois lots acceptés et mêmes trois refus. Mesures CPU locales, pas un taux
de réussite indépendant. Le worker vidéo est séparé des imports lourds de métrologie et acquiert
sept images consécutives après quinze images valides de chauffe ; deux acquisitions fraîches distinctes
restent requises. Le journal mesure chaque caméra en parallèle et le délai avant envoi effectif.
Sources : `auto/dji_measure.py`, `hardware/dji.py`, `link/dual_camera.py`, `link/automation.py`.

`parallel_trash` est une option locale désactivée par défaut, activée ici après confirmation de
Pierre et Tim de la séparation des trajets des bras. Elle autorise le choix « poubelle » en phase
`ROMO_EN_ZONE`, après réservation et accord au repos. Une correction rétablit le verrou des nouvelles
prises ; le tri courant finit avant la mesure. Aucun bras piloté par l’agent pour cette validation.
La correction de conformité conserve la photo et les deux verdicts ; elle ne réentraîne pas le modèle.

Enregistrement brut `20261208-101835` envoyé sur le dataset privé
[Wall-E-Romo/sessions-auto-2026-12-08](https://huggingface.co/datasets/Wall-E-Romo/sessions-auto-2026-12-08) :
14 791 fichiers, 9 860 lignes de contrôle, 4 930 groupes d’images à trois vues, 348,6 s et six débuts de prise.
Archive ZIP sans transformation de 1 034 171 166 octets, SHA256
`a39df34de5ed4061f9231fa0180c1d5f5113cc252d3c7d4357172169c2a1f54d` ; taille et empreinte distantes vérifiées.
Format WALL-ERecorder natif : conversion nécessaire avant entraînement LeRobot ; originaux locaux intacts.

### Verdict mémorisé et mesure rapide après refus réels (8 décembre)

Association unique couleur/position (15 mm), premier verdict mémorisé, correction humaine persistante.
Les coordonnées ne sont pas mémorisées pour la prise. Fin du suivi après succès ou trois observations
absentes. Une substitution au même endroit entre images reste indiscernable.
Production `prefer_native=True` : sept images Logitech fraîches, pose complète/stable prioritaire,
sinon DJI et sélection combinée. Le comparatif demeure à deux sources. La confirmation automatique
réutilise le lot immédiatement (âge ≤1 s) et revalide repos/zone/session/demande/unicité ; les clics
manuels gardent leur seconde mesure. Ce changement retire une confirmation visuelle indépendante,
puisque la stabilité temporelle est déjà vérifiée dans le lot ; il ne retire pas les contrôles de zone.
Journal réel : lots à 5,6–5,8 s, refus du second lot après première pose valide [18,10,39]. Rejeu
b6146d9072844463b8c62bfd7a521a8d : même pose calculée en 0,413 s ; pas de caméra ouverte ni TCP.
Ce temps exclut l’acquisition et ne mesure pas un cycle réel. Sources : `auto/controller.py`,
`link/dual_camera.py`, `link/service.py`. Tests de non-envoi sur lot périmé, bras mobile et demande changée.

### Scores explicables du triangle — méthode précédente, remplacée par les médianes

`target/triangle_scores.py` évalue pour chaque sommet les côtés normalisés face au modèle 31/31/28,
les rayons depuis le barycentre géométrique (18,44 mm à l’apex, 16,76 mm ailleurs), l’asymétrie des
côtés adjacents et une base qui ne doit pas être plus longue. Coût combiné : 0,60 erreur de côtés²,
0,25 erreur de rayons², 0,15 (asymétrie² + pénalité de base²). Les scores relatifs utilisent
exp(-(coût−coût_min)/0,0025), normalisé sur 100. Température et poids heuristiques : aucun étalonnage
probabiliste ni indépendance des indices revendiqués. Un score dominant peut rester refusé si
l’ajustement absolu est mauvais ou l’ancien critère d’écart échoue.

Acceptation : meilleur coût et meilleur ajustement des côtés désignent le même sommet, ancien
écart minimal conservé (0,10 natif, minimum 0,05 haute résolution DJI), écart de score ≥15,
erreur de côtés ≤0,18. Puis contrôle inchangé sur le lot : sept positions, cinq angles, dispersion
maximale 2 mm / 5°. La DJI garde ses droites de côtés robustes ; la Logitech garde son triangle
englobant. L’angle de mesure native utilise désormais le centre du triangle ajusté plutôt que
celui du contour bruité ; la prise du SO-101 ne change pas.

Diagnostics : candidats et choix par image dans measurement.json, photo triangle-pointes.png et
scores/chemin dans les logs. Photo et JSON restent hors Git. Une erreur d’image diagnostique ne
bloque pas la métrologie. Tests synthétiques sur 24 rotations, permutations des sommets et refus
d’équivalence/dégénérescence. Rejeu de cinq poses réelles : angles DJI 112,109,−173,57 inchangés,
natif −66 → −67. Seul l’apex de la pose à 112° a été confirmé par l’utilisateur ; pas de nouvelle
validation matérielle ni certitude sur l’interprétation du repère outil de Pierre.

### Médianes métriques et perspective (8 décembre)

À la demande des opérateurs, les coûts combinés et softmax précédents sont retirés du programme.
La fonction `median_apex` calcule les milieux M_i des côtés opposés et les intersections
G_i=M_i+(S_i−M_i)/3. Leur moyenne G donne le centre de gravité ; le choix est argmax ||S_i−G||.
Pour le triangle nominal aigu 31/31/28, les rayons sont 18,439 et 16,763 mm. C’est la pointe la
plus éloignée, pas la plus proche ; la règle ne vaut pas pour n’importe quel triangle isocèle.
Le second rayon doit être séparé d’au moins 1 mm sur la Logitech, de 0,5 à 1 mm sur la DJI
(1,0×min(1,20/taille_px), plancher 0,5 mm). Les distances sont comparées en mm dans le plan à
Z=13,5 mm après rétroprojection par la caméra calibrée (intrinsèques, pose et k1). Ni redimensionnement
ni correction choisie pour rapprocher les deux caméras. Le rendu reprojette aussi les milieux et G ;
il ne calcule pas leurs équivalents par moyenne des pixels, erronée sous perspective.

Tests synthétiques : 24 orientations, permutations, refus équilatéraux/plats et 36 combinaisons
caméra oblique/distorsion/rotation. Certaines vues choisiraient le mauvais sommet en comparant les
pixels bruts ; les médianes métriques retrouvent l’apex attendu. Rejeu des quatre captures DJI :
112,109,−173,57° inchangés. Pour la pose à 112°, rayons S1=18,03, S2=17,35, S3=19,47 mm : S3 retenu,
conforme à la confirmation humaine précédente. Vues natives variables sous la référence vide
actuelle, non revendiquées comme nouvelle validation. Pas de moteurs ni TCP pendant le rejeu.
