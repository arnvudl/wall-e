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

## Décision
1. **Trouver la base, puis la pointe (test des coins hachurés, proposé par Arnaud).**
   On travaille sur les coins déjà ramenés à plat, rétroprojetés sur le plan du dessus des pièces. Pour chacun des 3 côtés, on pose un rectangle sur ce côté, à la hauteur du sommet opposé, et on compare les deux triangles vides de part et d'autre.
   - Sur la vraie base (28 mm), ils sont égaux : le pied de la hauteur tombe au milieu du côté.
   - Sur un côté de 31 mm, le pied tombe à 12,65 / 18,35 mm des extrémités, soit environ 31 % d'écart d'aire.
   - On retient le côté le plus symétrique ; la pointe est le sommet opposé. C'est un rapport, indépendant de l'échelle.
   - Le score actuel de Tim (`score_triangle`) sert de contrôle. Si les deux désignent des pointes différentes, ou si les deux meilleurs côtés sont trop proches, on n'envoie rien. C'est le comportement actuel en cas de refus.
2. **Centre envoyé pour le triangle** : C = (pointe + milieu de la base) / 2, soit le centroïde + 4,6 mm vers la pointe. Les autres formes sont inchangées.
3. **Angle dans le zéro de Pierre** : un décalage par forme, `angle_offset_deg`, dans `calibration/link/romo_frame.json`, appliqué juste avant `FORME_PRESENTE`, puis ramené dans −180..179.
   - Triangle : θ − 90°.
   - Étoile : θ modulo 72° (une pointe vers +X = 0).
   - Hexagone : modulo 60°, zéro à confirmer.
   - Rond : 0.
   - Sens positif : inverse des aiguilles d'une montre vu du dessus, Z vers le haut (confirmé par Arnaud).
4. **Choix dans l'interface** : un réglage « Angle envoyé à Romo » avec deux valeurs.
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
- Le test des coins hachurés dépend des 3 coins, comme toutes les méthodes. Un coin arrondi ou une ombre le fausse aussi. D'où le contrôle croisé avec le score de Tim et le refus en cas de désaccord.
- Si les axes X/Y de Pierre ne sont pas exactement les nôtres, le décalage change. La vérification sur la cellule tranche.

## Tests à ajouter
- Test des coins hachurés : bonne base pour 8 orientations, avec du bruit de ±0,5 mm sur les coins ; refus si les côtés sont ambigus.
- Désaccord avec `score_triangle` → rien n'est envoyé.
- Centre du triangle = centroïde + 4,6 mm vers la pointe, à 0,1 mm près, pour 4 orientations.
- Décalage par forme appliqué, angle ramené dans −180..179 ; triangle pointe vers +Y → 0.
- Réglage « rotation de la pince » → signe inversé, et valeur écrite dans le journal.
- Rond, hexagone et étoile : position inchangée.
