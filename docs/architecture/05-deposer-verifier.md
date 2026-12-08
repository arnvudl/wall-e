# 5 · Déposer et vérifier

Avant la prise, le contrôleur refuse de viser une case déjà occupée. Avec Romo, c'est un défaut. Il prépare le trajet de
dépose de la case ou de la poubelle. Ce trajet a été enregistré au leader, puis choisi parmi les démonstrations : c'est
celui qui lâche le plus près du centre de la case. Une copie est corrigée vers le centre (3 cm au plus), puis décalée du
réglage X/Y de la page (−10 à +10 mm). Si la cible n'est pas atteignable, l'essai est refusé avant la prise. Une fois la
pièce tenue, le modèle est coupé : le trajet est raccordé en douceur à la posture du bras, joué jusqu'au bout, puis le
bras revient au repos.

Après la dépose, une nouvelle image du dessus vérifie la case : une seule pièce, de la bonne forme, conforme, au centre
de la case. La mesure va dans `robot_control_data/auto/deliveries.jsonl`, et le programme ne remplace jamais une mesure
manquante par la cible. Avec Romo, ce contrôle de sous-case est remplacé par la mesure automatique du carré complet après stabilisation (6), avec reprises caméra sans abandon.

```mermaid
flowchart TD
  CIBLE["Cible + case (3)"] --> OCC{"Case libre ?"}
  OCC -- non --> STOP["Arrêt · défaut si Romo"]
  OCC -- oui --> PLAN["Trajet de la case :<br/>centré, + décalage X/Y,<br/>atteignable ?"]
  PLAN --> TENUE["Pièce tenue (4) :<br/>modèle coupé"]
  TENUE --> JOUE["Trajet rejoué, retour au repos<br/>réussi : compteur +1"]
  JOUE -- "Romo : stabilisation,<br/>mesure et envoi auto (6)" --> ROMO["Tout le carré ; refus caméra :<br/>attendre 2 s puis remesurer"]
  JOUE -- "comparatif DJI : repos ≤5 s,<br/>repère fixe, marges du profil,<br/>deux lots frais, paquets filtrés,<br/>secours Logitech, sans TCP, pause" --> JOURNAL
  JOUE -- "démo : trajet exécuté" --> JOURNAL
  JOUE -- "hors Romo et hors démo" --> MESURE{"Image du dessus :<br/>1 pièce, bonne forme,<br/>conforme ou validée opérateur ?"}
  MESURE -- oui --> JOURNAL["deliveries.jsonl<br/>confirmation ou trajet démo"]
  MESURE -- non --> NON["À vérifier :<br/>tri maintenu, compteur inchangé"]
  class OCC,MESURE,STOP guard
  classDef guard fill:#fde2e2,stroke:#c00,color:#600
```

Réglages de la page qui agissent ici : décalage de dépose X/Y, hauteur de transport, vitesse vers la case et vers la poubelle,
case de chaque forme.

Le journal `deliveries.jsonl` contient aussi un champ `exchange_pose` dans l'ancien repère `exchange_bottom_left` (coin du
rectangle d'échange configuré). Il n'est plus envoyé à Romo : Romo reçoit les coordonnées du point rouge (6).

**Fichiers sources** : `robot_control/target/drops.py` (`DropPath`, `blend_from`, `center_drop`, `DropPlanner`),
`robot_control/auto/controller.py` (`_report_delivery`), `robot_control/auto/delivery.py` (`delivery_measurement`),
`robot_control/auto/state.py`, `robot_control/target/trial.py`.

**Non validé** : la précision du lâcher centré n'est mesurée que par la cinématique du bras, pas sur le tapis. Le réglage
X/Y n'a pas été calé en séance.

Hors Romo, une validation opérateur de la prise reste reconnue lors du contrôle de cette dépose : une seule pièce de la forme attendue doit être identifiée dans la case. Une mauvaise forme ou plusieurs pièces restent refusées. L’événement de dépose indique `operator_validated`.

Une dépose non confirmée par la vision augmente seulement le compteur `unconfirmed` affiché « à vérifier », pas `failed`. « Prises ratées » compte uniquement les essais dont le runner signale un échec. Chaque trajet conforme terminé est compté une seule fois dans `delivered`, avant toute mesure, y compris avec Romo ; une mesure manquante ne devient jamais une confirmation fictive. La remise à zéro efface également le compteur à vérifier.

En démo locale, les trajets terminés sont comptés comme déposes exécutées sans mesure métrologique après chaque pièce (`status=demo_executed`, `measurement_valid=false`). La zone est toujours observée pour vérifier sa case habituelle avant la prise ; aucun envoi à Romo.

