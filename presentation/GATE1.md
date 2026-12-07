# Gate 1 : site de présentation WALL·E (branche `feat/presentation`)

Statut : **à valider par Arnaud avant tout code du lot 1.** Rédigé le 7 décembre 2026.

## 1. Périmètre fermé

Tout ce qui n'est pas dans cette liste n'est pas fait dans cette branche (il va dans « Plus tard »).

**8 sections de l'accueil** (reprend les chapitres 00 à 07 du rapport, adaptés au vrai projet) :

| N° | Section | Contenu (vrai, tiré du dépôt) | Animation |
|---|---|---|---|
| 00 | Ouverture | Titre, robot qui apparaît dans le noir | A1 |
| 01 | Le besoin | Trier à la main est long ; pièces en vrac | texte |
| 02 | Voir | La caméra du dessus, les pièces détectées sur la vraie photo | A2 |
| 03 | Décider | Pièces conformes ou non (raisons), choix d'une pièce, case d'échange ou rejet | A3 |
| 04 | Le relais | SO-101 dépose, Romo reprend (replay au défilement, existe déjà) | replay |
| 05 | Ingénierie | SO-101 en vue éclatée avec nos pinces (embout V90) ; jumeau superposé à la photo | A4, A5 |
| 06 | Validation | Ce qui est testé, ce qui n'est pas mesuré (voir §3) | compteurs |
| 07 | La suite | L'équipe, lien vers Projet et Technique | texte |

Les pages **Projet**, **Technique** et **Équipe** restent. Elles reprennent le rouge et la règle de chapitres.

**5 animations** (liste fermée, validée par Arnaud : « 5 ça me va ») :
- **A1 Apparition** : le robot sort de l'obscurité, puis le titre.
- **A2 Mode perception** : sur la vraie photo du dessus, des cadres autour des pièces avec forme et verdict. Le verdict s'écrit en toutes lettres (« CONFORME » / « NON CONFORME »), pas seulement en couleur.
- **A3 Décision** : les pièces sont notées, une est choisie, puis la destination (échange ou rejet). Données prises sur la logique réelle de `docs/architecture/03-choisir-piece.md`.
- **A4 Vue éclatée du SO-101** avec la pince modulaire (embout V90). Pas de vue éclatée de Romo (son modèle est approximatif).
- **A5 Jumeau → photo** : la caméra 3D se place à la pose calibrée de la caméra du dessus (`calibration/twin/cameras.json`) et se superpose à `calibration/cameras/dessus.jpg`.

**Hors périmètre** : applications logistique / industrie, « demander une démo », SEO, cookies, analytics, CMS, Next.js, React Three Fiber, Lenis, thème clair, publication.

## 2. Technique

- Vite + Three.js (déjà là). Ajout de **GSAP + ScrollTrigger** pour piloter les chapitres et le temps du replay (plus de lecture de position à chaque défilement).
- 3D chargée seulement sur les pages qui l'utilisent (aujourd'hui le bloc de 590 Ko se charge partout).
- Deux familles de polices auto-hébergées au maximum (sans empattement + mono).
- Rouge `#ef2b2d` (4,8:1 sur noir), bouton `#d8232a` (5,0:1 avec texte blanc). Verdict toujours lisible sans couleur.
- `prefers-reduced-motion` : chaque animation a une version fixe.
- Performance : cible < 16 ms par image **mesurée sur le PC d'Arnaud** (`?perf=1`), qui est le seul à faire tourner le site. Pas de test sur d'autres machines.

## 3. Affirmations du site et sources

