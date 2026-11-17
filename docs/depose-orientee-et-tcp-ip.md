# Échange de pièces : dépose centrée, orientation et TCP/IP

Décisions discutées avec Tim le 17 novembre 2026. Ce document décrit la cible de travail,
pas une fonctionnalité déjà validée sur les deux robots. Aucun mouvement ni modification
de calibration n'est réalisé pour sa rédaction.

## 1. Ce que nous voulons

Notre SO-101 prend la pièce, la transporte et la dépose **une seule fois** dans sa case.
Il ne la reprend pas pour la recentrer ou la tourner après la dépose. Pour le triangle
isocèle, nous voulons autant que possible déposer le centre au milieu de la case et la
pointe principale dans un sens convenu avec les roboticiens. Sans guides mécaniques.

Après retrait du bras, la caméra mesure la position et l'orientation réellement obtenues.
Ce sont ces mesures, et non la destination théorique, qui sont transmises à l'autre robot.
Celui-ci adapte sa prise dans la mesure des écarts qu'il sait accepter. S'il ne peut pas
compenser une orientation, il faudra garantir une tolérance angulaire de livraison plus stricte.

L'objectif « une dépose » ne signifie pas que les prises manquées avant transport deviennent
des déposes : la logique de reprise d'approche est distincte. Après une pièce effectivement
lâchée dans l'échange, aucun nouvel ajustement physique automatique n'est prévu ici.

## 2. Ce qui existe et ce qui manque

Le code associe déjà une case à chaque forme (`robot_control/auto/cells.py`) :

| Forme | Case actuelle |
|---|---|
| Étoile | `case_1_1` |
| Triangle | `case_1_2` |
| Hexagone | `case_2_1` |
| Cercle | `case_2_2` |

L'association peut être réglée depuis la page. La dépose s'appuie sur des trajets articulaires
enregistrés (`target/drops.py`, `target/trial.py`) et des réglages de vitesse/transport.
Le choix d'un trajet proche du centre ne garantit pas le centrage réel de la pièce.

Une première réalisation du centrage de pince et de l'export X/Y après dépose est décrite
en section 12. Restent à concevoir ou valider : compensation pièce/pince, orientation
de la pointe à la livraison, précision réelle de la mesure finale, transformation vers
le repère de l'autre robot et protocole TCP interrobots. L'orientation finale n'est pas mesurée.

## 3. Comment viser le centre en une seule dépose

1. Définir les limites et le centre de chaque case dans le repère du tapis.
2. Repérer le centre de la pièce et sa direction avant la prise.
3. Estimer où la pièce se trouve par rapport à la pince après la prise. Une saisie par
   un bord crée un décalage : centrer la pince ne centre pas nécessairement la pièce.
4. Calculer une pose de livraison qui amène **le centre de la pièce** au centre de la case,
   en tenant compte de ce décalage et de la rotation souhaitée.
5. Construire et vérifier le transport : dégagement, approche au-dessus de la case,
   descente contrôlée, ouverture près du support, remontée et retrait.
6. Mesurer le résultat après retrait. Un biais répétable permet d'améliorer les déposes
   suivantes ; il ne déclenche pas une reprise de la pièce déjà posée.

La pose de prise n'est pas parfaitement connue : glissement dans la pince et rotation
au lâcher restent possibles. Une correction moyenne par forme est une première approximation,
pas une compensation exacte pour toutes les prises. Si l'orientation dans la pince ne peut
pas être estimée de façon fiable, annoncer la livraison orientée comme non garantie.

Ne pas décaler arbitrairement quelques angles d'un trajet enregistré : la nouvelle cible
doit respecter la cinématique, les limites articulaires, la tenue de pièce et le dégagement.
Le modèle n'a pas besoin d'être réentraîné pour étudier une dépose déterministe après prise,
mais la faisabilité du mouvement reste à démontrer.

## 4. Comment orienter la pointe chez nous

La rotation se fait **pendant que notre bras tient la pièce**, avant son unique dépose.
Il ne s'agit pas de laisser l'autre équipe réaliser seule cette orientation.

Attention à la formulation « tourner le poignet » : une rotation d'un axe de la pince
ne correspond pas forcément à une rotation à plat autour de la verticale du tapis.
Il faut vérifier, avec la cinématique du SO-101, quelles poses et orientations sont
atteignables tout en maintenant une approche de dépose convenable. Il peut falloir
coordonner plusieurs articulations ou choisir une meilleure orientation de prise initiale.

Pour un triangle isocèle non équilatéral, la pointe principale est le sommet opposé à la
base reliant les deux côtés égaux. Elle doit être identifiée à partir du contour et du
gabarit attendu : ne pas choisir arbitrairement un sommet ni seulement l'axe d'une boîte.
Une mesure d'axe seule a une ambiguïté de 180° ; elle ne suffit pas à dire où est la pointe.

