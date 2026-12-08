# 6 · Échanger avec Romo

Romo est le bras Stäubli de Pierre. Il dialogue avec nous en TCP avec le protocole texte de Pierre : des messages ASCII
terminés par `@`, détaillés dans [communication/README.md](../../communication/README.md). Le protocole JSON
(`REQUEST`/`READY`…) imaginé en novembre n'a jamais été codé ; il est [archivé](../archive/depose-orientee-et-tcp-ip.md).
On ne garde qu'un seul robot dans la zone à la fois.

**DJI, état au 8 décembre :** le mode normal `so101 auto` et le menu utilisent désormais une
mesure combinée si `robot_control_data/link/dji.json` active explicitement un profil DJI local.
Sans ce fichier (ou avec `enabled=false`), la Logitech seule reste sélectionnée et le journal le dit.
Avec DJI activée, la production essaie d’abord un lot Logitech de sept images fraîches :
une pose complète stable est prioritaire et évite l’ouverture DJI. Sinon, elle mesure la DJI et
applique la sélection combinée existante. En automatique, ce lot validé est envoyé immédiatement,
sans recommencer un second lot : offre âgée d’au plus une seconde, bras au repos, verrou de zone,
demande et session inchangées. Le mode manuel conserve une seconde acquisition à la confirmation.
Le comparatif `--compare-dji CONFIG` reste séparé, sans TCP ni envoi.

La ligne Romo s'allume sur la page, avec l'adresse et le port, demandés une fois par PC. Tant qu'elle est allumée,
aucun bouton de la page ne fait bouger le bras.

Après `START`, notre bras trie les non-conformes vers la poubelle. Une `DEMANDE` attend la fin de la pièce en cours.
Notre bras ne pose la forme demandée qu'après `ZONE_OK`. Après le trajet de dépose, il reste verrouillé.
Il faut un repos mesuré continu et une seconde de stabilisation avant la première mesure. La caméra cherche la
forme dans tout le carré Romo, sans imposer son quart de case. Un lot frais de sept images stables valide X/Y et angle en automatique,
puis `FORME_PRESENTE` part automatiquement une seule fois : aucun clic « Mesurer / Envoyer » en mode automatique.
Une mesure refusée ou instable laisse la dépose en attente ; nouvelle tentative deux secondes après la précédente.
Aucun abandon pour ce seul refus caméra, aucune autre prise pendant l'attente. Après l'envoi, les mesures s'arrêtent
jusqu'à une éventuelle demande de correction de Romo. Le repos mesuré, le verrou de zone, les contrôles d'angle et
l'absence de coordonnées inventées restent exigés. Un arrêt matériel ou une rupture du dialogue reste bloquant.
Le mode manuel, sans coordinateur, conserve ses boutons et sa confirmation.

```mermaid
flowchart TD
  LIBRE["LIBRE : tri des<br/>non-conformes"] -- "DEMANDE,forme" --> DISPO{"Forme conforme<br/>sur le tapis ?"}
  DISPO -- "non : FORME_ABSENTE" --> LIBRE
  DISPO -- "oui : RESERVE_ZONE" --> POSE["ZONE_OK : prise et dépose<br/>ou absence après 6 s<br/>puis bras verrouillé"]
  POSE --> MES["Repos + stabilisation 1 s<br/>carré complet : Logitech<br/>sinon secours DJI<br/>si profil local activé"]
  MES --> CLIC{"Lot frais stable complet ?<br/>triangle : médianes + perspective"}
  CLIC -- oui --> FP["FORME_PRESENTE,<br/>forme,x,y,angle<br/>coordonnées journalisées après TCP<br/>compteur déjà incrémenté"]
  FP --> ZONE{"RESERVE_ZONE :<br/>notre bras au repos ?"}
  ZONE -- "oui : ZONE_OK" --> RZ["Romo dans la zone<br/>option : tri poubelle hors zone<br/>ZONE_LIBRE → ACK"]
  RZ -- "PIECE_NON_DETECTEE<br/>(sans bouger notre bras)" --> MES
  RZ --> LIBRE
  CLIC -- "non : attendre 2 s" --> MES
  ZONE -- non --> DEF["ABANDON_IA<br/>défaut, zone inconnue"]
  class CLIC,ZONE,DEF guard
  classDef guard fill:#fde2e2,stroke:#c00,color:#600
```

