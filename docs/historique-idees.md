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
| 23/11 | Posture du bras au moment de prendre (Andrej) | épaule à plus de 15° de la cible dans 15 approches sur 23 ; coude à environ 21° au-delà de 280 mm. *Rectifié le 25/11 : mesuré plus tard dans l'approche ; à la première fermeture de la pince, l'écart est de 0 à 8° (une approche à 14°)* |
| 25/11 | Position de la pince quand le modèle commence à fermer (Andrej, 23 approches du 23/11, cinématique du jumeau recalé contre la pièce vue d'en haut) | écart horizontal médian 7,7 mm ; moins de 10 mm dans 16 approches sur 23, pour 3 prises. Moins de 200 mm : 9,4 mm (2/4 sous 10 mm, 0 prise) ; 200-250 : 7,7 mm (4/7, 2 prises) ; plus de 250 : 7,5 mm (10/12, 1 prise). Le modèle ferme mollement (ordres de 9 à 16 %) et plusieurs fois (2 à 11 fermetures) |
| 23/11 | Détection des pièces, comparée à Gemini | 1,7 px d'écart sur un cercle |
| 25/11 | Constat d'Arnaud | « le modèle ressemble à un lancer de dé » (le 40 % cité est une image, pas une mesure) |

## Pistes

| Date | Idée | Origine | Statut | Résultat / raison |
|---|---|---|---|---|
| 03/12 | **Angle de l'hexagone et de l'étoile lu sur tout le contour** (les 6 ou 5 bosses de la distance au centre), angle sur 5 images sur 7 au lieu de 7 | Andrej, relu par Werner | adoptée (`83dc575`) | enregistrements du 23/11 : mesure acceptée pour 33 hexagones sur 34 (avant 1) et 47 étoiles sur 47 (avant 3) ; simulation complète avec le faux Romo : jamais une mauvaise pose envoyée, triangle refusé ~1 fois sur 10. Précision réelle non mesurée (essai sur gabarit à faire) |
| 02/12 | **Firm grip pour les doigts imprimés** (plats larges + patin, V de 90° sur la mâchoire fixe, deux tailles) : fermeture lente réglable, « pièce tenue » mesurée par forme et par paire de doigts | Arnaud, Andrej, Werner | codé, branche `andrej/pince-v4`, jamais essayé sur le bras | non mesuré ; les plages restent à relever sur le PC de Tim |
| 30/11 | En attendant une demande de Romo, notre bras range les pièces non conformes (précise l'idée « jeter après un temps X » : pas de délai, et seulement les non conformes) | Arnaud | codée le 03/12 (`5a3369f`), jamais essayée avec les deux robots | après `START`, notre bras trie les non-conformes ; une demande attend la fin de la pièce en cours ; il ne bouge pas pendant que Romo a la zone ([06-echanger-romo](architecture/06-echanger-romo.md)). Collision non vérifiée sur le bras |
| 30/11 | Hexagone : l'angle se réfère à un côté plat, pas à un sommet (côté plat à droite = 0) | Arnaud | codée le 02/12 (`605fed5`) | la caméra mesure un sommet puis ajoute 30° ; depuis le 03/12, l'angle est lu sur tout le contour (ligne du 03/12) |
| 25/11 | **Une seule fermeture de pince par essai, retrait vertical, vérification de la prise par la caméra, journal de chaque essai** (ADR-002) | Werner, constat d'Arnaud : le bras réessaie sur place et pousse les pièces | en cours, branche `werner/adr-002-prise-securisee` | codé et testé sans le bras ; non mesuré sur le bras |
| 25/11 | **Gain P 48 sur l'épaule et le coude** (au lieu de 16), en option « Stiff arm » | dépôt so101-leap-teleop (`visuals.py`) | en cours, même branche | non mesuré ; le modèle a appris à 16 : comparer sur 20 pièces |
| 25/11 | **v4 : SmolVLA approche, le calcul géométrique finit les derniers centimètres** (réglage « Finish grasp », *firm grip* par défaut depuis `b18324c` (25/11) : *firm grip* = bras tenu et serrage franc ; *geometry* = posture du traducteur v3 au-delà de 200 mm, puis serrage) | Werner et Andrej | testée dans le jumeau, branche `andrej/twin-reach` ; jamais sur le bras | Erreur de pince sur le vrai bras (mesurée pour le modèle seul, estimée pour la géométrie avec l'erreur v3 hors échantillon) : 200-250 mm 7,7 → 6,3 mm, plus de 250 mm 7,5 → 6,3 mm ; sous 200 mm le v3 est moins précis que le modèle (11,4 contre 9,4 mm), donc serrage seul. Prises dans le jumeau (23 approches réelles rejouées, tolérance 10 mm) : modèle seul 14/23, serrage 11/23, géométrie 15/23, contre 3/23 sur le vrai bras : le jumeau ne sait pas juger le serrage (pas de contact ni de glissement), seulement la position. Conclusion : l'erreur du v3 n'est pas trop grande pour la pince, mais à peine meilleure que celle du modèle ; le gain attendu est dans le serrage, à mesurer sur le bras (`scripts/v4_twin.py`) |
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