Nous définissons le centre du triangle comme son centroïde géométrique, pas le milieu
de sa boîte englobante. La direction utile est le vecteur du milieu de sa base vers la
pointe principale. Pièce masquée, contour incertain ou pointe ambiguë : pas d'angle garanti.
Pour le cercle, l'orientation peut être nulle au sens « non applicable », avec `yaw_deg: null`.
Pour les autres formes, convenir des symétries équivalentes avec les roboticiens.

## 5. Repère commun, millimètres et précision

Le quadrillage fournit une échelle et des repères ; il ne rend pas le robot précis au millimètre.
Définir ensemble une origine physique fixe, les axes X/Y et le sens des angles.
Proposition : angle de la direction utile depuis +X vers +Y dans un repère de tapis
orthonormé, avec Z vers le haut, normalisé dans [-180°, 180°[. Cette convention ne dépend
pas du sens d'affichage de la caméra. Le bord concret correspondant à +X reste à convenir.

Envoyer une position en mm n'est pas annoncer une erreur inférieure à 1 mm. Mesurer
séparément erreur de caméra, dispersion des déposes et erreur du repérage entre robots.
Les roboticiens doivent préciser l'erreur de position et d'angle maximale que leur prise accepte.
Ne pas remplir un champ d'incertitude avec une valeur inventée ; état « non validé » avant mesures.

La vue caméra doit être transformée vers le plan de la pièce, en tenant compte de sa hauteur
si nécessaire. Les coordonnées pixel ne sont pas des millimètres. Le repère du tapis doit
ensuite être relié au repère du robot receveur à partir de points communs et de contrôles
indépendants ; vérifier échelle, orientation, signe et erreur résiduelle. Une pose plane
X/Y/angle ne suffit pas à définir la hauteur de prise ni l'inclinaison de sa pince.

## 6. Vérification après dépose

Après libération et dégagement du bras, attendre des images fraîches et une pièce stable.
Vérifier la présence d'une seule pièce attendue dans la bonne case, sa position, la pointe
et les tolérances convenues. Une image non exploitable ou un résultat hors tolérance produit
un échec de livraison, pas une invitation à prendre aux coordonnées théoriques.

Seule une livraison mesurée et acceptée devient « prête ». Une livraison refusée reste
physiquement présente : marquer la case bloquée, prévenir l'équipe et attendre une décision
humaine. Ne pas y déposer une autre pièce ni la reprendre automatiquement.

## 7. Architecture TCP/IP proposée

Un seul PC côté WALL-E : GPU pour SmolVLA, CPU pour le pilotage, la vision et un service
TCP léger ; liaison Ethernet vers le système de l'autre équipe. Un second PC WALL-E
n'est pas nécessaire pour échanger quelques commandes. Le contrôleur de l'autre robot
ou son PC peut être le client ; ces rôles restent à confirmer selon son équipement.

Le service TCP reçoit et valide des messages, puis les place dans une file bornée. Le
contrôleur de cellule reste seul responsable des mouvements et des états des cases.
Aucun `accept`, `recv`, `send`, attente de confirmation ou encodage lourd dans le tick moteur.
Pas de transmission d'images ni de commandes articulaires brutes dans le protocole initial.

Ne pas exposer pour cela la page locale existante à tout le réseau : service TCP distinct,
adresse Ethernet et port configurés, accès limité au poste partenaire. Une charge faible
est attendue mais non mesurée : comparer boucle seule, TCP, puis TCP + enregistrement,
y compris client lent, demandes répétées et déconnexion. Voir aussi l'audit CPU/GPU.

## 8. Dialogue et exclusion de la zone d'échange

Proposition initiale : une seule demande et un seul transfert actifs à la fois, pour
éviter des accès simultanés même à deux cases voisines. L'équipe receveuse garantit
qu'elle reste hors de la zone pendant notre dépôt. Séquence à valider ensemble :

| Message / état | Sens |
|---|---|
| `REQUEST` | L'autre équipe demande une forme, avec un identifiant unique. |
| `ACCEPTED` / `BUSY` / `REJECTED` | Nous acceptons, sommes occupés ou refusons ; ce n'est pas une prise réussie. |
| `ZONE_GRANTED` | Le partenaire confirme la zone dégagée et la réserve à notre dépôt pour cette demande. |
| `PICKING`, `PLACING`, `VERIFYING` | Nous publions l'avancement ; le partenaire reste hors zone. |
| `READY` | Pièce vérifiée, coordonnées fraîches, notre bras dégagé et accès transféré au partenaire. |
| `TAKEN` | Le partenaire confirme avoir pris la pièce puis quitté la zone ; nous revérifions la case. |
| `COMPLETE` | Case libre confirmée et transfert clôturé. |
| `FAILED` / `RECOVERY_REQUIRED` | Échec ou état incertain : aucun nouveau dépôt/accès automatique. |

Le mot `READY` ne signifie donc jamais seulement « commande d'ouverture envoyée ».
Une confirmation de présence de pièce tenue ne prouve pas non plus une dépose réussie.
Les autorisations sont liées à la session et à la demande ; un délai expiré ne libère
pas à lui seul une zone potentiellement occupée. Ces messages de coordination ne
remplacent ni les arrêts d'urgence ni les protections de la cellule.

## 9. Format proposé, à accepter avec les roboticiens

Exemple lisible : JSON UTF-8, un objet compact par ligne terminée par LF. Limite
proposée 4096 octets par message, file bornée et un client de commande actif.
Le contrôle Stäubli peut imposer un format texte plus simple : confirmer sa capacité
avant d'implémenter JSON. IP et port restent à choisir avec l'équipe réseau.

Demande, exemple uniquement :

```json
{"v":1,"type":"REQUEST","session_id":"session-17","request_id":"req-42","shape":"triangle"}
```

Livraison, exemple fictif et pas une mesure de la cellule :

```json
{"v":1,"type":"READY","session_id":"session-17","request_id":"req-42","cell":"case_1_2","frame_id":"exchange_v1","measurement_id":"m-42","pose":{"x_mm":150.0,"y_mm":200.0,"yaw_deg":90.0},"orientation_feature":"apex","pose_valid":true,"arm_clear":true}
```

Le contrat doit fixer aussi hauteur de prise, tolérances, état de la case, critères
de dégagement et durée de validité d'une mesure. Si nécessaire, ajouter un identifiant
de calibration et une qualité/erreur mesurée. Une simple note de confiance n'est pas
une erreur en mm. Invalider la mesure dès que la scène change ; ne jamais réutiliser
une pose d'une ancienne pièce ou session.

TCP transporte un flux : une lecture peut contenir un fragment ou plusieurs messages.
Il faudra accumuler les octets, découper les lignes, valider longueur, JSON et champs,
gérer les envois partiels, une connexion fermée et les délais hors de la boucle du bras.
Voir les [règles de lecture/écriture des sockets Python](https://docs.python.org/3.12/howto/sockets.html).

## 10. Doublons, panne réseau et reprise

Un accusé TCP ne prouve pas l'exécution du mouvement. Conserver l'état de transaction
avec `session_id` et `request_id` : une demande répétée retourne son état connu, elle
ne déclenche pas une nouvelle prise. Même identifiant avec contenu différent : refus.
Prévoir `GET_STATUS` et une consultation des cases après reconnexion.

Sur perte réseau : bloquer l'engagement d'un nouveau transfert, garder la réservation
incertaine et ne pas autoriser automatiquement le partenaire. La conduite d'un mouvement
déjà engagé doit être définie et validée selon sa phase ; aucune ouverture de pince ou
commande OFF automatique n'est proposée comme réponse générique à une coupure réseau.
Après redémarrage, état inconnu = reprise supervisée, pas remise à zéro supposant la case vide.
L'idempotence et la persistance réduisent les doubles actions ; TCP seul ne garantit pas
une exécution physique « exactement une fois » après une panne.

## 11. Ordre de réalisation et vérifications

- [ ] Fixer avec les roboticiens repère, pointe de référence, tolérances, format et rôles TCP.
- [ ] Mesurer au repos la position et l'orientation de pièces dans les cases avec une vérité terrain indépendante.
- [ ] Vérifier la faisabilité cinématique de la dépose orientée, y compris prise décentrée.
- [ ] Préparer les mouvements et les vérifier hors matériel ; essais physiques uniquement autorisés et surveillés.
- [ ] Mesurer les déposes centrées/orientées sur plusieurs positions et orientations de prise.
- [ ] Tester hors matériel la machine d'états, messages fragmentés/regroupés, doublons,
  erreurs, délais, cases occupées, coupures et reconnexion, sans déclencher le bras.
- [ ] Mesurer l'effet TCP/enregistrement sur les ticks > 33,3 ms, p95/p99/max et attentes du modèle.
- [ ] Valider un échange réel complet : une prise, une dépose, retrait, mesure, transfert et case libre.

La première version de ce document (`d0f448c`) décrivait la conception seulement.
L'avancement logiciel ultérieur est décrit ci-dessous ; les essais matériels restent à faire.

## 12. Centrage et coordonnées implémentés

La session réelle prépare maintenant des copies des trajets de dépose vers les centres
suivants, en mm dans le repère du tapis ArUco 0 :

| Case | X visé | Y visé |
|---|---:|---:|
| `case_1_1` | 462,5 | -113,5 |
| `case_1_2` | 512,5 | -113,5 |
| `case_2_1` | 462,5 | -163,5 |
| `case_2_2` | 512,5 | -163,5 |

Ces valeurs viennent des limites actuelles de la zone d'échange, pas d'une nouvelle mesure
du tapis. Elles sont calculées au démarrage depuis `calibration/twin/scene.json`. Le
calcul de centrage conserve la hauteur prévue par chaque enregistrement et les angles
de poignet au lâcher, maintient la posture pendant l'ouverture puis rejoint le retour.
Il ne change pas les fichiers de calibration. Une cible non atteignable dans les bornes
de correction est refusée au démarrage, plutôt que de prétendre avoir centré la dépose.

**Référence de centrage : le point entre les mors de la pince.** Le décalage variable
entre pièce et pince n'est pas compensé. Le calcul FK peut être précis dans son modèle
sans que le bras ou la pièce réelle le soient. Les hauteurs physiques et le dégagement
doivent être validés sur la cellule. À vitesse de pince réduite, vérifier particulièrement
qu'elle a effectivement libéré la pièce avant le retour : le maintien repose sur la
séquence commandée, pas sur une mesure de fin d'ouverture ajoutée ici.

Avant prise, une pièce déjà détectée dans la case bloque la dépose. Après fin du trajet,
le contrôleur attend un tampon caméra renouvelé, puis cherche une seule pièce conforme
de la forme attendue dans la case. Le centroïde du contour reprojeté donne l'estimation X/Y.
Absence, ambiguïté ou erreur caméra : arrêt sans reprise automatique et résultat non confirmé.
Ce contrôle est limité par la détection : une pièce non détectée ne devient pas une
preuve que la case est physiquement vide.

Les logs affichent séparément :

```text
Prise détectée (repère ArUco 0) : X=… mm, Y=… mm.
Centre visé (case_1_2, théorique) : X=512.5 mm, Y=-113.5 mm.
Dépose mesurée (case_1_2, repère ArUco 0) : X=… mm, Y=… mm ; écart au centre=… mm.
```

Résultats locaux de la session réelle :

- `robot_control_data/auto/state.json`, champ `last_delivery`, également lu par la page.
- `robot_control_data/auto/deliveries.jsonl`, une ligne JSON par résultat de tentative,
  conservée au-delà des dernières lignes visibles du journal.
- `last_delivery` est invalidé au début d'une nouvelle tentative : coordonnées nulles,
  `measurement_valid: false`, `status: pending`. Une tentative échouée ou arrêtée reste invalide.

Exemple fictif d'un résultat, à ne pas prendre comme une mesure réelle :

```json
{"cell":"case_1_2","shape":"triangle","frame_id":"mat_aruco_0","units":"mm","target_mm":{"x":512.5,"y":-113.5},"measured_mm":{"x":514.0,"y":-112.0},"error_mm":2.1,"measurement_valid":true,"status":"measured","measurement_source":"top_camera_estimate","yaw_deg":null,"uncertainty_mm":null}
```

Le fichier ajoute aussi un identifiant, un horodatage et la raison de validité ou d'échec.
Une décimale affichée n'est pas une précision de 0,1 mm. `measurement_valid` signifie
qu'une pièce unique attendue a été reconnue, pas qu'une tolérance métrologique a été validée.
Pas d'angle de pointe, de transformation Stäubli, d'autorisation READY ni d'émission TCP :
les coordonnées sont disponibles localement pour préparer ces étapes, pas pour déclencher
directement une prise du partenaire. Ne pas reprendre automatiquement une pièce mal centrée.

Vérifié hors matériel : correction FK des quatre trajets existants, ordres de pince et
extrémités préservés, limites de pas, cible inaccessible, coordonnées après une dépose
simulée, centroïde de triangle, images renouvelées, case occupée, absence/ambiguïté et
invalidation des mesures précédentes. Aucun essai de dépose sur le vrai bras.

## Sources

- Dépôt au commit `e466943` : `robot_control/auto/cells.py`, `controller.py`, `session.py`,
  `runtime.py`, `web.py` ; `robot_control/target/drops.py`, `trial.py`, `conformity.py`.
- [Audit CPU/GPU](audit-cpu-gpu-2026-11-17.md), mesures hors matériel et limites.
- [Socket Programming HOWTO, Python 3.12](https://docs.python.org/3.12/howto/sockets.html) : flux, délimitation et lectures partielles.
- [API socket Python 3.12](https://docs.python.org/3.12/library/socket.html) : modes bloquants et délais de communication.
