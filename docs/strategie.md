# Stratégie : la version simple

Pôle IA, état au 8 décembre 2026. Ce qu'on construit et pourquoi, sans jargon. Le « comment » est dans les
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

## Où on en est

- Le tri complet tourne dans un seul programme (`so101 auto`), avec une page de réglages en direct.
- Les séances réelles incluent désormais le serrage v4 et le comparatif DJI ; les taux ci-dessous
  concernent la mesure après dépose. Le journal conserve les prises ratées séparément.
- Le tri orchestré par Romo et l'angle lu sur tout le contour ne sont validés qu'en simulation.

## Les règles qui ne bougent pas

- On teste sans le bras d'abord ([08-tester-sans-bras](architecture/08-tester-sans-bras.md)). On change une seule chose à
  la fois sur le bras.
- Un doute arrête, il ne devine pas : pas de coordonnées inventées. Une mesure complète indépendante de l’autre caméra peut servir de secours explicite, sans cacher une panne technique.
- Le repère de Romo est le point rouge ([06-echanger-romo](architecture/06-echanger-romo.md)).

Après dépose Romo, un refus caméra entraîne une nouvelle mesure deux secondes plus tard, sans abandon ni nouvelle prise. Les mesures cessent après l’envoi ; le bras reste verrouillé pour laisser la zone à Romo.

Pour limiter les calculs, la vision de prise est suspendue pendant la mesure de dépose Romo. Un lot caméra déjà invalide s’arrête dès la première image qui le prouve ; une mesure valide conserve les sept images. Les refus détaillent les objets comptés, sans ajouter un affichage permanent.

Une pièce réservée perdue par la vision est recherchée pendant six secondes avant d’être signalée indisponible à Pierre, sans abandonner la session. Le bouton de remise à zéro des compteurs est indépendant du journal et des limites de tentatives.

Un opérateur peut valider une pièce refusée pour sa prochaine prise. L’image et le verdict initial sont gardés comme exemples ; les critères automatiques ne changent pas et aucun réentraînement ne se déclenche.

Les prises ratées et les déposes non confirmées par la caméra sont comptées séparément : un trajet terminé avec une mesure refusée est « à vérifier », pas un échec de prise.

Une démo locale (2 min, 5 min, continu) permet d’enchaîner le tri Auto habituel : conformes à leur case et non-conformes à la poubelle ni calcul de coordonnées après dépose. Romo doit être éteint ; la démo attend si la zone est pleine et termine la pièce en cours avant l’arrêt chronométré.

Les compteurs suivent les trajets terminés, pas la reconnaissance caméra après dépose. Le contrôle des coordonnées pour Pierre reste indépendant.

## DJI : gain observé et limite actuelle (7 décembre)

La DJI Osmo Action 6, à 26 cm, filme seulement le carré de Pierre. Elle est lue en USB Webcam
1920 × 1088 ; la nouvelle référence du 8 décembre utilise 1920 × 1080 pixels utiles en paysage
(ancienne référence portrait : 608 × 1080). Sa calibration est séparée : carré
100 × 100 mm et un marqueur, hauteur mesurée ; précision absolue non certifiée.

Le mode comparatif ne communique pas avec Pierre : position Logitech quand valide, angle DJI
quand valide, DJI seule si besoin, et Logitech complète si la DJI ne reconnaît pas la forme.
Un désaccord ou une panne technique n’est pas masqué. Depuis le 8 décembre, cette sélection est aussi branchée au mode normal sur les PC avec profil
DJI activé. La proposition et sa confirmation refont chacune leurs acquisitions, puis le dialogue
Romo existant envoie la pose si le bras et la zone sont sûrs. Sans profil activé, Logitech seule.

Deux séries réelles de dix déposes : première Logitech 6/10, DJI 8/10 ; deuxième Logitech 6/10,
DJI 9/10 et combinaison 10/10. C’est un gain de disponibilité après dépose, pas une preuve
que toutes les prises réussissent ou que toutes les coordonnées sont justes. La deuxième
série donne 0,1–2,2 mm d’accord entre caméras ; la règle et le rapporteur doivent encore servir
de référence indépendante.

La commande de mesure DJI seule, sans connecter les bras, et le profil exact sont dans
[le guide](guides/outils.md#dji-osmo-action-6-à-26-cm--essai-immobile-et-preuve-pia).
La référence vide et les guides de superposition permettent de retrouver son montage le lendemain.

Le 8 décembre, une nouvelle référence DJI à 26 cm a été prise au cadrage paysage : 1920 × 1080 pixels utiles. Un triangle immobile est reconnu sur 7/7 images ; le cycle réel avec Pierre reste à tester après cette intégration.

Le lancement normal par le menu vérifie maintenant les trois vues du modèle puis la DJI activée comme quatrième vue de contrôle. L’opérateur valide la DJI avec Entrée ; une annulation ou une erreur empêche le démarrage. Sa référence reste dédiée et elle ne devient pas une entrée supplémentaire de SmolVLA.

Une erreur de paquet vidéo DJI isolée est désormais récupérable : seules des images valides
sont affichées ou mesurées. Le guide recommence son lot après cette erreur ; une panne
persistante reste signalée et empêche la validation.

Sur demande des opérateurs, le placement DJI au démarrage est confirmé manuellement par Entrée, même si les indicateurs du guide ne sont pas verts. La mesure envoyée à Pierre reste soumise à ses contrôles existants.

Après un refus réel à 33,8 px, la DJI a été préparée à nouveau à sa position actuelle (profil `a0800855df3340ae98b61fd73ce01ad5`). Les marges de recalage sont assouplies à 12 px de translation stable, 2,5 px de déformation et 1,5 px de variation. Deux lots hexagone passent, la sélection peut utiliser la DJI seule. Le redémarrage du cycle réel avec Pierre reste à tester.

Le tri des non-conformes peut continuer pendant la prise de Pierre, sur option locale explicite et
après confirmation des trajets séparés des deux bras. Il commence après l’accord `ZONE_OK`, jamais
pendant la mesure ni dans le carré d’échange. Les deux verdicts de conformité sont corrigeables sur
la page, pour la prochaine prise seulement. La mesure DJI est accélérée en limitant les calculs aux
pixels utiles ; les durées réelles sont affichées, les contrôles géométriques restent identiques.

Le premier verdict d’une pièce reste fixé pendant son suivi ; l’opérateur peut le modifier dans les
deux sens. Sa position reste actualisée. Pour envoyer plus vite à Pierre, une mesure Logitech complète
sur sept images est prioritaire ; la DJI sert de secours si elle échoue. En automatique, un seul lot
stable suffit, envoyé immédiatement sous contrôle de repos, de zone et de session. Le mode manuel
conserve sa seconde mesure. Si les deux caméras refusent la pose, le motif précis reste affiché.

Pour le triangle mesuré après dépose, le choix est simplifié : corriger la perspective, tracer les
médianes dans le plan du dessus de pièce, puis viser le sommet le plus éloigné de leur intersection.
Le journal affiche les trois distances en mm et une photo montre les médianes et la flèche. Les
anciens scores pondérés sont retirés. Une ambiguïté reste refusée et cinq images doivent s’accorder
sur l’angle. Le repère envoyé à Pierre ne reçoit aucun décalage arbitraire.
