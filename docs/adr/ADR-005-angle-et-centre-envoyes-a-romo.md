# ADR-005 : angle et centre envoyés à Romo dans le zéro de Pierre

- Statut : **proposé**. Validé par Arnaud le 08/12/2026 ; en attente du feu vert de Tim avant de coder.
- Date : 08/12/2026.
- Périmètre : `robot_control/link/camera_pose.py`, `robot_control/target/triangle_scores.py`, `robot_control/link/protocol.py`, `calibration/link/romo_frame.json`, l'interface (réglages).
- Sources : photo du puzzle de Pierre (son zéro = « 0,0,0 »), photo annotée de ses axes par Arnaud, lecture du code actuel.

## Contexte
Pierre reçoit `FORME_PRESENTE,forme,x,y,angle` et dépose mal le triangle. Lecture du code actuel :
1. **Position** : nous envoyons le centroïde du contour (intersection des médianes). Le 0,0 de Pierre est le centre de la boîte du triangle, c'est-à-dire le milieu entre la pointe et le milieu de la base. Pour le triangle 31/31/28 mm (hauteur h = 27,66 mm), l'écart est de h/6 = **4,6 mm** vers la pointe. Pour le rond, l'hexagone et l'étoile, les deux centres sont confondus.
2. **Angle** : nous envoyons θ, la direction centre → pointe dans le repère du tapis (0° = pointe vers +X). Aucun décalage n'est appliqué.
   Le repère de Pierre a les mêmes axes : sur sa photo, X (bleu) pointe vers le haut et Y (rouge) vers la gauche. Son zéro place la pointe du triangle vers **+Y**, ce qui correspond à notre 90°.
3. **Pointe** : elle n'est que 1,7 mm plus loin du centroïde que les deux autres coins (18,4 contre 16,8 mm). Une pointe mal choisie donne une erreur de ±120°.
4. **Caméra et ArUco** : une pose de caméra fausse décale ou tourne toutes les pièces de quelques mm et d'environ 1°. Elle est refusée au-delà du seuil de reprojection. Ce n'est pas la cause d'erreurs de 90° ou 120°.

5. **Journal de l'essai du 08/12 (10:16–10:24)** : les angles partent bruts. Hexagone à 25° et étoile à 52° acceptés. Triangle envoyé à −107° (mesure DJI ; la Logitech n'a pas trouvé la pointe sur 6/7 puis 4/7 images) : pas de prise, puis la liaison est coupée par Pierre. Avec la correction ci-dessous, il aurait reçu 163°.
6. **DJI** : elle ne voit qu'un ArUco. Le marqueur sert seulement à repérer et ordonner le carré de ruban de 10 × 10 cm ; la pose de la caméra est ajustée sur les 4 coins du carré (`robot_control/auto/dji_fixed_square.py`). Les méthodes ci-dessous travaillent sur le contour déjà ramené à plat en mm, donc indépendamment de la caméra.

## Décision
1. **Angle de la pièce : superposition de la forme exacte (méthode principale).**
   - On prend le contour complet de la pièce, ramené à plat en mm sur le plan du dessus des pièces.
   - On le centre sur son centroïde. On fait tourner le gabarit exact de la forme de 0 à 359° par pas de 1°, puis on affine à ±1° par pas de 0,1°. Gabarits : triangle 31/31/28 mm, étoile, hexagone, cotes des pièces de Pierre.
   - Le score est le recouvrement des surfaces (intersection / union). On garde l'angle du meilleur score.
   - Ce calcul utilise tout le contour, des centaines de points, et non 3 coins. Un coin arrondi, une ombre ou un flanc vu de biais pèsent peu.
   - Les symétries se gèrent toutes seules : triangle sur 360°, étoile modulo 72°, hexagone modulo 60°. Le rond n'a pas d'angle.
   - Confiance : on compare le meilleur score au meilleur score obtenu à plus de 30° de distance (hors symétrie de la forme). Si l'écart est trop faible (seuil à régler sur les images enregistrées, par exemple 0,05), ou si le recouvrement est faible (par exemple < 0,85, mauvaise pièce ou contour abîmé), on n'envoie rien.
   - Coût : 360 + 20 rotations d'un petit polygone, quelques millisecondes.
2. **Contrôles du triangle.** Si un contrôle désigne une pointe différente de la superposition, on n'envoie rien.
   - Test des coins hachurés (proposé par Arnaud), décrit ci-dessous.
   - Score actuel de Tim (`score_triangle`).

   **Test des coins hachurés : trouver la base, puis la pointe.**
   On travaille sur les coins déjà ramenés à plat, rétroprojetés sur le plan du dessus des pièces. Pour chacun des 3 côtés, on pose un rectangle sur ce côté, à la hauteur du sommet opposé, et on compare les deux triangles vides de part et d'autre.
   - Sur la vraie base (28 mm), ils sont égaux : le pied de la hauteur tombe au milieu du côté.
   - Sur un côté de 31 mm, le pied tombe à 12,65 / 18,35 mm des extrémités, soit environ 31 % d'écart d'aire.
   - On retient le côté le plus symétrique ; la pointe est le sommet opposé. C'est un rapport, indépendant de l'échelle.
   - Si les deux meilleurs côtés sont trop proches, ce contrôle s'abstient. En cas de refus, on n'envoie rien, comme aujourd'hui.
   - Limite connue : il dépend de 3 coins et casse vers 1,4 mm d'erreur sur un coin, comme le score de Tim. D'où son rôle de contrôle et non de méthode principale. Il reste l'explication la plus simple à montrer.