Les compteurs déposées/jetées suivent le trajet terminé signalé par le runner, sans dépendre de la caméra. Hors Romo, une mesure refusée reste un diagnostic et ne coupe plus le tri. Un trajet interrompu ou raté n’est pas compté comme terminé.

### Comparatif DJI après dépose (sans Pierre)

**État validé en séance le 7 décembre :** dernière série neuve de dix déposes, Logitech 6/10,
DJI 9/10, propositions sélectionnées 10/10. Ce sont des mesures disponibles après dépose,
pas un taux de réussite des prises ni une certification de précision absolue.
L’essai immobile DJI seul utilise `python scripts/dji_compare.py measure CONFIG --shape triangle` ;
voir [les commandes et le profil exacts](../guides/outils.md#dji-osmo-action-6-à-26-cm--essai-immobile-et-preuve-pia).

`so101 auto --compare-dji CONFIG` conserve prise et trajet normaux. Après un trajet conforme réussi,
le contrôleur passe en pause, exige le repos mesuré pendant une seconde et lance en parallèle deux
lots de sept images fraîches : dessus (Bridge existant) et DJI USB nommée `OsmoAction6`.
Chaque caméra utilise le détecteur et les règles de `link/camera_pose.py`, sur le carré complet de Pierre.
La mesure de l’autre caméra est tentée même si l’une échoue. Pas de nouvelle tentative cachée :
un lot refusé reste refusé dans le bilan. Détection correcte sur 7 images et mesure complète sont
comptées séparément. Le mode comparatif n’instancie ni `RomoLink` ni coordinateur TCP.
Il ne remplace pas une mesure absente par la cible et ne commande pas la prise suivante.

La référence vide et la calibration DJI sont préparées séparément avec
`python scripts/dji_compare.py prepare --height-cm 63`, après confirmation `VIDE`.
Chaque préparation crée un nouveau dossier ignoré sous `robot_control_data/dji-comparison/`.
Seules les bandes noires de transport sont retirées ; les pixels du portrait restent à leur taille native.
Le modèle expérimental DJI ajuste focale, distorsion radiale et pose sur les quatre ArUco connus et
la hauteur verticale mesurée. La projection utilise le dessus de pièce à 13,4 mm. La calibration des
caméras actuelles et celle du bras ne changent pas. Une modification du cadrage impose une nouvelle préparation.

Chaque dépose conserve images brutes, résultats indépendants, raisons de refus et écart X/Y/angle
(modulo 72° étoile, 60° hexagone, 360° triangle ; sans angle cercle). Les fichiers `results.jsonl`
et `summary.json` se trouvent dans le dossier `runs/session` annoncé dans le journal ; bilan lisible
avec `python scripts/dji_compare.py report DOSSIER_SESSION`.
Seuils de comparaison : 3 mm et 5° ; il s’agit d’un accord entre caméras, jamais d’une preuve d’exactitude.
Les échecs de prise restent dans les compteurs normaux et ne sont pas des tentatives de mesure.

**Essai matériel non terminé :** les premières images DJI réelles en portrait montrent une reconnaissance
instable du triangle (découpage en deux objets ou confusion avec un cercle), malgré le repérage de sa couleur.
La calibration estimée à 63 cm reprojette les marqueurs à environ 0,53 px ; cela ne valide pas les coordonnées
ni l’angle de la pièce. Aucun mouvement ni envoi à Pierre n’a été exécuté pour préparer ce mode.

Sources supplémentaires : `robot_control/auto/camera_comparison.py`, `scripts/dji_compare.py`,
`scripts/rollout_v2.py` (`run_session`), `robot_control/modes/auto_mode.py`.


Correction de synchronisation du comparatif : le signal de fin du trajet précède d’un tour de contrôle
la mise à jour du repos mesuré. Le comparatif attend désormais jusqu’à 5 s pour obtenir 1 s de repos
continu avant l’acquisition. Un délai dépassé conserve l’événement avec `attempted=false` et augmente
`not_acquired`, sans augmenter le nombre `camera_attempts` utilisé comme dénominateur des succès caméra.
Les vrais refus de détection/orientation restent des échecs de mesure. Le contrôleur ne commande aucun
mouvement supplémentaire pour atteindre ce repos. Correction vérifiée sans matériel ; nouveau cycle réel à tester.


### Variante DJI fixe à 26 cm : carré + un ArUco

Préparation : `python scripts/dji_compare.py prepare --height-cm 26 --fixed-square --square-mm 100 100`.
La dimension intérieure de 100 × 100 mm a été confirmée à la règle par Tim. Cette variante trouve les
quatre bords intérieurs du ruban blanc, ajuste leurs lignes et les intersecte : elle évite les sauts de
coins dus aux reflets. L’ArUco visible sert à orienter le carré et à contraindre l’échelle de 48 mm ;
sa position métrique est ajustée par rapport au carré mesuré, qui définit ici le zéro physique.
Le modèle reste une caméra perspective avec distorsion radiale et hauteur mesurée ; le détecteur
projette au-dessus de la pièce, et non sur le tapis. La calibration est expérimentale.

La DJI n’est plus recalée à chaque mesure sur trois marqueurs : sa pose est figée. Le marqueur de
contrôle doit rester visible : déplacement médian ≤ 3 px, maximum ≤ 5 px et déformation résiduelle ≤ 1,5 px ; les quatre coins du carré
ajustés par lignes doivent rester stables (écart médian ≤ 4 px, aucun coin au-delà de 8 px). Sinon refus explicite, sans recalage silencieux.
Ce chemin `mode=fixed_square`, initialement réservé au comparatif, peut depuis le 8 décembre
être activé explicitement dans le fournisseur de production. La calibration native reste séparée.

Les premières images réelles à 26 cm passent le contrôle du repère fixe, mais le détecteur couleur
compte encore plusieurs parties du triangle (surface orange et flancs rouges). Le lot est refusé :
ce nouveau repère ne prouve donc pas encore la réussite de la reconnaissance ni la précision X/Y/angle.
Cette observation initiale précède les corrections géométriques et les séries réelles ci-dessous.
Sources : `robot_control/auto/dji_fixed_square.py`, `camera_comparison.py`, `scripts/dji_compare.py`.


### Mesure géométrique de la face supérieure DJI

Le comparatif DJI fixe utilise désormais `auto/dji_measure.py`. La couleur sert à localiser les
composantes de premier plan par différence chromatique au fond vide ; elle ne choisit plus la forme.
La face claire et les flancs sombres appartiennent d’abord à une seule composante. Une partition Lab
sépare la face supérieure, puis un contour à distance Lab bornée évite d’inclure les flancs. Les deux
pièces séparées restent deux composantes ; un objet géométriquement indéterminé reste inconnu.
Les contours sont projetés au niveau du dessus de pièce. La forme est jugée dans le plan métrique :
triangle par ses trois lignes ajustées, étoile par son contour à cinq pointes, cercle/hexagone par leur
remplissage et leur harmonique. Aucun angle ou type attendu n’est injecté dans cette reconnaissance.

La pointe isocèle vient du triangle ajusté aux bords, comparé aux proportions 31/31/28. La marge de
confiance est adaptée à la taille en pixels : 0,10 vers 20 px, décroissante jusqu’au plancher 0,05
au-delà de 40 px ; une figure équilatérale reste refusée pour la pointe principale. Les exigences de
lot restent sept positions cohérentes et au moins cinq angles cohérents. La caméra actuelle conserve
son détecteur initial, ce qui distingue changement de méthode et changement de caméra.

Si la pointe manque mais que les sept centres sont valides et stables, les X/Y sont affichés séparément
(`position_ok`) et comparés. Cela ne transforme pas le refus d’angle en mesure complète ni en commande
pour Pierre. Les écarts de positions et les écarts de mesures complètes ont des compteurs distincts.
Rejeu reproductible, sans caméra ni bras : `python scripts/dji_compare.py replay CONFIG DOSSIER_IMAGES...`.

Validation réelle limitée : trois lots de sept images, trois orientations du triangle, passent après
correction ; un quatrième lot neuf en direct passe aussi (environ 0,09 mm / 0,44° de variation interne).
Cela n’établit pas l’exactitude absolue ni une fiabilité universelle. Autres formes validées sur images
synthétiques seulement ; nouvelle comparaison après dépose automatique et contrôle à la règle à faire.


Contrôle ArUco robuste : la norme du déplacement est évaluée sur la médiane des quatre coins
(maximum 5 px), avec une limite de déformation de 1,5 px autour de la translation médiane.
Un déplacement cohérent supérieur à 3 px reste refusé. La caméra reste figée, sans ajustement
silencieux. Cela corrige un lot dont le pire coin oscillait de 3,003 à 3,045 px, alors que le
reste du marqueur restait sous 3 px. Les messages indiquent deux décimales et distinguent
médiane, maximum et déformation. Le rejeu du cycle complet donne les deux poses : dessus
(66,57 ; 81,89 mm, −91°), DJI (67,27 ; 85,18 mm, −94°), distance XY 3,36 mm et angle 3°.
Ce seul accord ne justifie ni une correction fixe ni une validation de précision absolue.


### Quatre formes : cercle et contrôle du ruban sur lot

Le contrôle du repère fixe agrège maintenant les coins du ruban sur les sept images : tous les ArUco
doivent passer leurs gardes individuels, puis les coordonnées médianes de chaque coin du ruban sont
comparées à la référence figée. Les limites du ruban restent médiane ≤ 4 px et maximum ≤ 8 px ;
les variations isolées dues aux reflets ne deviennent plus un déplacement du carré. Un déplacement
cohérent du ruban sur le lot reste refusé. `fixed_batch_camera` ne recale ni l’image ni la caméra.

Pour distinguer cercle et hexagone, l’analyse de forme normalise une ellipse ajustée (rapport d’axes
≤ 1,35), sans modifier les coordonnées ni l’angle métrique. L’hexagone reste testé en premier par son
harmonique à six bosses. Le cercle utilise ensuite un rayon au 95e percentile, un remplissage > 0,85
et une variation radiale < 0,04 : un pixel de contour saillant ne gonfle plus artificiellement le cercle
englobant. La mesure de centre reste celle du contour d’origine.

Rejeu des quatre déposes enregistrées : DJI quatre mesures complètes sur quatre après correction,
contre trois sur quatre dans le programme avant correction ; caméra actuelle une sur quatre.
Trois paires XY sont disponibles : écarts triangle 4,21 mm, cercle 2,18 mm, étoile 3,86 mm.
L’hexagone n’est pas comparable, l’ancienne caméra comptant deux objets. La réussite sur le même
jeu d’images après ajustement n’est pas un nouveau taux indépendant ; cycle réel à confirmer.


### Translation d’image bornée et proposition combinée

Les déplacements stables de l’image inférieurs à 6 px sont maintenant compensés explicitement
sur les images de calcul à partir du seul ArUco visible : translation médiane des quatre coins
sur sept images, déformation maximale 1 px et variation inter-images maximale 0,75 px. Les images
brutes et les fichiers de calibration sont conservés ; la correction et ses métriques sont dans
`registration` et dans le journal. Ce recalage n’utilise jamais la mesure Logitech ni un décalage
numérique choisi pour rapprocher les coordonnées. Un mouvement plus grand, une rotation/variation
de forme du marqueur, sa perte ou une instabilité inter-images restent refusés.

Le ruban définit le repère à vide lors de la préparation et du guide ; il n’est plus exigé
entièrement visible après dépôt, car les pièces peuvent le masquer. Pendant la mesure occupée,
le contrôle de pose repose sur les sept observations du marqueur et le recalage borné.
Le traitement du vert compare saturation/contraste à un fond médian sans les lignes jaunes pour
éviter qu’une ligne brillante coupe les pointes de l’étoile ; la couleur ne force pas la forme.

Le comparatif affiche une proposition combinée **sans pilotage ni envoi** : position Logitech si
valide, angle DJI si valide, sinon repli sur la mesure DJI ; un angle natif valide peut compléter
une position DJI valide. Si les deux positions existent, leur écart doit être ≤ 3 mm ; si les deux
angles existent, accord à 5° selon la symétrie. Aucun angle absent n’est inventé et aucune moyenne
ne masque un désaccord. Le journal enregistre les sources ; `sent_to_romo=false` reste explicite.

Rejeu de deux séries de quatre déposes : huit lots DJI complets et huit propositions combinées.
Cinq paires de positions valides ont des écarts entre 0,47 et 2,45 mm. Les images ont servi à
corriger la méthode : la prochaine série de dix cas doit confirmer ce résultat indépendamment.

Le comparatif accepte aussi une mesure complète Logitech seule lorsque la DJI refuse de reconnaître la forme (forme inconnue ou aucune pièce reconnue). Les défauts techniques/calibration, objets multiples et désaccords restent refusés. Le journal « Pour Pierre — TEST NON ENVOYÉ » donne X/Y en mm, angle, origine point rouge et sources ; aucun TCP en comparatif.

### Origine, source et défaillance : comportement réellement codé

- Production Romo normale : si un profil local DJI est activé, la sélection combinée ci-dessous
  fournit la pose via `link/dual_camera.py`. Sans profil activé, Logitech seule explicitement journalisée.
- Comparatif : X/Y Logitech s’ils sont valides et confirmés par la position DJI ; angle DJI si
  lisible, sinon angle Logitech valide. DJI seule si la Logitech n’a pas de position valide.
  Une mesure Logitech complète est aussi admise si la DJI ne reconnaît aucune pièce ou une forme
  inconnue. Ce secours ne s’applique pas à une autre forme reconnue, plusieurs objets, une résolution
  changée, un défaut de calibration ou une panne de capture. Aucun envoi TCP, quelle que soit la source.
- Les pixels sont projetés dans le plan du dessus de pièce (**Z=0,0135 m dans le code**), puis
  les coordonnées tapis en mm deviennent `X_Romo=X_tapis−438,8`, `Y_Romo=Y_tapis−(−172,8)`.
  L’origine est le point rouge au coin intérieur bas gauche du carré ; +X droite, +Y haut sur
  la vue du dessus. Domaine 0–100 mm, arrondi à l’entier pour le protocole. Ce n’est pas le repère
  articulaire du bras, et l’angle n’est pas une conversion Euler/RX universelle.
- Angle : cercle 0°, étoile une pointe modulo 72°, hexagone un côté plat modulo 60°,
  triangle pointe principale de l’isocèle (−180 à 179°). Sept positions stables et au moins cinq
  angles cohérents sont nécessaires, sauf cercle. Si aucun angle valide n’existe, pas de pose complète ;
  des X/Y seuls peuvent rester disponibles comme diagnostic. En production, la mesure reste en attente
  et est retentée toutes les deux secondes, sans annoncer une pose à Pierre.
- Une DJI sans réponse interrompt sa capture après 15 s et produit un refus explicite. Le comparatif
  garde l’autre résultat mais ne fabrique pas une proposition à partir d’une panne technique ; il
  reste en pause, sans nouvelle prise. Le mode volontairement Logitech seule reste indépendant de la DJI.

La dernière série réelle a sept paires XY à **0,1–2,2 mm** d’écart et quatre paires d’angles non
circulaires à **1–2°**. La case cercle est comptée dans `paired` mais n’a pas d’orientation à comparer.
Ces écarts sont des accords entre capteurs ; ils ne sont pas des erreurs mesurées à une vérité terrain.

Depuis le 8 décembre, la sélection validée en comparatif est aussi utilisée par la production explicitement activée sur ce PC ; voir [le dialogue Romo](06-echanger-romo.md#production-combinée-8-décembre). Le comparatif reste sans TCP. La nouvelle référence paysage est séparée des profils du 7 décembre.

La capture DJI de mesure utilise aussi le décodage paquet par paquet (`hardware/dji.py`) :
les données invalides isolées ne deviennent jamais des images de mesure. Une corruption
persistante (30 paquets invalides sans image valide) reste un refus, et la limite de capture
de 15 s reste inchangée. Aucun repli technique silencieux n’est ajouté.


### Marges de recalage par profil et nouvelle référence (8 décembre, après échange Romo)

Le vrai échange TCP a reçu ROMO_ONLINE/START/DEMANDE/ZONE_OK et effectué la dépose. Le blocage
suivant était un écart de l’ancienne référence DJI : translation 33,8 px et déformation 4,1 px.
Une nouvelle préparation a donc été capturée carré vide, bras immobiles, à 26 cm : profil local
`a0800855df3340ae98b61fd73ce01ad5`. L’ancien profil reste intact.

`registration_limits_px` dans le profil porte maintenant les marges. Les nouveaux profils fixes
préparés par le script utilisent translation stable ≤12 px (au lieu de 6), déformation ≤2,5 px
(au lieu de 1), variation inter-images ≤1,5 px (au lieu de 0,75). Les profils anciens sans ce champ
conservent leurs limites initiales. Les valeurs sont positives et finies, bornées respectivement
à 20/4/3 px. Les limites effectivement employées figurent dans `registration.limits_px` du résultat.
La translation est toujours mesurée sur le marqueur et compensée dans l’image de calcul ; aucune
coordonnée cible n’est substituée à une mesure. Cette évolution concerne le recalage, pas le masque
de forme ou les règles d’orientation. Le cadrage 1920 × 1080 utile est inchangé.

Essai réel après préparation : hexagone DJI reconnu 7/7, pose [21,21,12], variation 0,064 mm/0,549°,
translation résiduelle 0,71 px. Second lot : même pose, variation 0,112 mm/0,421°, translation
1,06 px. La Logitech refuse ce second essai pour objets multiples ; la sélection combinée valide
la DJI seule, sans envoi TCP. La précision absolue reste non certifiée. Le cycle réel après
redémarrage avec ce profil est encore à confirmer. Un refus de position affiche désormais le
motif DJI précis, au lieu du seul « position DJI non confirmée ».
