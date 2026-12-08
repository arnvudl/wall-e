# ADR-005 : angle et centre envoyés à Romo dans le zéro de Pierre

- Statut : **proposé, version finale**. Validé par Arnaud le 08/12/2026 ; en attente du feu vert de Tim avant de coder.
- Date : 08/12/2026.
- Périmètre : `robot_control/link/camera_pose.py`, `robot_control/target/triangle_scores.py`, `robot_control/link/protocol.py`, `calibration/link/romo_frame.json`, l'interface (réglages et vue de contrôle), le journal des envois.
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
   - Sur la Logitech, le triangle fait une trentaine de pixels : chaque coin est flou sur 1 à 2 mm, et le flanc vu de biais allonge la silhouette. Aucune méthode n'y trouve la pointe de façon fiable.
7. **Mise à plat** : elle existe déjà, mais sur les points du contour, pas sur l'image. Le contour est trouvé sur la photo brute puis chaque point est ramené à plat en mm sur le plan du dessus des pièces (13,4 mm). Le code ne fabrique aucune image redressée : c'est pour cela qu'on ne peut contrôler une mesure qu'à travers des vues en biais.
8. **Simulation sur triangles de synthèse (500 tirages par cas)** : la superposition de la forme exacte ne trouve pas mieux la pointe que les 3 coins (bruit 0,8 mm : 22 faux envoyés contre 16 ; bruit 1,2 mm : 61 contre 64). Elle se trompe un peu moins sur un flanc vu de biais, mais refuse beaucoup plus. Son apport réel est de **savoir quand elle doute**. Coût mesuré : environ 2 ms par mesure (3 coins : 0,25 ms), négligeable devant les 0,6 s de la chaîne.

## Décision
1. **Priorité : l'angle dans le zéro de Pierre.** C'est lui qui a fait rater l'essai. Un décalage par forme, `angle_offset_deg`, dans `calibration/link/romo_frame.json`, appliqué juste avant `FORME_PRESENTE`, puis ramené dans −180..179.
   - Triangle : θ − 90°.
   - Étoile : θ modulo 72° (une pointe vers +X = 0).
   - Hexagone : modulo 60°, zéro à confirmer.
   - Rond : 0.
   - Sens positif : inverse des aiguilles d'une montre vu du dessus, Z vers le haut (confirmé par Arnaud).
2. **Centre envoyé pour le triangle** : C = (pointe + milieu de la base) / 2, soit le centroïde + 4,6 mm vers la pointe. Les autres formes sont inchangées.
3. **Pointe du triangle : par les 3 coins, sur l'image DJI uniquement.**
   - Deux contrôles indépendants doivent désigner la même pointe : le score actuel de Tim (`score_triangle`) et le test des coins hachurés (proposé par Arnaud, décrit ci-dessous). S'ils ne sont pas d'accord, on n'envoie rien.
   - Pour le triangle, la Logitech ne décide jamais seule de l'angle. Si la DJI refuse ou ne voit pas la pièce, on n'envoie rien. Un refus coûte 2 secondes ; un mauvais angle coûte un essai raté.
   - La Logitech reste utilisée pour la position, et pour l'angle du rond, de l'hexagone et de l'étoile, où une erreur de pointe n'existe pas.

   **Test des coins hachurés : trouver la base, puis la pointe.**
   On travaille sur les coins déjà ramenés à plat, rétroprojetés sur le plan du dessus des pièces. Pour chacun des 3 côtés, on pose un rectangle sur ce côté, à la hauteur du sommet opposé, et on compare les deux triangles vides de part et d'autre.
   - Sur la vraie base (28 mm), ils sont égaux : le pied de la hauteur tombe au milieu du côté.
   - Sur un côté de 31 mm, le pied tombe à 12,65 / 18,35 mm des extrémités, soit environ 31 % d'écart d'aire.
   - On retient le côté le plus symétrique ; la pointe est le sommet opposé. C'est un rapport, indépendant de l'échelle.
   - Si les deux meilleurs côtés sont trop proches, ce contrôle s'abstient, et rien n'est envoyé.
4. **Superposition de la forme exacte : contrôle de confiance, facultatif.**
   - On centre le contour à plat sur son centroïde et on fait tourner le gabarit exact (triangle 31/31/28 mm) de 0 à 359° par pas de 1°, puis on affine au dixième de degré. Le score est le recouvrement des surfaces (intersection / union).
   - Elle ne choisit pas l'angle envoyé. Elle sert seulement à refuser : si deux angles éloignés (par exemple à 120°) se recouvrent presque aussi bien (écart < 0,05), si le recouvrement est faible (< 0,85), ou si son angle diffère de plus de 10° de celui des 3 coins.
   - Activable par un réglage ; seuils à régler sur les images enregistrées, pas au jugé.
5. **Choix dans l'interface** : un réglage « Angle envoyé à Romo » avec deux valeurs.
   - « pose de la pièce » : valeur par défaut, formules ci-dessus.
   - « rotation de la pince » : signe inversé.
   Le choix est enregistré et noté dans le journal à chaque envoi.