**Repère : le point rouge fait foi** (ADR-003). Origine au coin intérieur bas gauche du ruban du carré de droite,
mesurée le 30/11 dans `calibration/link/romo_frame.json` : (438,8 ; −172,8) mm dans le repère du tapis. +X vers la
droite, +Y vers le haut sur la vue du dessus, millimètres entiers de 0 à 100, angle de −180 à 179°. L'origine de
`calibration/twin/scene.json` est mesurée **16 mm plus bas en Y** que ce point rouge, d'après la photo et la caméra du dessus.
Cet écart est **non vérifié à la règle**.

**La mesure native Logitech.** 7 images neuves sont prises. Sur chacune, la pose de la caméra est recalée sur 3 repères ArUco au moins.
Le centre doit être vu sur les 7 images, à 2 mm près. Il faut un angle sur 5 images au moins, qui concordent à 5° près.
L'angle donné est celui que veut Pierre :

| Pièce | Angle envoyé | Calcul |
|---|---|---|
| Hexagone | un côté plat (modulo 60°) | contour entier : les 6 bosses de la distance au centre, puis +30° |
| Étoile | une pointe (modulo 72°) | contour entier : les 5 bosses |
| Triangle | la pointe de la hauteur (−180..179°) | direction du centre vers la pointe principale |
| Rond | 0 | — |

Un seuil de netteté refuse un contour ambigu : 0,015 pour l'hexagone, 0,05 pour l'étoile. Il a été mesuré sur les
enregistrements du 23/11.

**Fichiers sources** : `robot_control/link/protocol.py` (machine à états), `robot_control/link/tcp.py`,
`robot_control/link/service.py` (`RomoLink`, `camera_measure`), `robot_control/link/dual_camera.py`, `robot_control/link/panel.py` (`Offer`, `confirmable`),
`robot_control/link/automation.py` (`RomoAutomation`), `robot_control/link/camera_pose.py` (`contour_angle`,
`pose_from_detections`), `scripts/camera_romo.py`, `calibration/link/romo_frame.json`.

**Non validé** :
- Le 30/11, le dialogue a marché avec le vrai Romo, mais la position et la prise n'étaient pas validées (« hors de portée »).
- Le tri orchestré par Romo n'a pas été essayé avec les deux robots : seulement en simulation (8).
- La précision réelle de l'angle n'est pas mesurée : il faut un essai caméra seule sur gabarit (0, 15, 30, 45°, 3° au plus).
- Le triangle est refusé environ 1 fois sur 10 en simulation : sa pointe est ambiguë.


### Compatibilité après changement de branche (4 décembre)

`link/star_tracking.py` est conservé sur `dev` pour satisfaire l’import différé du suivi d’étoile d’une session chargée avant le changement de branche. Le module produit une copie corrigée ; il ne modifie ni les pixels sources ni les couleurs hors masque. Le service natif de cette version de `dev` ne l’appelle pas : cela ne réintègre pas automatiquement les fonctions de l’autre branche. Un changement de branche exige toujours un arrêt complet puis un redémarrage de la cellule, les deux robots hors échange. Aucun angle ni coordonnée fictif n’est envoyé ; validation logicielle seulement.

### Calcul utile seulement

Une image contenant zéro, plusieurs pièces ou une mauvaise forme suffit déjà à refuser le lot : la mesure interrompt alors l’analyse des images restantes. Une mesure valide exige toujours sept images. Le message indique les formes et X/Y locaux des objets comptés (quatre au plus), sans calcul d’un second affichage. La file de prise n’est plus réanalysée pendant l’attente de mesure après dépose ; la vue brute reste actualisée.

### Pièce réservée non retrouvée

