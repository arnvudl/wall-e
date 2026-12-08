# ADR-005 : angle et centre envoyés à Romo dans le zéro de Pierre

- Statut : **accepté** (Arnaud et Tim, 08/12/2026). Codé pour l'examen : points 1 et 2, et le choix du point 5 dans `calibration/link/romo_frame.json` (clé `pierre`, modifiable dans l'onglet Romo de la page : décalage par forme en degrés entiers de −360 à 360 et mode pose/pince), dans `robot_control/link/romo_zero.py`. Points 3 et 4 (pointe la plus probable, jeu annoté) : après l'examen ; d'ici là, la pointe reste choisie par le code actuel de Tim.
- Date : 08/12/2026.
- Périmètre : `robot_control/link/camera_pose.py`, `robot_control/target/triangle_scores.py`, `robot_control/link/protocol.py`, `calibration/link/romo_frame.json`, l'interface (réglages), le journal des envois, un jeu d'images annotées (nouveau, voir point 4).
- Sources : photo du puzzle de Pierre (son zéro = « 0,0,0 »), photo annotée de ses axes par Arnaud, lecture du code actuel, journal et images de l'essai du 08/12, vérification de Tim (DJI 03.png recoupée avec l'image 004340).

## Contexte
Pierre reçoit `FORME_PRESENTE,forme,x,y,angle` et dépose mal le triangle. Lecture du code actuel :
1. **Position** : nous envoyons le centroïde du contour (intersection des médianes). Le 0,0 de Pierre est le centre de la boîte du triangle, c'est-à-dire le milieu entre la pointe et le milieu de la base. Pour le triangle 31/31/28 mm (hauteur h = 27,66 mm), l'écart est de h/6 = **4,6 mm** vers la pointe. Pour le rond, l'hexagone et l'étoile, les deux centres sont confondus.
2. **Angle** : nous envoyons θ, la direction centre → pointe dans le repère du tapis (0° = pointe vers +X). Aucun décalage n'est appliqué.
   Le repère de Pierre a les mêmes axes : sur sa photo, X (bleu) pointe vers le haut et Y (rouge) vers la gauche. Son zéro place la pointe du triangle vers **+Y**, ce qui correspond à notre 90°.
3. **Pointe** : elle n'est que 1,7 mm plus loin du centroïde que les deux autres coins (18,4 contre 16,8 mm). Une pointe mal choisie donne une erreur de ±120°.
4. **Caméra et ArUco** : une pose de caméra fausse décale ou tourne toutes les pièces de quelques mm et d'environ 1°. Elle est refusée au-delà du seuil de reprojection. Ce n'est pas la cause d'erreurs de 90° ou 120°.
5. **Journal de l'essai du 08/12 (10:16–10:24)** : les angles partent bruts. Hexagone à 25° et étoile à 52° acceptés. Triangle envoyé à −107° (mesure DJI ; la Logitech n'a pas trouvé la pointe sur 6/7 puis 4/7 images) : pas de prise, puis la liaison est coupée par Pierre.
   - Tim a vérifié à l'œil sur l'image DJI : pointe vers le bas, un peu à gauche, ≈ −110°. **La DJI avait la bonne pointe.**
   - **La seule erreur est le zéro de Pierre** : avec le décalage de −90° ci-dessous, il aurait reçu 163°.
6. **DJI et Logitech** :
   - La DJI est presque à la verticale, à 26 cm : le triangle est net et la pointe évidente. Elle ne voit qu'un ArUco ; le marqueur sert seulement à repérer et ordonner le carré de ruban de 10 × 10 cm, et la pose de la caméra est ajustée sur ses 4 coins (`robot_control/auto/dji_fixed_square.py`).
   - Sur la Logitech, le triangle fait une trentaine de pixels : chaque coin est flou sur 1 à 2 mm, et le flanc vu de biais allonge la silhouette.