3. **Centre envoyé pour le triangle** : C = (pointe + milieu de la base) / 2, soit le centroïde + 4,6 mm vers la pointe. Les autres formes sont inchangées.
4. **Angle dans le zéro de Pierre** : un décalage par forme, `angle_offset_deg`, dans `calibration/link/romo_frame.json`, appliqué juste avant `FORME_PRESENTE`, puis ramené dans −180..179.
   - Triangle : θ − 90°.
   - Étoile : θ modulo 72° (une pointe vers +X = 0).
   - Hexagone : modulo 60°, zéro à confirmer.
   - Rond : 0.
   - Sens positif : inverse des aiguilles d'une montre vu du dessus, Z vers le haut (confirmé par Arnaud).
5. **Choix dans l'interface** : un réglage « Angle envoyé à Romo » avec deux valeurs.
   - « pose de la pièce » : valeur par défaut, formules ci-dessus.
   - « rotation de la pince » : signe inversé.
   Le choix est enregistré et noté dans le journal à chaque envoi.

## Vérification avant et après le code (5 minutes, sur la cellule)
- Poser chaque forme dans le carré d'échange, exactement dans le sens de son empreinte chez Pierre. L'angle envoyé doit valoir 0 (pour le triangle, θ mesuré = 90°).
- Relire les angles déjà envoyés à Pierre, journalisés depuis 0c7626a. Un écart constant d'environ 90° confirme la convention ; des écarts d'environ 120° indiquent une mauvaise pointe.

## Alternatives écartées
- **Sommet le plus éloigné du centroïde seul** : marge de 1,7 mm. Déjà essayé par Tim (dafae45), essai réel moins bon, annulé (2f3920a).
- **Boîte alignée sur l'image** (`cv2.boundingRect`) : juste seulement si la pointe est dans l'axe de l'image ; faux dès que la pièce tourne.
- **Demander à Pierre de changer son zéro** : c'est sa cellule et son code.

## Risques
- **Superposition** :
  - Elle demande des gabarits exacts des pièces de Pierre. Une cote fausse de 1 mm baisse le recouvrement, sans tromper l'angle. Les cotes de l'étoile et de l'hexagone sont à mesurer au pied à coulisse.
  - Les seuils (écart de confiance, recouvrement minimal) se règlent sur les images déjà enregistrées, pas au jugé.
- **Étoile et hexagone** : aujourd'hui, leurs angles bruts sont acceptés par Pierre. On passe d'abord la superposition sur le triangle. Pour l'étoile et l'hexagone, elle tourne en parallèle, sans être envoyée, et n'est adoptée que si elle est d'accord à ±3° avec la méthode actuelle sur une série d'essais.
- **Test des coins hachurés et score de Tim** : ils dépendent de 3 coins. Un coin arrondi ou une ombre les fausse. C'est pourquoi ils servent de contrôles, avec refus en cas de désaccord.
- Si les axes X/Y de Pierre ne sont pas exactement les nôtres, le décalage change. La vérification sur la cellule tranche.

## Tests à ajouter
- Superposition : angle retrouvé à ±1° pour un triangle synthétique dans 36 orientations. Le test est refait avec des coins arrondis (rayon 1,5 mm), un flanc ajouté d'un côté (1 mm) et du bruit de contour (±0,5 mm).
- Superposition : refus si deux angles à 120° d'écart ont presque le même score, ou si le recouvrement est trop faible (mauvaise forme).
- Superposition : symétries respectées (étoile modulo 72°, hexagone modulo 60°).
- Rejeu sur les images enregistrées de l'essai du 08/12 : le triangle doit sortir à ±5° de l'angle relevé à l'œil sur la vidéo (vérification de Tim), avant décalage, ou donner un refus motivé.
- Test des coins hachurés : bonne base pour 8 orientations, avec du bruit de ±0,5 mm sur les coins ; refus si les côtés sont ambigus.
- Désaccord entre la superposition et un contrôle (coins hachurés ou `score_triangle`) → rien n'est envoyé.
- Centre du triangle = centroïde + 4,6 mm vers la pointe, à 0,1 mm près, pour 4 orientations.
- Décalage par forme appliqué, angle ramené dans −180..179 ; triangle pointe vers +Y → 0.
- Réglage « rotation de la pince » → signe inversé, et valeur écrite dans le journal.
- Rond, hexagone et étoile : position inchangée.
