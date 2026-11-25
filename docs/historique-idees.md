# Historique des idées

Toutes les pistes proposées pour la cellule de tri, essayées ou non, avec leur résultat. Ce fichier est la mémoire du
projet : on n'y efface rien. Une idée écartée reste, avec la raison, pour ne pas la reproposer sans élément nouveau.

**Comment l'utiliser :**
- une ligne par idée, la plus récente en haut de sa section ;
- le statut est l'un de : *proposée*, *en cours*, *testée*, *adoptée*, *écartée*, *en réserve* ;
- « Résultat » donne un chiffre mesuré et sa source (session, enregistrement), ou « non mesuré ».

Les décisions d'architecture détaillées sont dans [docs/adr/](adr/).

## Mesures de référence

| Date | Ce qui a été mesuré | Résultat |
|---|---|---|
| 17/11 | Prises réussies sur le vrai bras, par distance à la base | moins de 200 mm : 1/1 ; 200 à 250 mm : 1/3 ; plus de 250 mm : 0/5 ; total 2/9 |
| 23/11, 14 h 18 | Session v2, 17 approches | 3/17 (18 %). Hexagone 3/6 ; triangle, étoile et cercle 0/11 |
| 23/11 | Posture du bras au moment de prendre (Andrej) | épaule à plus de 15° de la cible dans 15 approches sur 23 ; coude à environ 21° au-delà de 280 mm |
| 23/11 | Détection des pièces, comparée à Gemini | 1,7 px d'écart sur un cercle |
| 25/11 | Constat d'Arnaud | « le modèle ressemble à un lancer de dé » (le 40 % cité est une image, pas une mesure) |

## Pistes

| Date | Idée | Origine | Statut | Résultat / raison |
|---|---|---|---|---|
| 25/11 | **Une seule fermeture de pince par essai, retrait vertical, vérification de la prise par la caméra, journal de chaque essai** (ADR-002) | Werner, constat d'Arnaud : le bras réessaie sur place et pousse les pièces | en cours, branche `werner/adr-002-prise-securisee` | codé et testé sans le bras ; non mesuré sur le bras |
| 25/11 | **Gain P 48 sur l'épaule et le coude** (au lieu de 16), en option « Stiff arm » | dépôt so101-leap-teleop (`visuals.py`) | en cours, même branche | non mesuré ; le modèle a appris à 16 : comparer sur 20 pièces |
| 25/11 | **v4 : SmolVLA approche, le calcul géométrique finit les derniers centimètres** | Werner et Andrej | proposée, Andrej après l'ADR-002 | d'abord dans le jumeau |
| 25/11 | Choisir le meilleur de plusieurs mouvements proposés par le modèle (RoboMonkey, V-GPS) | recherche, Werner et Andrej | proposée, après la v4 | à mesurer avec le journal des essais |
| 25/11 | Correction apprise par renforcement, SmolVLA gelé (DSRL, ResiP) | Andrej | en réserve | demande un jumeau mesuré fidèle |
| 25/11 | Mesurer la fidélité du jumeau (rejouer un enregistrement réel, écart de la pince en mm) | Werner | proposée | inquiétude d'Arnaud : le jumeau est-il fidèle à 80 % ? |
| 25/11 | Reprendre le jumeau du dépôt so101-leap-teleop | Arnaud | écartée | ce n'est qu'un miroir d'affichage, sans moteurs, poids, pince ni pièces ; même modèle 3D que le nôtre |
| 25/11 | Zone d'alimentation 2×2 au lieu de 3×3 | Arnaud | en réserve | seulement si les adaptations ne suffisent pas ; rien de codé |
| 25/11 | HIL-SERL (apprentissage sur le vrai bras, corrigé à la manette) | Andrej | écartée pour l'instant | c'est un nouvel entraînement |
| 25/11 | Complément d'entraînement court sur les zones ratées | Werner | écartée pour l'instant | réentraînement, pas souhaité |
| 25/11 | Le modèle manquerait d'exemples loin de la base | Werner | écartée | corrigé par Arnaud : autant d'exemples loin que près (non revérifié sur Hugging Face) |
| 23-25/11 | « Gros superviseur » IA entre les caméras et SmolVLA | ChatGPT, via Arnaud | écartée | 4 à 17 s par réponse pour un bras commandé toutes les 33 ms ; utile seulement pour vérifier après coup |
| 23-25/11 | StereoVLA | ChatGPT, via Arnaud | écartée | nouveau modèle, nouvelles données, des semaines |
| 23-25/11 | Sur le PC de Tim, le bras part déposer sans pièce : pince fermée lue au-dessus de 5 % prise pour une pièce tenue | Werner et Andrej | testée, cause non confirmée | calibrations identiques chez Tim ; seuils de pince désormais relatifs (ADR-002) |
| 23/11 | Comparateur Gemini Robotics ER (détection des pièces) | Tim | adoptée, outil de contrôle | ne pilote rien ; 0,01 $ par appel ; bouton Annuler ajouté |
| 23/11 | Lancement de la cellule sans tests des moteurs ni règle des 30 minutes | Arnaud | adoptée | tests déplacés dans Plus → 4 |
| 23/11 | Réglages du 16/11 (5 essais, 30 s, tolérance 0,2) | Arnaud | adoptée | effet non mesuré séparément |
| 23/11 | Tout recaler au 8 novembre | Arnaud | écartée | aucun jeu de données ni code du 8/11 |
| 23/11 | Caméra `paysage` remise à sa place de référence | Werner | proposée | elle a bougé entre le 19/10 et le 9/11 ; effet non mesuré |
| 23/11 | Bruit du modèle à 1 au lieu de 0,55 | Andrej | proposée | jamais lancé : casse la comparaison à réglages égaux |
| 20/11 | Traducteur v3 (calcul géométrique sur tout le tapis) | Andrej, ADR-001 | en réserve, branche `andrej/twin-reach` | médiane 6,8 à 8,4 mm ; v2 meilleur dans sa zone (5,0 mm) ; jamais essayé sur le bras |
| 20/11 | Corriger l'affaissement du bras sous son poids | Andrej, ADR-001 | écartée | petit gain, coefficients peu plausibles |