7. **Mise à plat** : elle existe déjà, mais sur les points du contour, pas sur l'image. Le contour est trouvé sur la photo brute puis chaque point est ramené à plat en mm sur le plan du dessus des pièces (13,4 mm).
8. **Simulation sur triangles de synthèse (500 tirages par cas)** : la superposition de la forme exacte ne trouve pas mieux la pointe que les 3 coins (bruit 0,8 mm : 22 faux contre 16 ; bruit 1,2 mm : 61 contre 64). Coût : environ 2 ms par mesure (3 coins : 0,25 ms), négligeable devant les 0,6 s de la chaîne. **Aucune mesure sur de vraies images** : on ne sait pas aujourd'hui quelle méthode a raison le plus souvent sur la cellule.

## Décision
1. **Priorité : l'angle dans le zéro de Pierre.** C'est lui qui a fait rater l'essai. Un décalage par forme, `angle_offset_deg`, dans `calibration/link/romo_frame.json`, appliqué juste avant `FORME_PRESENTE`, puis ramené dans −180..179.
   - Triangle : θ − 90°.
   - Étoile : θ modulo 72° (une pointe vers +X = 0).
   - Hexagone : modulo 60°, zéro à confirmer.
   - Rond : 0.
   - Sens positif : inverse des aiguilles d'une montre vu du dessus, Z vers le haut (confirmé par Arnaud).