6. **Vue de contrôle redressée, enregistrée à chaque envoi et affichée dans l'interface.**
   - Une image de 400 × 400 px du carré d'échange vu de dessus, en mm, fabriquée à partir de l'image DJI (ou Logitech pour les autres formes) et de la pose déjà calculée.
   - Dessinés par-dessus : le contour ramené à plat, les 3 coins, la pointe retenue, le centre envoyé, une flèche de l'angle mesuré θ et une flèche de l'angle envoyé à Pierre, le gabarit superposé quand le contrôle 4 est actif, et la raison d'un refus.
   - Enregistrée à côté du journal à chaque envoi et à chaque refus, avec le même horodatage ; la dernière est affichée dans l'interface.
   - **Affichage seulement** : la mesure continue de se faire sur les points du contour de l'image brute. Redresser l'image avant de chercher le contour ajouterait un rééchantillonnage qui floute encore les coins, pour le même résultat.
   - Coût : une transformation d'image de 400 × 400 px, quelques millisecondes, après l'envoi.

## Vérification avant et après le code (5 minutes, sur la cellule)
- Poser chaque forme dans le carré d'échange, exactement dans le sens de son empreinte chez Pierre. L'angle envoyé doit valoir 0 (pour le triangle, θ mesuré = 90°). La vue de contrôle doit montrer la flèche « envoyé » alignée sur l'empreinte.
- Relire les angles déjà envoyés à Pierre, journalisés depuis 0c7626a. Un écart constant d'environ 90° confirme la convention ; des écarts d'environ 120° indiquent une mauvaise pointe.

## Alternatives écartées
- **Superposition comme méthode principale** : pas plus fiable que les 3 coins pour trouver la pointe (simulation ci-dessus). Gardée comme contrôle de confiance.
- **Mesurer sur une image redressée** : même résultat que la mise à plat des points, avec des coins plus flous. Gardée pour l'affichage seulement.
- **Laisser la Logitech donner l'angle du triangle quand la DJI échoue** : trop peu de pixels et un flanc vu de biais ; c'est le cas où la pointe se trompe.
- **Sommet le plus éloigné du centroïde seul** : marge de 1,7 mm. Déjà essayé par Tim (dafae45), essai réel moins bon, annulé (2f3920a).
- **Boîte alignée sur l'image** (`cv2.boundingRect`) : juste seulement si la pointe est dans l'axe de l'image ; faux dès que la pièce tourne.
- **Demander à Pierre de changer son zéro** : c'est sa cellule et son code.

## Risques
- **Triangle = DJI seule** : un triangle est refusé chaque fois que la DJI échoue (carré masqué, pièce hors champ). Plus d'attentes, mais plus d'angle faux envoyé.
- **3 coins** : un coin arrondi ou une ombre les fausse vers 1,4 mm d'erreur. Sur la DJI, la marge est large ; d'où les deux contrôles et le refus en cas de désaccord.
- **Superposition** : elle demande des gabarits exacts. Une cote fausse de 1 mm baisse le recouvrement sans tromper l'angle, donc provoque plus de refus. Si elle refuse trop sur les images enregistrées, on la désactive.
- **Vue de contrôle** : elle n'est juste que pour le plan du dessus des pièces ; le flanc apparaît comme une traînée collée à la pièce. C'est attendu, pas une erreur de mesure.
- Si les axes X/Y de Pierre ne sont pas exactement les nôtres, le décalage change. La vérification sur la cellule tranche.

## Tests à ajouter
- Décalage par forme appliqué, angle ramené dans −180..179 ; triangle pointe vers +Y → 0 ; triangle à −107° → 163°.
- Centre du triangle = centroïde + 4,6 mm vers la pointe, à 0,1 mm près, pour 4 orientations.
- Test des coins hachurés : bonne base pour 8 orientations, avec du bruit de ±0,5 mm sur les coins ; abstention si les côtés sont ambigus.
- Désaccord entre `score_triangle` et les coins hachurés → rien n'est envoyé.
- Triangle sans mesure DJI, avec une mesure Logitech → rien n'est envoyé. Rond, hexagone, étoile : repli Logitech inchangé.
- Superposition activée : refus si deux angles à 120° d'écart ont presque le même score, si le recouvrement est trop faible, ou si elle diffère de plus de 10° des 3 coins ; aucun effet quand elle est désactivée.
- Rejeu sur les images enregistrées de l'essai du 08/12 : le triangle doit sortir à ±5° de −110° (relevé de Tim) avant décalage, ou donner un refus motivé.
- Vue de contrôle : une image 400 × 400 écrite à chaque envoi et à chaque refus, nommée avec l'horodatage du journal ; un point connu du carré tombe au bon pixel à ±2 px.
- Réglage « rotation de la pince » → signe inversé, et valeur écrite dans le journal.
- Rond, hexagone et étoile : position inchangée.
