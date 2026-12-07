# Stratégie : la version simple

Pôle IA, état au 4 décembre 2026. Ce qu'on construit et pourquoi, sans jargon. Le « comment » est dans les
[schémas par processus](architecture/00-carte.md). Le détail et les mesures sont dans [rapport-technique.md](rapport-technique.md).
L'ancienne version longue, celle d'octobre, est [archivée](archive/strategie-2026-10.md).

## L'idée : chaque brique fait ce qu'elle sait faire

- **La vision décide QUOI** : quelle pièce, où elle est, si elle est conforme. Ce sont des filtres OpenCV classiques sur
  la caméra du dessus, sans réseau de neurones de détection.
- **Le modèle appris décide COMMENT saisir** : SmolVLA, affiné par imitation sur nos démonstrations. C'est la partie
  « imitation » demandée par l'énoncé.
- **Le traducteur fait le lien** : il transforme « la pièce est ici sur le tapis » en angles du bras (la posture cible),
  que le modèle reçoit en plus des images.
- **La fin de la prise et la dépose sont calculées** : dès que le modèle commence à fermer, la pince serre franchement
  (v4). Dès que la pièce est tenue, un trajet enregistré l'emporte, toujours le même, donc précis.
- **Romo orchestre l'échange** : il demande une forme, notre bras la pose, la caméra mesure où elle est et l'envoie
  automatiquement après stabilisation et deux mesures fraîches cohérentes. Un seul robot dans la zone à la fois.

## Pourquoi cette découpe

Le modèle ne sait pas, seul, où sont nos pièces : il imite des gestes. Lui donner la posture cible et effacer les
autres pièces des images lui retire le plus dur. Le reste (quoi prendre, où poser, quoi dire à Romo) est du calcul
vérifiable, qu'on peut tester sans le bras.

## Où on en est (04/12)

- Le tri complet tourne dans un seul programme (`so101 auto`), avec une page de réglages en direct.
- **Rien n'est encore mesuré en taux de réussite sur le bras.** Le 23/11 : 3 prises sur 17 approches. La piste en cours
  est le serrage v4, réglé par défaut mais jamais essayé en séance.
- Le tri orchestré par Romo et l'angle lu sur tout le contour ne sont validés qu'en simulation.

## Les règles qui ne bougent pas

- On teste sans le bras d'abord ([08-tester-sans-bras](architecture/08-tester-sans-bras.md)). On change une seule chose à
  la fois sur le bras.
- Un doute arrête, il ne devine pas : pas de coordonnées inventées. En production, pas de mesure de secours ; le comparatif sans TCP peut sélectionner une mesure complète indépendante de l’autre caméra.
- Le repère de Romo est le point rouge ([06-echanger-romo](architecture/06-echanger-romo.md)).

Après dépose Romo, un refus caméra entraîne une nouvelle mesure deux secondes plus tard, sans abandon ni nouvelle prise. Les mesures cessent après l’envoi ; le bras reste verrouillé pour laisser la zone à Romo.

Pour limiter les calculs, la vision de prise est suspendue pendant la mesure de dépose Romo. Un lot caméra déjà invalide s’arrête dès la première image qui le prouve ; une mesure valide conserve les sept images. Les refus détaillent les objets comptés, sans ajouter un affichage permanent.

Une pièce réservée perdue par la vision est recherchée pendant six secondes avant d’être signalée indisponible à Pierre, sans abandonner la session. Le bouton de remise à zéro des compteurs est indépendant du journal et des limites de tentatives.

Un opérateur peut valider une pièce refusée pour sa prochaine prise. L’image et le verdict initial sont gardés comme exemples ; les critères automatiques ne changent pas et aucun réentraînement ne se déclenche.

Les prises ratées et les déposes non confirmées par la caméra sont comptées séparément : un trajet terminé avec une mesure refusée est « à vérifier », pas un échec de prise.

Une démo locale (2 min, 5 min, continu) permet d’enchaîner le tri Auto habituel : conformes à leur case et non-conformes à la poubelle ni calcul de coordonnées après dépose. Romo doit être éteint ; la démo attend si la zone est pleine et termine la pièce en cours avant l’arrêt chronométré.

Les compteurs suivent les trajets terminés, pas la reconnaissance caméra après dépose. Le contrôle des coordonnées pour Pierre reste indépendant.

Le test DJI est un comparatif local explicite après dépose, sans Pierre : deux caméras observent la même pièce
au repos puis le bras attend. On mesure le taux de reconnaissance, le taux de mesures complètes et l’accord
X/Y/angle, sans éliminer les refus. La DJI ne remplace pas encore la caméra actuelle : les premiers essais
portrait reconnaissent mal le triangle. Un accord entre caméras devra être recoupé avec des positions connues.

Le comparatif attend le repos mesuré avant de juger les caméras : une acquisition non lancée est distinguée d’une vraie mesure refusée.

À 26 cm, si la DJI ne voit qu’un marqueur, le comparatif peut utiliser le carré de dépôt mesuré
100 × 100 mm et ce marqueur. La caméra doit rester fixe ; tout changement visible du repère fait
refuser la mesure. La vue rapprochée améliore le nombre de pixels, et le découpage couleur est remplacé par une mesure géométrique de la face supérieure dans le comparatif DJI. Trois poses du triangle et un nouveau lot direct passent ; précision absolue et gain global à confirmer.

Les X/Y stables sont comparés même lorsque la pointe du triangle manque sur la caméra actuelle ; un angle absent reste absent et ne produit aucun envoi à Pierre.

Le contrôle du marqueur DJI utilise un déplacement médian borné et un contrôle de déformation, pour ne pas refuser un lot sur un seul coin à 3,003 px. La calibration reste figée ; aucune correction automatique n’est déduite d’une seule paire de coordonnées.

Le premier essai des quatre formes donne 3/4 mesures DJI contre 1/4 avec la caméra actuelle. Après correction du cercle et du contrôle des reflets, les quatre lots enregistrés passent ; ce rejeu doit être confirmé en direct. Les écarts XY restent de 2 à 4 mm sur trois paires : pas de compensation automatique sans positions connues.

Le comparatif peut maintenant proposer X/Y de la caméra actuelle et angle DJI, avec repli DJI,
sans moyenne ni envoi à Pierre. Les petites translations stables de l’image sont compensées par
le marqueur, pas par l’écart entre les deux mesures. La référence DJI et son guide sont sauvegardés
pour la remettre en place avant la séance suivante. Le rejeu des huit lots passe ; une série neuve
de dix déposes et des positions mesurées doivent encore confirmer fiabilité et exactitude.

Comparatif DJI : une mesure complète Logitech sert de secours si la reconnaissance DJI refuse la forme. Un défaut de calibration ou des objets multiples ne sont pas masqués. La série réelle du 7 décembre donne Logitech 6/10, DJI 8/10 ; au moins une caméra fournit une mesure complète sur chacun des dix essais, ce qui ne valide pas la précision absolue.