Une observation manquante après une prise ratée ne déclenche plus de défaut immédiat. Le bras se verrouille pendant six secondes d’observations ; si la pièce redevient conforme, la reprise est autorisée sur ses coordonnées actuelles. Si elle reste absente/non conforme/écartée, `FORME_ABSENTE@` est envoyé uniquement bras au repos, puis phase `ATTENTE_DEMANDE` sans mouvement. Après le maximum de prises récupérables ratées, même notification. Pierre doit accepter ce message après `ZONE_OK` et envoyer une nouvelle demande. Le repos est attendu jusqu’à 5 s, bras verrouillé (il n’est mesuré qu’un tour après le résultat de la prise). Les défauts matériels, arrêts et retour au repos non confirmé après ce délai restent terminaux. Les messages caméra décrivent désormais la cause : objet absent, objets multiples et positions locales, position ou orientation instable, pointe/côtés illisibles, repères masqués.

Le trajet terminé est déjà compté avant la mesure : `FORME_PRESENTE` ne réincrémente pas les compteurs. Mesure et autorisation d’envoi restent indépendantes des statistiques.

Après une écriture TCP réussie de FORME_PRESENTE, le journal affiche la forme, X/Y en mm, angle et origine point rouge. Ce message décrit une écriture réussie, pas un accusé de réception de Pierre. Le journal brut du protocole est conservé.


### Production combinée (8 décembre)

`link/dual_camera.py:production_camera_measure` est appelé par `scripts/rollout_v2.py` en mode
normal. Le profil actif de ce PC est `a0800855df3340ae98b61fd73ce01ad5` (référence neuve à 26 cm,
1920 × 1088 reçus, image utile 1920 × 1080). Les X/Y natifs valides et l’angle DJI sont préférés ;
DJI seule si la position native manque ; Logitech complète en secours d’un refus de reconnaissance
DJI. Les désaccords >3 mm ou >5° selon la symétrie, objets multiples et défauts techniques DJI
restent refusés selon les règles de sélection du comparatif. Aucun angle n’est inventé.

La méthode `fresh(shape, after_frame)` contourne l’attente préalable de la seule Logitech :
chaque caméra est tentée indépendamment. Repos exigé avant et après le lot. La méthode est appelée
à la proposition **et** à la confirmation : aucune mesure mise en cache n’est réutilisée pour envoyer.
Les règles existantes de fraîcheur (30 s), cohérence entre propositions (2 mm / 5°), session,
demande, verrou de zone et envoi unique restent dans `service.py`/`panel.py`.
Chaque lot conserve ses sources, refus, sélection et empreinte de profil sous
`robot_control_data/link/measurements/`. Les journaux distinguent « mesure retenue, pas encore envoyée »
et « coordonnées transmises » après écriture TCP réussie.
Une panne DJI laisse l’échange en attente et déclenche les nouvelles mesures habituelles ; elle
ne provoque pas un basculement technique silencieux sur la Logitech.

**Validation :** tests avec caméras simulées, service Romo et dialogue local. Le profil initial du 8 décembre avait été vérifié
sur triangle immobile [72,71,−37]. Le profil actif après recalibration est vérifié sur deux lots
hexagone [21,21,12], 7/7 chacun.
Le cycle réel entre les deux bras avec cette nouvelle intégration reste à essayer par les opérateurs.