| Affirmation | Source dans le dépôt | Statut |
|---|---|---|
| 2 robots : SO-101 et Stäubli TX2 40 « Romo » | photos de la cellule (plaque « Stäubli TX2 40 ROMO ») | vérifié |
| 3 caméras : dessus, paysage, poste de contrôle | `calibration/cameras/` (dessus, paysage, pc) | vérifié |
| 4 formes reconnues par la couleur et la forme | `docs/architecture/02-voir-pieces.md` | vérifié |
| Boucle de commande à 30 Hz | `docs/architecture/00-carte.md` ligne 33 | vérifié |
| Aucun taux de réussite mesuré sur le bras | `docs/strategie.md` ligne 29 | vérifié |
| Mesure du 23/11 : 3 prises sur 17 approches | `docs/historique-idees.md` ligne 18 | vérifié, **non affiché** (décision d'Arnaud) |
| Jumeau numérique pour tester sans le bras | `docs/architecture/08-tester-sans-bras.md` | à relire avant d'écrire |
| Le geste de prise est appris (SmolVLA) | `docs/architecture/04-prendre.md`, ADR | à relire avant d'écrire |
| Un doute arrête, pas de coordonnée inventée | `docs/architecture/` | à relire avant d'écrire |
| Arrêt d'urgence physique | `DESIGN.md` | à relire avant d'écrire |
| Tests : 959 réussis | `pytest` du 7 décembre | vérifié, à remettre à jour avant livraison |

Interdit : « autonomie », « adaptation », taux de réussite, applications industrielles, tant qu'aucune mesure ne les prouve.

## 4. Lots

0. **Gate 1** (ce document) + `DESIGN.md` §13.3.
1. Fondations : GSAP + ScrollTrigger, 3D par page, mesure `?perf=1`.
2. A1 + A2 (apparition, perception sur la vraie photo).
3. A3 + A5 (décision, jumeau → photo calibré).
4. A4 (vue éclatée SO-101, pinces V90 alignées sur le bras).
5. Sections Ingénierie et Validation, puis QA du Notion (clavier, contraste, mouvement réduit, iPad).
6. Page Technique : 13 schémas dynamiques (§6).

## 5. Points ouverts

- **Embout monté : V90, 25 mm** (réponse d'Arnaud). Fichiers : `EmboutFixe_V90_25` et `EmboutMobile_V90_25` (STL déjà convertis).
- **Alignement des pinces** : se fait au lot 4, en posant les pièces sur le repère du lien de la pince du SO-101 puis en vérifiant par superposition avec la photo.
- **Romo** : les photos servent de référence de couleur et de proportions, pas de géométrie. Le modèle exact demande le STEP MyStäubli. Le bras reste donc approximatif, ce que la page dit.
- Décidé par Arnaud : section Validation **qualitative**, on n'affiche pas « 3 prises sur 17 ».

## 6. « Plus en détail » : la page Technique (les 13 parties A à M, gardées)

Le site **présente avant de vendre**. L'accueil donne l'essentiel ; un bouton **« Plus en détail »** (déjà là sous « Comment ça marche » et dans le menu Technique) mène à la page Technique, qui est l'exposé de l'examen : **les 13 parties A à M restent**, avec leur bloc « En clair ». Seule la partie B a aujourd'hui un schéma. Chaque partie reçoit **un schéma dynamique** (liste fermée, un par partie) :

| Partie | Schéma dynamique |
|---|---|
| A De quoi est faite la cellule | plan du dessus : tapis, SO-101, carré d'échange, Romo, caméras apparaissent un à un |
| B Modèle de caméra | existant : le rayon se trace de la caméra jusqu'au tapis |
| C Filtres classiques | image → masque → contour → forme et couleur, étape par étape |
| D Le traducteur | pixel → millimètres sur le tapis → angles du bras |
| E Démonstrations | enregistrer → nettoyer → couper en épisodes (ligne de temps) |
| F SmolVLA | démonstrations → affinage → modèle (flux) |
| G Boucle à 30 Hz | chronogramme : la boucle tourne, le modèle plus lent livre des paquets d'actions |
| H Fin de prise | approche → fermeture → le calcul décide que c'est fini |
| I Trajet enregistré | tracé du trajet puis rejeu |
| J Protocole TCP | échange de messages et machine à états |
| K L'humain garde la main | page de contrôle et arrêt |
| L Mesuré / non mesuré | liste qui sépare ce qui est testé de ce qui ne l'est pas, sans chiffre de réussite |
| M Travaux d'appui | carte des références |

**Comment les faire : en SVG animé avec GSAP, dans la page, pas avec Remotion.**
- Le site est en Vite + JavaScript : un schéma SVG se déclenche au défilement, se met en pause, respecte le mouvement réduit et reste net à toutes les tailles. Il pèse quelques Ko.
- Remotion produit des **vidéos** (React, rendu en MP4). Utile si tu veux un fichier vidéo à projeter ou à envoyer, mais plus lourd, non interactif, et il ajoute React au projet. Selon des sites tiers (non vérifié sur le site officiel de Remotion), il est gratuit pour un particulier ; ton Notion demande de vérifier la licence.
- Les deux se rejoignent : le même découpage image par image peut servir plus tard à exporter une vidéo. Décision à prendre au lot 6, pas avant.

**Garde-fou de périmètre :** chaque schéma = une boucle de 6 secondes au plus, faite avec un même composant, construit après les 5 animations de l'accueil. Les textes des 13 parties ne changent pas de sens.