2. **Centre envoyé pour le triangle** : C = (pointe + milieu de la base) / 2, soit le centroïde + 4,6 mm vers la pointe. Les autres formes sont inchangées.
3. **Pointe du triangle : on envoie toujours la plus probable.** Pas de refus pour cause de doute (décision d'Arnaud) : un angle probable vaut mieux que rien.
   - Chaque coin reçoit une probabilité d'être la pointe, en combinant les indices disponibles : score de Tim (`score_triangle`), test des coins hachurés, et superposition de la forme exacte. On envoie le coin le plus probable.
   - **Source** : la DJI d'abord, parce qu'elle est nette. Si la DJI ne voit pas la pièce, on prend la Logitech. Quand les deux répondent, la DJI pèse plus lourd.
   - Les **poids** de chaque indice et de chaque caméra ne se fixent pas au jugé : ils se règlent sur le jeu annoté du point 4.
   - Le journal note, à chaque envoi, la caméra utilisée, la probabilité retenue et l'écart avec le deuxième coin. Un envoi peu sûr est envoyé quand même, mais il est visible après coup.
   - On ne refuse plus que dans les cas où il n'y a pas de mesure : aucune pose de caméra valide, ou pas de triangle trouvé.

   **Test des coins hachurés : trouver la base, puis la pointe.**
   On travaille sur les coins déjà ramenés à plat, rétroprojetés sur le plan du dessus des pièces. Pour chacun des 3 côtés, on pose un rectangle sur ce côté, à la hauteur du sommet opposé, et on compare les deux triangles vides de part et d'autre.
   - Sur la vraie base (28 mm), ils sont égaux : le pied de la hauteur tombe au milieu du côté.
   - Sur un côté de 31 mm, le pied tombe à 12,65 / 18,35 mm des extrémités, soit environ 31 % d'écart d'aire.
   - Plus le côté est symétrique, plus le sommet opposé est probablement la pointe. C'est un rapport, indépendant de l'échelle.

   **Superposition de la forme exacte.** On centre le contour à plat sur son centroïde et on fait tourner le gabarit exact (triangle 31/31/28 mm) de 0 à 359° par pas de 1°, puis on affine au dixième de degré. Le recouvrement (intersection / union) aux trois angles possibles de la pointe donne son indice.
4. **Référence humaine : un jeu d'images annotées à la main.** C'est la seule façon de savoir quelle méthode a raison sur la vraie cellule.
   - On rassemble les images DJI et Logitech déjà enregistrées (`robot_control_data/link/measurements/…`) et on en ajoute en posant le triangle dans le carré d'échange, dans des orientations variées, sous les deux éclairages habituels. Objectif : au moins **100 images de triangle par caméra**.
   - Un humain clique sur la pointe dans chaque image. Les clics sont enregistrés dans un fichier à côté des images (chemin de l'image, caméra, pixel de la pointe, auteur, date), sans modifier les images.
   - L'angle de référence est calculé avec la même mise à plat que la mesure.
   - Ce jeu sert à :
     - mesurer le **taux de bonne pointe** de chaque méthode et de chaque caméra ;
     - régler les poids du point 3 ;
     - servir de test de non-régression : toute modification du calcul doit faire au moins aussi bien.
   - Les poids sont choisis sur une moitié du jeu et vérifiés sur l'autre moitié, pour ne pas s'ajuster aux images.
   - Tant que le jeu n'existe pas, on démarre avec des poids égaux sur la DJI et le score de Tim seul sur la Logitech.
5. **Choix dans l'interface** : un réglage « Angle envoyé à Romo » avec deux valeurs.
   - « pose de la pièce » : valeur par défaut, formules ci-dessus.
   - « rotation de la pince » : signe inversé.
   Le choix est enregistré et noté dans le journal à chaque envoi.

## Vérification avant et après le code (5 minutes, sur la cellule)
- Poser chaque forme dans le carré d'échange, exactement dans le sens de son empreinte chez Pierre. L'angle envoyé doit valoir 0 (pour le triangle, θ mesuré = 90°).
- Relire les angles déjà envoyés à Pierre, journalisés depuis 0c7626a. Un écart constant d'environ 90° confirme la convention ; des écarts d'environ 120° indiquent une mauvaise pointe.

## Alternatives écartées
- **Refuser quand les méthodes ne sont pas d'accord, ou triangle sur la DJI seule** : plus prudent, mais bloque la démonstration à chaque doute. Arnaud préfère envoyer l'angle le plus probable.
- **Superposition comme méthode unique** : pas plus fiable que les 3 coins sur la simulation. Elle devient un indice parmi d'autres, et le jeu annoté dira son poids réel.
- **Vue de contrôle redressée enregistrée à chaque envoi** : retirée. Le jeu annoté et le journal suffisent pour vérifier les mesures.
- **Mesurer sur une image redressée** : même résultat que la mise à plat des points, avec des coins plus flous.
- **Sommet le plus éloigné du centroïde seul** : marge de 1,7 mm. Déjà essayé par Tim (dafae45), essai réel moins bon, annulé (2f3920a).
- **Boîte alignée sur l'image** (`cv2.boundingRect`) : juste seulement si la pointe est dans l'axe de l'image ; faux dès que la pièce tourne.
- **Demander à Pierre de changer son zéro** : c'est sa cellule et son code.

## Risques
- **Envoyer sans refus** : sur une image douteuse (Logitech seule, flanc vu de biais), une mauvaise pointe part chez Pierre, soit une erreur de 120° et une prise ratée. Le journal permet de le voir après coup ; le jeu annoté dira à quelle fréquence.
- **Jeu annoté** : environ 1 h d'annotation pour 200 images. Une annotation fausse fausse la référence ; une deuxième personne relit les cas où la méthode et l'humain ne sont pas d'accord.
- **Gabarits** : la superposition demande les cotes exactes des pièces de Pierre. Celles de l'étoile et de l'hexagone sont à mesurer au pied à coulisse.
- Si les axes X/Y de Pierre ne sont pas exactement les nôtres, le décalage change. La vérification sur la cellule tranche.

## Tests à ajouter
- Décalage par forme appliqué, angle ramené dans −180..179 ; triangle pointe vers +Y → 0 ; triangle à −107° → 163°.
- Centre du triangle = centroïde + 4,6 mm vers la pointe, à 0,1 mm près, pour 4 orientations.
- Test des coins hachurés : bonne base pour 8 orientations, avec du bruit de ±0,5 mm sur les coins.
- Combinaison : quand les indices ne sont pas d'accord, le coin le plus probable est envoyé et l'écart est écrit dans le journal ; aucun refus.
- Triangle sans mesure DJI → angle Logitech envoyé, caméra notée dans le journal. Pas de pose valide ni de triangle → rien n'est envoyé.
- Rejeu du jeu annoté : taux de bonne pointe par méthode et par caméra, affiché par le test ; échec si une modification fait baisser le taux.
- Rejeu sur l'essai du 08/12 : le triangle doit sortir à ±5° de −110° (relevé de Tim) avant décalage.
- Réglage « rotation de la pince » → signe inversé, et valeur écrite dans le journal.
- Rond, hexagone et étoile : position inchangée.