Après le blocage de recalage à 33,8 px, une nouvelle référence vide a remplacé le profil actif (ancien conservé). Le recalage accepte désormais les petites variations selon les marges 12/2,5/1,5 px du profil ; les refus remontent la cause DJI détaillée. Voir [la mesure](05-deposer-verifier.md#marges-de-recalage-par-profil-et-nouvelle-référence-8-décembre-après-échange-romo).

### Délais et travail simultané (8 décembre)

Les deux lots frais et les critères de stabilité sont conservés. Le détecteur DJI traite seulement
le rectangle de pixels entourant le carré utile (marge 5 mm + 8 px pour les filtres), sans changer
la résolution ni la calibration ; les contours retrouvent leurs coordonnées originales avant projection.
Le worker minimal `hardware/dji.py` évite les imports de métrologie à chaque ouverture et garde sept
images consécutives après quinze images de chauffe. L’attente du repos est sondée toutes les 0,1 s,
avec toujours une seconde de stabilisation. Le journal donne les durées des deux caméras et le délai
fin de dépose → `FORME_PRESENTE` envoyé ; une panne reste un refus, retenté après 2 s.

Option par PC : `robot_control_data/link/automation.json`, contenu `{"parallel_trash": true}`.
Elle est activée sur le PC de Tim après confirmation de Pierre et Tim des trajets séparés des bras
le 8 décembre. Après `FORME_PRESENTE`, WALL-E attend `RESERVE_ZONE`, contrôle son repos, répond
`ZONE_OK`, puis peut trier uniquement les non-conformes vers la poubelle pendant `ROMO_EN_ZONE`.
Il ne dépose aucune autre pièce dans le carré pendant la prise de Pierre. Une correction de mesure
verrouille les nouvelles prises et attend la fin du tri courant et le repos avant de mesurer.
Sans option, le comportement reste séquentiel. Changer de montage impose de revalider la séparation.

Rejeu hors matériel de six lots réels : calcul DJI 3,46–4,04 s → 0,61–0,73 s ; mêmes trois poses
valides et mêmes trois refus. Ce gain CPU ne certifie pas encore le délai total en séance.
Le tri simultané a été testé en dialogue TCP simulé, pas exécuté par l’agent sur les robots.

### Correction du blocage réel à 11 h 18 (8 décembre)

Le journal donnait 5,6–5,8 s par lot : le gain CPU précédent ne supprimait pas le coût d’ouverture
et d’acquisition DJI. Une première pose Logitech [18,10,39] était valide, puis le second lot refusait
les contours fragmentés de l’hexagone ; la DJI refusait la forme ou perdait son ArUco. Aucun envoi TCP
n’avait lieu. En production rapide, `CombinedMeasure(prefer_native=True)` accepte directement une
Logitech complète (sept positions stables et cinq angles cohérents). Sinon le secours DJI conserve
les refus techniques et géométriques. La confirmation automatique consomme le lot valide, sous une
seconde, et recontrôle repos/zone/demande/session/unicité ; aucun second lot n’annule un premier lot
stable. Un clic manuel exige toujours une nouvelle acquisition. Pas d’envoi de coordonnées inventées.
Rejeu du lot b6146d9 : même pose [18,10,39], calcul 0,413 s, sans acquisition matérielle ni TCP.
Le délai complet en séance reste à vérifier. Les règles plus anciennes à deux lots ci-dessus
hors description courante retracent la méthode précédente.

### Médianes et distances visibles (8 décembre)

La sélection de pointe utilise `median_apex` dans `target/triangle_scores.py`, partagé par
`link/camera_pose.py` (Logitech) et `auto/dji_measure.py` (DJI). Les pixels sont rétroprojetés dans
le plan à Z=13,5 mm avant le calcul des milieux, médianes et distances ; aucune comparaison des
longueurs dans l’image inclinée. La calibration existante n’est pas changée.

Chaque lot conserve `triangle_diagnostics` par image : sommets métriques, milieux opposés,
intersection des médianes, distances, écart d’ambiguïté, seuil et angles. Le journal donne les
trois distances en mm et la pointe retenue, sans scores ni probabilités. La photo
`triangle-pointes.png` montre les trois médianes, leur centre, les sommets numérotés et une flèche
jaune vers le plus éloigné si la mesure n’est pas ambiguë. Tous ces points sont projetés depuis le
plan réel pour le rendu : le centre en pixels n’est pas la moyenne des sommets pixels.

Les numéros S1/S2/S3 appartiennent à leur image. La photo et la ligne de journal se rapportent à
la même image. Une erreur d’écriture de la photo reste diagnostique et ne bloque pas une mesure.
Sept positions et cinq angles cohérents sur sept restent nécessaires. Le transport des angles
ne change pas (0° +X/droite, 90° +Y/haut), sans décalage 90° ajouté. Tests sur rotations et caméras
obliques avec distorsion ; rejeu des quatre lots DJI disponibles : mêmes angles 112,109,−173,57°.
Les vues natives restent variables avec la segmentation et la référence vide actuelle ; pas de
validation matérielle ni du repère outil de Pierre dans cet essai.
