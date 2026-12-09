# Changelog

Toutes les évolutions notables du projet, les plus récentes en haut. À compléter à chaque changement du
programme, des commandes ou de la méthode (voir [AGENTS.md](AGENTS.md)). « Hors dépôt » liste ce qui s'est
passé ailleurs que dans le code : enregistrements, Hugging Face, entraînements.

## 2026-12-09

### Modifié
- Nettoyage du code mort (demande d’Arnaud) : retrait de `link/star_tracking.py`, de `CameraSource`, `ArmRunner` et `rollout_arguments` (`auto/real.py` ne garde que ses constantes), de `run_ia_auto`, `case_centre`, `camera_blocks`, `augmented_state`, `fixed_camera` et `Piece.size_ratio`. Aucun n’était appelé par `so101` ni par les scripts, seulement par leurs tests, retirés avec eux ; les contrôles de `fixed_camera` passent désormais par `fixed_batch_camera`, le chemin réellement utilisé. Comportement du programme inchangé ; 1175 tests verts, sans bras.
- Site de présentation (`presentation/`) copié depuis `feat/presentation` sur `main`, seul : le code expérimental de `dev` (Romo deux caméras, zéro de Pierre) n’est pas amené sur `main`. `so101` ne dépend pas du site.

## 2026-12-08

### Hors dépôt
- Dernier cours avant examen : les dix commits locaux sont poussés sur `origin/dev`, jusqu’à `2f3920a`. Sauvegarde complète locale séparée dans `C:\HELMo\BLOC_3\B3Q1\sauvegardes_robotique\avant-examen-20261208-132930` : 143 505 fichiers, 18,918 Gio, environnement, calibrations, réglages, données, outputs et caches modèles disponibles. Fichiers vérifiés par SHA256, Git et bundle valides ; seuls deux suivis distants Git ont changé après push. Empreintes et restauration documentées dans `docs/guides/outils.md`. Aucun backup volumineux envoyé dans le cloud.


### Corrigé
- À la demande de l’opérateur après essai réel dégradé, annulation de la méthode des médianes (dafae45) : retour au calcul des scores des trois pointes et au rendu d’e83846c. Autres corrections conservées ; aucune calibration ni donnée de caméra modifiée.

### Modifié
- Pointe du triangle choisie par médianes dans le plan réel à Z=13,5 mm : sommet le plus éloigné du barycentre, distances en mm et médianes visibles sur la photo. Coûts/softmax précédents retirés ; ambiguïté contrôlée par écart des rayons. Rendu corrigé : centre et milieux rétroprojetés, pas de moyenne des pixels sous perspective. Quatre lots DJI rejoués, mêmes angles ; essai réel restant à faire.

### Ajouté
- Scores géométriques des trois pointes du triangle (côtés, symétrie, rayons au centre), diagnostics par image et photo numérotée avec flèche dans les lots de mesure Romo. Scores relatifs non probabilistes ; ambiguïté et stabilité du lot restent contrôlées. Rejeu de cinq poses, sans moteurs/TCP : quatre angles DJI inchangés, natif −66 → −67° par centrage ajusté. Essai réel restant à faire.

### Corrigé
- Verdict de conformité fixé à la première détection, corrigeable manuellement tant que la pièce est suivie ; positions fraîches conservées, suivi terminé après succès ou trois observations absentes.
- Envoi Romo rapide : lot Logitech complet prioritaire, sinon secours DJI ; en automatique, envoi immédiat du lot stable sans seconde acquisition, avec âge maximal 1 s et contrôles repos/zone/session/demande/unicité. Confirmation manuelle inchangée. Rejeu du blocage réel : [18,10,39], calcul 0,413 s hors acquisition, cycle réel restant à confirmer.

### Ajouté
- Correction de conformité dans les deux sens, limitée à une prise avec photo et verdicts conservés ; tri parallèle des non-conformes pendant ROMO_EN_ZONE sur option locale et après confirmation des trajets séparés par Pierre/Tim.

### Modifié
- Métrologie DJI : calcul sur le carré utile sans redimensionnement, worker vidéo léger, sept images consécutives après chauffe, attente du repos sondée à 0,1 s ; deux lots frais et seuils géométriques conservés. Durées par caméra et fin de dépose → envoi journalisées. Rejeu six lots : 3,46–4,04 s → 0,61–0,73 s de calcul avec mêmes poses/refus.

### Hors dépôt
- Enregistrement brut 20261208-101835 envoyé et vérifié sur le dataset privé Wall-E-Romo/sessions-auto-2026-12-08 (14 791 fichiers, archive 1,03 Go). Format natif WALL-ERecorder, non converti en LeRobotDataset.

### Modifié
- Marges de recalage DJI par profil : nouveaux profils à 12 px de translation stable, 2,5 px de déformation et 1,5 px de variation, avec validation des bornes et journal des limites ; anciens profils sans paramètres inchangés. Motif DJI explicite dans le refus combiné.

### Hors dépôt
- Après une dérive de 33,8 px, nouvelle préparation vide à 26 cm, profil `a0800855df3340ae98b61fd73ce01ad5` activé localement. Deux lots hexagone [21,21,12] passent, dont une sélection DJI seule face au refus Logitech ; aucun envoi TCP pendant les tests, cycle réel restant à relancer.

### Modifié
- Démarrage DJI : Entrée confirme le placement choisi par l’opérateur même sans statut vert, à sa demande. Les métriques restent indicatives dans le guide ; contrôles de la mesure de production et gestion des erreurs caméra inchangés.

### Corrigé
- DJI : un paquet vidéo invalide isolé ne coupe plus le guide ni la capture ; décodage par paquet, tampon du guide remis à zéro, sept nouvelles images exigées. Corruption persistante et erreur matérielle restent refusées, délai de capture inchangé. Correction testée sur paquets simulés, reprise matérielle restant à confirmer.

### Ajouté
- Quatrième caméra de contrôle au lancement du menu : DJI du profil de production après les trois vues du modèle, validation explicite par Entrée avec repère/guides conformes, Q/erreur/fermeture bloquant le lancement. Flux libéré avant la photo vide et le mode automatique ; références séparées et entrées SmolVLA inchangées.

### Ajouté
- Mode normal Romo : mesure DJI/Logitech sur profil local explicite, acquisitions indépendantes et nouveaux lots à la proposition puis confirmation ; sources et refus conservés sans changer les contrôles de zone ou le protocole.

### Hors dépôt
- Nouvelle référence DJI 26 cm paysage, profil `176edf3b175247689a8d4ecba25fbb1b` : 1920 × 1088 reçus, 1920 × 1080 utiles, carré 100 × 100 mm, résidu 0,984 px. Triangle immobile reconnu 7/7, pose [72,71,−37] ; profil local activé, cycle réel avec Pierre restant à tester. Ancien profil conservé.

## 2026-12-07

- Corrigé : secours Logitech complet en comparatif lorsque la DJI refuse la reconnaissance, sans masquer les défauts de calibration ni les objets multiples. Coordonnées candidates explicitement non envoyées ; coordonnées réelles journalisées après écriture TCP, avec unités et origine. — comparatif DJI

### Ajouté
- Diagnostic DJI seul `dji_compare.py measure CONFIG --shape ...` : aucun moteur/TCP, sept captures, profil et SHA-256, dimensions réellement lues, mesure/refus persistés. Guide PIA 26 cm (1920 × 1088 transport, 608 × 1080 utile), repère et sources exacts ; preuves locales hors Git. Deuxième série réelle : Logitech 6/10, DJI 9/10, combinaison 10/10 après dépose, sans certification de précision absolue.
- Refus DJI sans réponse explicite après 15 s ; production Romo toujours sur Logitech, aucune intégration TCP DJI revendiquée.
- Référence DJI de remise en place et guide caméra seul `dji_compare.py align CONFIG` : photo calibrée, contours superposés, écarts et contrôle strict, sans moteurs. Proposition combinée de test : X/Y natifs quand valides, angle DJI et repli explicite, sans moyenne ni envoi à Pierre.

### Corrigé
- Petites translations DJI compensées explicitement sur le marqueur, avec bornes de déplacement/déformation/stabilité et captures originales conservées. Le ruban masqué après dépôt ne bloque plus la mesure ; extraction du vert robuste à la grille. Rejeu des huit lots : 8/8 DJI, cinq écarts XY entre 0,47 et 2,45 mm ; série neuve de dix cas et précision absolue restant à confirmer.


### Corrigé
- Cercle DJI : reconnaissance ronde robuste aux points saillants et à une légère projection elliptique, sans changer le centre métrique ; distinction hexagone conservée. Contrôle du ruban agrégé sur sept images, tous les marqueurs toujours contrôlés. Rejeu des quatre formes : 4/4 DJI après correction contre 3/4 avant ; dessus 1/4. Trois écarts XY 2,18 à 4,21 mm, précision absolue et nouvelle acquisition encore à vérifier.


### Corrigé
- Garde DJI : un pire coin à 3,003–3,045 px ne bloque plus un marqueur cohérent dont la médiane reste sous 3 px ; plafond individuel 5 px et déformation 1,5 px. Rejeu du cycle : DJI et dessus mesurent, écart réel 3,36 mm / 3° ; pas de compensation ni de recalage automatique. Tests de déplacement cohérent conservés, nouveau cycle réel à retester.


### Corrigé
- Mesure DJI fixe : reconnaissance par géométrie de la face supérieure, sans transformer la face orange et les flancs rouges d’un triangle en plusieurs objets. Ajustement des côtés/pointe et comparaison X/Y conservée si l’angle natif manque ; garde du ruban robuste aux variations d’un coin, contrôle ArUco conservé. Trois lots réels rejoués et un nouveau lot direct passent ; exactitude absolue et cycle automatique restant à vérifier. Commande `dji_compare.py replay` pour reproduire le diagnostic hors matériel.


### Ajouté
- Variante DJI fixe `--fixed-square` : carré mesuré 100 × 100 mm + un ArUco, à 26 cm. Ajustement des lignes du ruban, calibration perspective séparée et refus si le cadrage change. Référence vide dédiée et tests géométriques ; les images réelles passent le contrôle du repère mais la détection du triangle reste découpée et refusée. Aucun gain global ou envoi à Pierre validé.


### Corrigé
- Synchronisation après dépose : le comparatif attend le prochain état de repos mesuré et 1 s stable, pendant 5 s au plus. Un repos non confirmé devient « non acquis » et ne compte plus comme échec des deux caméras. Régression reproduite et corrigée sans matériel ; cycle réel à retester.


### Hors dépôt
- Branchement DJI sur le PC de Tim : indice 2 désormais OsmoAction6, caméra PC réidentifiée à 3 (dessus 1, paysage 0). Correspondance confirmée aux trois références et flux 640 × 360 ; configuration locale corrigée, sans toucher aux références ni au bras. Le cycle robot reste à relancer par les opérateurs.


### Ajouté
- Mode explicite `so101 auto --compare-dji CONFIG` : prise/dépose normale puis deux mesures indépendantes au repos, sans lien TCP ni envoi à Pierre, et pause. Référence/calibration DJI séparées à hauteur mesurée ; images, refus, bilan et écarts X/Y/angle conservés hors Git. Préparation et bilan via `scripts/dji_compare.py`. Validation logicielle et caméra seule ; cycle robot non essayé. Premier triangle DJI refusé par le vrai détecteur, malgré le repérage rouge stable : amélioration non démontrée.

## 2026-12-07 — corrections cellule

### Corrigé
- Démo : tri Auto continu avec cases de forme habituelles et non-conformes à la poubelle, sans forcer la conformité. Compteurs de trajets terminés indépendants des mesures caméra, sans double comptage Romo. Bouton « Valider conforme » visible dans la file étroite. Validation logicielle uniquement, essai matériel restant à faire.

## 2026-12-07 (site de présentation)

- **Identité du site (lot 9)** : accueil refait autour des deux mains de La Création d'Adam (Michel-Ange, domaine public) dessinées en points, robot gris et humain chair, avec un point rouge entre les doigts ; logo et favicon propres ; barre de navigation, boutons et cadres en traits fins façon HUD ; la scène 3D passe en deuxième écran ; portraits tramés en points. Sans halos ni verre. Voir DESIGN.md §13.10.
- **Refonte `feat/presentation` (lots 1 à 6)** : replay piloté par GSAP ScrollTrigger (plus de lecture de mise en page à chaque défilement) ; apparition du hero (A1) ; mode caméra sur la vraie photo (A2) ; schéma de décision animé (A3) ; modèle de caméra calibré superposé à l'image réelle avec curseur (A5, repères tombent à quelques pixels) ; vue éclatée de la pince V90 25 mm (A4, `tools/make-pince.mjs`, pièces montrées seules : placement sur le bras non fait faute de repère commun) ; sections Validation (qualitative, rien d'inventé) et « Plus en détail » ; 13 schémas animés (A à M) sur `technique.html` via un seul moteur `diagram.js` et `tools/make-diagrams.py` (boucle ≤ 6 s, test automatique). Tests : 76.

- **Site en rouge + vraie cellule** : palette orange/violet remplacée par un accent rouge, scène 3D aux couleurs réelles (Romo jaune-orangé, SO-101 blanc), nouvelle section « La vraie cellule » avec la photo annotée de la table (6 repères survolables) et deux autres vues. Le bras est confirmé TX2 40 par la photo (« Stäubli TX2 40 ROMO ») ; son maillage reste une approximation TX2-60.

- **Performance du replay + vrai Stäubli** : modèle SO-101 allégé (375 → 230 Ko, 87 k → 54 k triangles), pixel ratio plafonné à 1,5, qualité adaptative (ombres coupées après 8 images lentes), replay construit seulement à l'approche, plus de flou en direct sur les canvas. Mesure : rendu médian 2,8 ms, p95 4,2 ms (`?perf=1`). Romo : le TX2-40 n'a aucun modèle libre ; le site utilise les maillages TX2-60/TX60 de ROS-Industrial (Apache-2.0) mis à l'échelle 515/670 avec les limites d'axes du TX2-40 (`tools/make-romo.mjs`, `public/romo.glb`, **approximation** notée dans `public/romo-NOTICE.txt`). Solveur d'IK commun aux deux bras : `chain-ik.js`. Tests : 73.

- **Refonte « WOW » du site** : palette orange (Tim) + violet (Arnaud, couleurs d'onyl.be), polices Inter / Inter Tight locales, textes plus humains, animations (titre en dégradé, apparitions au défilement, lueur des cartes, compteurs, bandeau, barre de progression). **Replay au défilement** (accueil et technique) : un cycle complet joué par le scroll, ralenti ×0,33 sur la prise, plans de caméra (zoom sur la pince, suivi, Romo) — `src/scene/director.js`, pur et testé. Page Équipe avec les portraits d'Arnaud et de Tim (`public/team/`, réduits), violet / orange. Page technique : bloc « En clair » par partie + schéma animé du rayon caméra → plan de la pièce. **Correctif trajet SO-101** : la pièce portée traversait le robot ; le trajet contourne désormais la base en arc (aller et retour) et la poubelle est déplacée dans la plage de rotation réelle du bras. Tests : 68.

- **Vrai SO-101 en 3D** : `presentation/tools/make-so101.mjs` convertit l'URDF + STL de SO-ARM100 (Apache-2.0, licence jointe) en `public/so101.glb` (≈ 375 Ko, maillages simplifiés, un nœud par articulation) et en table d'articulations `src/scene/so101-chain.js`. Le bras suit sa vraie chaîne (cinématique inverse numérique, outil vers le bas, limites respectées). Si le fichier manque, le bras simplifié reste. Pince **standard** : les pinces agrandies ne sont pas modélisées (fichiers à fournir). Romo (Stäubli) reste simplifié. Poses de repos et hauteurs de survol du SO-101 abaissées pour rester atteignables par le vrai bras. Vue rapprochée de contrôle : `projet.html?vue=so101`.

### Ajouté
- **Site de présentation** dans `presentation/` (Vite + Three.js, hors du programme du bras) : trois pages, **Accueil** (la chaîne
  présentée comme une solution), **Projet** (contexte, étapes, matériel, sécurité, état d'avancement) et **Équipe** (Arnaud et Tim,
  liens vers onyl.be et techbusiness.be). Scène 3D : pièces sur un tapis roulant, détection en zone de recherche, SO-101 qui prend la
  pièce, zone d'échange, Romo (Stäubli) qui la reprend, poubelle pour une pièce non conforme. Noir par défaut, version claire au bouton.
  La scène est une fonction pure du temps (`frame(t)`), pour le futur rendu Remotion (reporté). Point d'entrée : `createPresentation()`.
  Modèle du bras **simplifié** (proportions de l'URDF, pinces agrandies) ; le modèle 3D réel et les poses d'un épisode enregistré restent à faire.
  Tests : `cd presentation && npm test` (49) ; ticket : `docs/adr/TICKET-lot2-presentation-3d.md`.
- Règle écrite dans `AGENTS.md` : avant un commit touchant `presentation/`, `npm test` puis `npm run build`.

## 2026-12-07

### Ajouté
- Démo locale sur la page Cellule : 2 minutes, 5 minutes ou continu, toutes les formes reconnues vers les cases libres sans tri de conformité. Fin après la pièce en cours, attente si vide/plein, limite d’essais conservée ; Romo doit être éteint. Trajets démo distingués des mesures confirmées dans les journaux.

### Corrigé
- Compteurs : une dépose non confirmée visuellement ne compte plus comme une prise ratée ; état « à vérifier » séparé, également remis à zéro par le bouton des compteurs.

### Ajouté
- **Nouvelle page du mode automatique** (demande d'Arnaud, moodboard Qintara / ChainGPT / ARC), toujours en local :
  thème noir et orange, vues `#/cellule`, `#/journal`, `#/reglages/<groupe>` (cinq sous-pages), `#/romo`, navigation en barre
  du bas sur iPad (cibles de 44 px, aucun défilement horizontal à 820 × 1180 et 1180 × 820). Fichiers : `robot_control/ui/`
  (`ui.css`, `ui.js`, `chat.js`, `loader.js`), `dashboard.html` réécrit (tous les `id` conservés), `dashboard.js` (une ligne
  ajoutée, sondages en pause quand l'onglet est caché). Règles dans `DESIGN.md`.
- **Écran de chargement** : une main de robot et une main humaine en ASCII se tendent l'une vers l'autre ; l'écart se referme
  avec le chargement. `GET /api/status` (`auto/ui_status.py`) dit quelles étapes sont faites ; sortie « Continuer » après 60 s.
- **Journal en conversation Romo / WALL-E** : `GET /api/journal?since=N` (`state.Journal`, 500 messages numérotés en mémoire,
  une nouvelle session à « Effacer » ou au redémarrage) ; `chat.js` traduit chaque message du dialogue en phrase.
- `scripts/apercu_interface.py` : voir la page sans le bras, les caméras ni Romo (état simulé, serveur réel).
- `tests/robot_control/test_ui.py` et `ui_chat_check.js` (journal, statut, un seul encodage JPEG par image, page, Gemini absent).

### Modifié
- **Caméras : une image n'est encodée qu'une fois** pour toutes les pages ; les images ne sont demandées que sur la vue
  Cellule et onglet visible (économie de processeur pour la boucle à 30 Hz). `CAMERAS` (`auto/web.py`) liste les caméras
  servies : y ajouter la 4ᵉ.
- Réglages : chaque sous-page prend toute la largeur et défile au-dessus d'une barre « Appliquer » fixe ; les trois
  interrupteurs de caméras tiennent sur une ligne.

### Retiré
- **Le comparateur Gemini** (inutile, demande d'Arnaud) : bouton et volet de la page, routes `/vision-compare*`,
  `robot_control/auto/vision_compare.py`, ses tests, la section 8.1 du rapport et les mentions des guides. `save_view` n'envoie
  plus de copie de l'image au comparateur (il écrit toujours `raw.jpg`). **Gardés, non touchés** : l'historique ci-dessous, les
  documents d'archive et les données locales `robot_control_data/auto/gemini/` et `vision-comparisons.jsonl`.

## 2026-12-04

### Corrigé
- Caméras ouvertes par `so101` (photos, contrôle des caméras) : le format MJPG est demandé après la taille d'image, comme LeRobot, car DirectShow peut l'annuler en silence quand la taille change (trois C270 en USB 2.0 non compressées saturent le bus). Testé sans matériel seulement ; le mode auto passait déjà par LeRobot.

### Ajouté
- « Valider conforme » pour une pièce connue, non conforme et en attente : correction opérateur limitée à une prise, correspondance fraîche unique à 10 mm, expiration 30 s. Image exacte et verdict initial archivés localement pour de futurs exemples ; aucun apprentissage ou démarrage automatique.


### Corrigé
- Romo : deux prises ratées = pièce absente. Le repos du bras n’est mesuré qu’un tour de boucle après le résultat ; ce décalage déclenchait `ABANDON_IA` au lieu de `FORME_ABSENTE@`. On attend maintenant jusqu’à 5 s le repos mesuré, bras verrouillé, puis `FORME_ABSENTE@` et attente d’une autre demande de Pierre. Tests logiciels seulement.
- Romo : après une pièce réservée non retrouvée, observer six secondes au lieu d’abandonner immédiatement ; si indisponibilité persistante ou prises récupérables épuisées, `FORME_ABSENTE@` puis attente d’une autre demande, bras au repos confirmé. Messages caméra explicites en français.

### Ajouté
- Bouton de remise à zéro des compteurs déposées/jetées/échecs, sans effacer l’historique ni réinitialiser les limites d’essais ou l’index de case ; traitement après la tâche en cours.


### Modifié
- Calculs Romo : ne plus réanalyser la zone de prise pendant l’attente de mesure ; actualiser la vue brute. Arrêter un lot dès une image invalide, sans réduire les sept images exigées pour accepter. Refus multiples : formes et X/Y locaux dans le message. Variable inutilisée retirée ; script de comparaison hors matériel `scripts/profile_vision.py`.


### Corrigé
- Romo : après dépose, attendre une seconde de repos mesuré, rechercher dans tout le carré et envoyer automatiquement après mesures fraîches cohérentes. Refus caméra : reprise toutes les deux secondes, sans abandon ni clic. Arrêt des mesures après envoi, verrou de zone conservé.


### Corrigé
- Module `link.star_tracking` restauré sur `dev` pour l’import différé d’une session antérieure au changement de branche. Ne change pas la reconnaissance native de `dev` ; redémarrage complet nécessaire après changement de branche.


### Ajouté
- **Plongée selon la distance à la base** (demande d'Arnaud) : deux réglages de la page, « Dive from » (`dive_from_mm`,
  100 à 400 mm, 200 par défaut) et « Dive / 100 mm » (`dive_per_100mm`, 0 à 15 mm, **0 par défaut : rien ne change**).
  Au-delà de « Dive from », la posture cible est abaissée de « Dive / 100 mm » par 100 mm, en plus de « Grasp lower »,
  30 mm au plus (`target/drops.py`, `dive_mm`). La descente et la distance sont notées dans l'enregistrement
  (`grasp_lower_mm`, `base_radius_mm`). Jamais essayé sur le bras.
- `tests/test_doc_links.py` : `pytest` échoue si un lien vers un document du dépôt est mort (Markdown de `README.md`,
  `AGENTS.md`, `CHANGELOG.md`, `communication/`, `docs/`, et chemins `docs/…` cités dans le code).

### Modifié
- La branche de travail `andrej/pince-v4` s'appelle maintenant **`dev`** (sur ce PC et sur GitHub). `main` n'est mis à
  jour que sur demande d'Arnaud.
- **Documentation rangée par processus** ([ADR-003](docs/adr/ADR-003-documentation-par-processus.md), validé par Arnaud) :
  `docs/README.md` (index d'une page) et `docs/architecture/00-carte.md` à `08-tester-sans-bras.md`, un schéma Mermaid de
  10 cases au plus par processus, écrit d'après le code, avec ses fichiers sources et ce qui n'est pas validé sur le bras.
  Guides dans `docs/guides/` ; documents dépassés dans `docs/archive/` (`git mv`, rien de supprimé), dont `v1.md`,
  `defi-3-singes.md`, `seance-2026-10-19.md` et `tableau/`, effacés par `2c9eb06` et restaurés depuis Git.
  `strategie.md` réécrite en une page (l'ancienne est archivée) ; `rapport-technique.md` allégé et corrigé.
- Contradictions retirées : zéro de Romo = **point rouge** (l'écart de 16 mm en Y avec `scene.json` reste non vérifié à
  la règle) ; bruit par défaut **0,55** (README disait 0,8) ; angle hexagone/étoile lu sur tout le contour (le rapport
  décrivait encore le comptage des coins) ; protocole JSON de novembre marqué « jamais codé ».
- Règle ajoutée à `AGENTS.md` : un commit qui change un processus met à jour son fichier `docs/architecture/` dans le même commit.
- Statut d'ADR-001 mis à jour (« en partie réalisé ») ; `historique-idees.md` : tri des non-conformes et côté plat de
  l'hexagone codés.

## 2026-12-03

### Ajouté
- `scripts/simulate_romo.py` : tout l'échange Romo simulé sur ce PC avant tout lien TCP réel. Le faux Romo de Pierre
  (`romo_fake.py`) parle en 127.0.0.1 à notre vrai `RomoLink`, dont la vraie mesure caméra lit des images de synthèse
  (photo de référence du dessus, pièce de taille réelle dessinée à une place et un angle connus). Chaque
  `FORME_PRESENTE` est comparé à la vérité. Sur 11 tirages de 2 puzzles : étoile (avec correction), rond et hexagone
  toujours justes (écart ≤ 2,4 mm, ≤ 3°) ; triangle juste ou refusé (environ 1 fois sur 10 la seconde mesure ne
  concorde pas : pointe ambiguë, côtés 31 mm / base 28 mm) ; jamais une mauvaise pose envoyée. Sans robot ni vrai Romo.

### Corrigé
- Angle donné à Romo par la caméra du dessus : l'hexagone et l'étoile sont mesurés sur tout le contour (les 6 ou 5
  bosses de la distance au centre) au lieu de compter exactement 6 ou 10 coins, trop fragile à ~20 px de large.
  Sur les enregistrements du 23/11, mesure acceptée pour 33/34 hexagones et 47/47 étoiles (avant : 1/34 et 3/47).
  Un seuil par forme refuse un contour ambigu (hexagone 0,015, étoile 0,05, mesurés sur ces enregistrements).
  L'angle exige 5 images sur 7 au lieu de 7 (le centre exige toujours les 7) ; la page et `camera_romo.py` affichent
  le nombre d'images et la netteté. Repères inchangés : côté plat de l'hexagone, pointe de l'étoile, pointe du
  triangle. Précision réelle non mesurée : essai caméra seule sur gabarit d'angles connus à faire avant Romo.
- Liaison Romo et tri dans la cellule réelle : après `START`, traiter seulement les non-conformes ; une demande attend
  la fin de la tâche en cours, réserve la zone puis prend uniquement la forme conforme demandée après `ZONE_OK`.
  Annonce après dépose confirmée, repos mesuré et deux mesures caméra fraîches concordantes ; correction sans mouvement.
  Défaut ou STOP bloque les prochains essais ; Arrêter dans la page interrompt aussi le dialogue. Tests sans matériel,
  fonctionnement avec les deux vrais robots encore à valider. Aucun mouvement ni envoi au vrai Romo lancé par l'agent.
- Romo, suite : **pause avant chaque envoi de coordonnées**. Pièce posée (ou `PIECE_NON_DETECTEE`) : le bras est
  verrouillé, la pièce est mesurée et la page affiche « Envoyer X · Y · angle » (et « Remesurer ») ; `FORME_PRESENTE` ne
  part qu'au clic, après une nouvelle mesure et bras au repos. **Anti-collision** : `ZONE_OK` n'est jamais envoyé à Romo si
  notre bras n'est pas au repos mesuré ou si un essai peut encore démarrer (défaut à la place) ; aucune autre pièce n'est
  prise pendant la pause. Une prise manquée récupérable est retentée avant tout défaut ; une case d'échange occupée met le
  dialogue en défaut au lieu de bloquer sans rien dire. Tests sans matériel ; pas testé avec le vrai Romo.

## 2026-11-30

### Ajouté
- **Protocole avec le robot Romo, « double chat » sans matériel** (`robot_control/link/`, `scripts/chat_ia.py`, `scripts/chat_romo.py`,
  mode d'emploi dans `communication/README.md`) : les messages du script de Pierre en TCP, une fenêtre pour notre IA et une pour un
  faux Romo. `ZONE_OK` et `FORME_PRESENTE` ne partent qu'aux étapes prévues ; tout incident envoie `ABANDON_IA` une fois puis plus rien.
  Le mode automatique ne marche que sur ce PC. Relié ni au bras, ni aux caméras, ni à la page.
  Le 30/11, le dialogue a marché avec le vrai Romo (Romo client) ; Romo a répondu « hors de portée » à la prise.
- Modèle 3D du bras : comment l'obtenir sur un nouveau PC (`README.md`).
- Guide de séance `docs/seance-pince-v4.md` (PC de Tim, comparaison avant / après).
- **Firm grip pour les nouveaux doigts imprimés** (branche `andrej/pince-v4`) : réglage de page **« Close time »** (0,2 à 3 s,
  défaut 0,2 = la fermeture rapide d'avant, mêmes ordres et mêmes décisions). Au-dessus de 0,2 : fermeture rapide jusqu'à la
  zone de contact puis lente ; la règle « pièce tenue » n'est interrogée qu'une fois l'ordre de fermeture complet atteint et
  stabilisé (une fermeture lente à vide ne passe plus pour une pièce tenue). Plage « pièce tenue » **par forme et par paire de
  doigts**, lue dans `robot_control_data/link/fingers.json` (propre à chaque PC, hors Git, format dans `robot_control/link/fingers.py`) ;
  absent ou invalide : règle d'avant (5 à 20 %) et une ligne dans le journal de la cellule. `essais.jsonl` note les doigts et
  l'ouverture de la pince à « tenue » ; `scripts/fingers_report.py` **propose** des plages (n'écrit rien).
  **Jamais essayé sur le bras.** La mesure d'ouverture avec une pièce posée à la main n'est pas codée (elle fait bouger la pince :
  accord d'Arnaud). « Gripper speed » agit encore après ces ordres (au-dessous de 1 il ralentit aussi cette fermeture).
- **Romo dans la page de la cellule, étape 1** (branche `andrej/romo-lot1`) : une ligne « Romo » (activer, un bouton qui
  suit le dialogue, mesurer puis envoyer après une seconde mesure au clic, défaut). Port ouvert seulement quand activé ;
  adresse propre à chaque PC. **Le bras reste immobile** tant que Romo est activé (boutons refusés et boucle verrouillée).
  Hexagone : l'angle se réfère à un côté plat. Testé avec un faux Romo, une fausse caméra et la page dans un navigateur ;
  **ni la cellule réelle, ni la caméra en direct, ni le vrai Romo.**

### Supprimé
- Nettoyage (branche `andrej/nettoyage`) : ancien atelier `so101 sim` (`robot_control/simulation/`), modules utilisés par
  leurs seuls tests (`modes/plan.py`, `hardware/calibration_store.py`), scripts d'analyse ponctuels
  (`t8_propositions`, `traducteur_saisie`, `bench_smolvla`, `measure_realism`, `servo_load_analysis`) et
  `traducteur_cercle.json`, trois vieux documents, 13 imports inutiles. Tout reste dans l'historique Git.
- Hors dépôt, à la corbeille : enregistrements du 17 novembre, anciennes vues `rerun` et exports `twin_web`.

### Ajouté (suite)
- Guide « Brancher Romo sur n'importe quel PC » dans `communication/README.md` (Ethernet, pare-feu, caméra).
- **Position de la pièce par la caméra du dessus, en affichage seul** (`scripts/camera_romo.py`,
  `robot_control/link/camera_pose.py`, zéro dans `calibration/link/romo_frame.json`) : affiche `posee X Y A` à vérifier et
  à taper ; n'envoie rien. Testé sur une photo de référence avec des pièces dessinées ; **jamais avec la caméra en direct**.

## 2026-11-25

### Modifié
- Le mode v4 « firm grip » devient le réglage par défaut. Un choix enregistré reste prioritaire. Le serrage intervient à proximité de la posture cible, sans correction géométrique. Son effet sur les prises réelles reste à mesurer.

### Ajouté
- **Prise ratée : le bras ne cherche plus sur place** ([ADR-002](docs/adr/ADR-002-prise-ratee-retrait-securise-verification.md)).
  Une seule fermeture de pince par essai : si le modèle ferme puis rouvre la pince sans tenir la pièce, l'essai est raté.
  Le bras ouvre la pince, **monte de 6 cm à la verticale**, puis rentre au repos par le haut au lieu de balayer le tapis.
  Il reprend une photo et réessaie, dans la limite de « Max attempts ».
- **Seuils de pince mesurés sur le bras** : la valeur de la pince fermée est lue au repos. « Pièce tenue » et « pince vide »
  en tiennent compte (une pince qui lit 6 % fermée n'est plus prise pour une pièce). Au-dessus de 8 %, aucun essai ne
  démarre et la page dit de vérifier la calibration de la pince.
- **Vérification de la prise par la caméra du dessus** pendant la dépose : si la pièce est encore à sa place, la dépose est
  abandonnée et l'essai compte comme raté. Gratuit, sans Gemini.
- **Journal de chaque essai** : `robot_control_data/auto/essais.jsonl`, une ligne par essai (forme, position, distance à la
  base, numéro d'essai, résultat, cause, lecture de la pince fermée, fermetures, vérification caméra, durée).
- **Option « Stiff arm »** : gain P 48 au lieu de 16 sur l'épaule et le coude, écrit à la connexion du bras, au lancement
  suivant (cocher, Appliquer, Garder comme défaut, relancer). Décochée par défaut ; à comparer sur 20 pièces.
- Nouveaux réglages de la page (section Grasp) : « Retreat lift », « One closing per try », « Camera grasp check »,
  « Stiff arm (next launch) ». Les anciens `saved-settings.json` reçoivent les valeurs par défaut.
- [Historique des idées](docs/historique-idees.md) : toutes les pistes, essayées ou non, avec leur résultat.
  ADR-001 et ADR-002 sont copiés dans `docs/adr/`.

Tests sans le bras (cinématique réelle du bras pour le retrait, caméra et pince simulées). **Rien n'a été essayé sur le bras.**

### Ajouté (v4, branche `andrej/twin-reach`)
- **Fin de prise calculée (v4)**, réglage de la page « Finish grasp (v4) », **off par défaut** (`robot_control/target/finish.py`).
  Quand le modèle commence à fermer la pince près de la pièce, il n'est plus consulté (phase « fin ») :
  *firm grip* : le bras reste où le modèle l'a amené et la pince se ferme franchement jusqu'à 0 en 0,2 s ;
  *geometry* : la pince monte de 2 cm, va au-dessus de la posture calculée par le traducteur v3, redescend, une petite
  correction intégrale amène les articulations mesurées sur la posture (les servos sont à I = 0), puis le même serrage.
  La géométrie ne sert qu'au-delà de 200 mm de la base et si le modèle est à moins de 20° de la posture ; sinon, serrage seul.
  La prise est jugée par la même règle de pince (GraspWatch) ; un serrage sur rien ou une pièce non tenue en 0,8 s finit
  l'essai par le retrait de l'ADR-002. Le journal des essais note le mode et ce qu'il a fait (`finish`, `finish_note`).
- `scripts/v4_twin.py` : rejoue dans le jumeau les 23 approches réelles du 23/11 (ordres du modèle, même logique d'essai),
  sans fin calculée, avec serrage, avec géométrie, et compare par distance à la base. `scripts/translator_v3.py --dump`
  écrit l'erreur hors échantillon du v3 point par point.

### Observé
- **Au moment où le modèle commence à fermer, la pince est déjà près de la pièce** : écart horizontal médian 7,7 mm,
  moins de 10 mm dans 16 approches sur 23 (23/11), pour 3 prises. Le modèle ferme mollement (ordres de 9 à 16 %) et à
  plusieurs reprises. L'écart de posture à ce moment est de 0 à 8° (une approche à 14°), pas « plus de 15° » : ce chiffre
  du 23/11 avait été mesuré plus tard dans l'approche.
- **v4 dans le jumeau** : l'erreur du v3 (médiane 6,3 mm au-delà de 200 mm, hors échantillon) n'est pas trop grande pour la
  pince (jeu estimé ± 10 mm), mais à peine meilleure que celle du modèle (7,5 à 7,7 mm) ; sous 200 mm elle est pire
  (11,4 contre 9,4 mm). Prises dans le jumeau : modèle seul 14/23, serrage 11/23, géométrie 15/23, contre 3/23 sur le bras :
  le jumeau ne simule ni contact ni glissement et ne peut pas juger l'effet du serrage. **Rien n'a été essayé sur le bras.**

### Corrigé (relecture d'Arnaud du commit f76704c)
- **L'affichage ne fait plus attendre le bras.** Pendant une session sur le bras, `state.json` est écrit par un fil
  d'exécution à part : la boucle de commande ne l'attend plus. Avant, un verrou de Windows sur ce fichier la bloquait
  jusqu'à 562 ms. Seul le contenu le plus récent est écrit, et il est écrit sur le disque en fin de session.
- **v4 ne prend la main que près de la cible** : il faut que les 4 articulations soient à moins de 20° de la posture cible.
  Sans posture connue, le modèle continue seul. Avant, le simple début de fermeture suffisait, même à 60° de la cible.
- **v4 « geometry » ne serre plus sur une posture non atteinte** : si le temps de stabilisation est écoulé, l'essai est
  raté, la pince reste ouverte et le bras fait le retrait vertical.
- **Le réglage « Finish grasp » de la page ne revient plus seul à off** : son changement compte maintenant comme une
  modification, et le rafraîchissement suivant ne l'écrase plus.

Tests ajoutés pour les quatre cas. Rien n'a été essayé sur le bras.

## 2026-11-23

### Ajouté
- Comparateur manuel Gemini Robotics ER 2 dans la page : image figée et détections locales
  synchronisées, centres proposés et écarts en pixels, durée et estimation de coût majorée.
  Traitement réseau hors pilotage, une requête à la fois, clé uniquement dans l'environnement,
  budget local persistant de 0,50 $ réservé avant génération ; aucun ordre ou réglage du bras
  issu de Gemini. Historique dans `robot_control_data/auto/vision-comparisons.jsonl`.
  Tests avec fournisseur simulé, aperçu navigateur et un appel réel sur image archivée sans matériel ; modèle en preview,
  orientation non utilisée et robustesse aux vrais déplacements de caméra non démontrée.
- **Comparateur Gemini : bouton « Annuler » et tout dans un seul dossier** (`robot_control_data/auto/gemini/`).
  « Annuler » libère la page tout de suite ; la demande déjà partie ne peut pas être rappelée (Google peut la
  facturer), sa réponse tardive est seulement écrite dans l'historique (`ignored_after_cancel`, avec son coût estimé).
  Le dossier contient `analyses.jsonl`, `budget.json` et, pour chaque analyse, l'image envoyée et l'image annotée
  (`images/<job>_brute.jpg`, `images/<job>_annotee.jpg`), pour relire ou transmettre les résultats. L'historique
  et le budget de la première version sont recopiés une fois, jamais remis à zéro ; les anciens fichiers restent.
  Tests avec fournisseur simulé ; pas d'appel Gemini réel ni d'essai avec le bras.

### Corrigé
- **Session arrêtée par « PermissionError [WinError 5] … state.json »** (signalé le 23 novembre, 16 h 47, 1re pièce) :
  Windows refusait de remplacer `state.json` pendant qu'un autre programme le lisait (la page, l'antivirus ou
  l'indexation). Le remplacement est maintenant réessayé pendant environ 0,5 s au lieu de 15 ms ; s'il échoue
  encore, l'affichage de la page n'est pas mis à jour cette fois-là (compteur `save_errors`) et la session continue :
  un fichier d'affichage ne peut plus arrêter la boucle du bras. Les autres fichiers (réglages, budget…) signalent
  toujours l'erreur. Le fichier temporaire n'est plus laissé derrière. Tests hors matériel uniquement.

### Modifié
- **« Lancer la cellule » (menu 1) ne teste plus le bras** : plus de test des moteurs ni de garde-fou (petit mouvement
  de chaque articulation et de la pince) à chaque démarrage, et le mode automatique ne demande plus un garde-fou de
  moins de 30 minutes. Ces tests sont regroupés dans **menu 4 Plus → 4 « Tester le bras »** (moteurs puis garde-fou).
  La confirmation de mouvement au démarrage du mode automatique reste ; les autres modes qui bougent le bras
  (téléopération, enregistrement, essai d'un modèle…) gardent la règle des 30 minutes. Décision d'Arnaud.

### Hors dépôt
- Réglages de la page remis à ceux de la dernière session du 16 novembre (17 h 22) : tentatives 5,
  délai de prise 30 s, tolérance 0,2 ; le reste était déjà identique (même modèle step2000, bruit 0,55, asynchrone).
  Ancien fichier gardé : `robot_control_data/auto/saved-settings.avant-16nov-retour-20261123.json`.
- Prérequis locaux de tests complétés : URDF et 13 maillages du SO-101 (révision publique fixée
  par le projet), DataFusion 52.3.0 correspondant au supplément Rerun déjà déclaré.
  Aucun fichier de calibration ni enregistrement modifié.
## 2026-11-20

### Ajouté
- **ADR-001, étapes 1 et 2 (branche `andrej/twin-reach`, hors bras, rien d'envoyé)** : `scripts/fit_arm_pose.py --sag --no-write` (affaissement Δq = c·couple de gravité, en plus du recalage du pied),
  `scripts/translator_v3.py` (traducteur par cinématique inverse sur le jumeau recalé, validé en cachant des zones du tapis), `scripts/servo_load_analysis.py`. Tests : `test_twin_sag_fit.py`.

### Ajouté (suite)
- **Traducteur v3 branché, désactivé par défaut** (`robot_control/target/ik_translator.py`, `calibration/traducteur_v3.json`) : même interface que le v2. Activer avec la variable d'environnement
  `SO101_TRANSLATOR=v3` avant `so101 auto` ou le jumeau ; la session écrit « Traducteur : v3 » dans son journal. Sans la variable, rien ne change. Jamais essayé sur le bras.
- **Comparaison v2 / v3** (`scripts/translator_v3.py`, erreur au bout de la pince, zones entières cachées) : **dans la zone du v2** (219 points) : v2 livré médiane 5,0 mm / 90e centile 8,7 (favorable : ajusté sur
  ces démonstrations) ; v2 réajusté sur sa zone avec zones cachées 18,4 / 35,9 ; v3 8,4 / 12,5. **Sur tout le tapis** (364 points) : v2 livré 90e centile 434 mm (il extrapole n'importe où) ; v3 6,8 / 12,0 mm.
  **Conclusion** : le v3 ne bat pas le v2 livré dans sa zone ; il généralise mieux sur des zones jamais vues et couvre tout le tapis. Les postures v2 et v3 y diffèrent de 1 à 9° : ne pas attendre d'elles seules la
  correction du « 0/5 au-delà de 250 mm », dont la cause probable reste l'asservissement (P=16, I=0).

### Observé
- **L'affaissement structurel ne se confirme pas** : avec `--sag`, l'erreur passe de 5,0 à 4,5 mm (par axe) mais les coefficients (14 et -37 deg/N·m) et les décalages des zéros (19° et -15°) sont absurdes
  (ils se compensent). L'erreur au bout de la pince ne grandit pas avec la portée (8,1 mm au-delà de 250 mm, 9,6 mm entre 200 et 250 mm). Cause de l'écart commande/mesure : plutôt l'asservissement (P=16, I=0),
  pas la géométrie. À noter : le recalage actuel donne 5,2 mm par axe (≈ 9 mm en 3D) ; le 9,9 mm de `arm_base.json` date du 23 octobre et n'est pas la même mesure.
- **Traducteur v3 (IK)** sur 364 points de prise et de dépose, zones cachées : erreur au bout de la pince médiane 6,5 à 8,4 mm (90e centile 9,7 à 12,5 mm), contre 37 à 52 mm pour un polynôme degré 2 ajusté
  sur les mêmes points. **Limites** : ce polynôme est réajusté sur toute la plage (x de 0,05 à 0,52 m), pas le v2 de production (zone x 0,04-0,18) ; ce n'est pas encore comparé au v2 sur sa zone ;
  l'objectif < 5 mm n'est pas atteint (limite du recalage) ; erreurs en degrés non comparables (plusieurs postures atteignent le même point). Jamais essayé sur le bras.

## 2026-11-17

### Ajouté
- Réglages de dépose X/Y en mm dans la page (-10 à +10, défaut 0), remise à zéro et
  bouton « Triangle standard ». Application à la prochaine pièce, valeurs actives distinctes,
  correction préparée hors tick moteur et cache borné ; offsets tracés avec les coordonnées.
- Repère pour Pierre : zéro local au coin inférieur gauche de l'échange, centre X/Y,
  angle à plat et coordonnées de pointe principale si identifiable ; rotations équivalentes
  pour hexagone/étoile, angle inconnu sinon. Schéma `docs/repere-echange.svg` et contrat
  de coordonnées documentés, repère global ArUco 0 conservé, aucune commande Stäubli ajoutée.
- Centrage en mémoire des quatre déposes vers le centre des cases : hauteur de lâcher
  conservée, posture maintenue pendant l'ouverture, retour progressif au trajet enregistré.
  Coordonnées de prise/cible et estimation caméra après dépose dans les logs, `last_delivery`
  de `state.json` et historique `deliveries.jsonl` ; arrêt si case occupée ou dépose non confirmée.
  Tests sans matériel ; ni orientation de pointe ni émission TCP implémentées.
- Conception `docs/depose-orientee-et-tcp-ip.md` : prise et dépose uniques, centrage de la
  pièce, orientation de pointe, mesure finale et proposition d'échange Ethernet/TCP avec
  réservation de zone, identifiants et reprise sur panne ; aucune modification du pilotage.
- Rapport `docs/audit-cpu-gpu-2026-11-17.md` : mesures hors matériel sur le PC de Tim,
  limites de comparaison et pistes CPU/GPU ; aucun changement du pilotage.

### Hors dépôt
- Fichier URDF public manquant récupéré depuis SO-ARM100 au commit
  `a758567c3978dfeefe282ede0500085a48fe8f78` pour vérifier séparément les six tests de dépose,
  puis conservé dans `outputs/so101-urdf-validation-20261117.urdf`. Aucun changement de calibration
  ni installation du visualiseur optionnel ; les autres tests utilisent l'environnement initial.

### Corrigé
- Détection de livraison et occupation des cases : recherche explicite dans l'échange,
  auparavant exclu par le nouveau filtre de zone de prise ; contrôle Paysage non rejoué
  pour la mesure après dépose. Visée et roulis du triangle journalisés et figés par pièce.
- Détection CPU : HSV/Lab/familles partagés, distances de couleur limitées au voisinage
  utile, rejet préalable des blobs hors zones. Sur scène synthétique (8 répétitions),
  analyse entière 110,0 → 52,8 ms et échange 97,9 → 33,1 ms ; résultats identiques sur
  cette scène et 17 vues enregistrées. Ce n'est pas une mesure de la boucle réelle.

## 2026-11-16

### Ajouté
- **Interrupteur ON / OFF et mode Poubelle sur la page.** **OFF** : la pince s'ouvre là où elle est (une pièce tenue tombe), reste ouverte
  0,7 s, puis le bras revient à sa position de départ (pince ouverte jusqu'à la fin du trajet) et reste sous tension ; l'essai en cours
  se termine comme arrêté. **ON** : les modes sont utilisables : **Auto** (tout traiter), **Étoile / Triangle / Hexagone / Cercle** (une
  pièce conforme de la forme demandée), **Poubelle** (jette les pièces non conformes l'une après l'autre jusqu'à ce qu'il n'y en ait plus),
  **Pause** (termine et revient au repos, sans lâcher). La page affiche OFF au chargement, sauf si le bras travaille déjà. Testé hors
  matériel (tests de la séquence OFF avec un essai en cours ; page avec de vraies images) ; **pas essayé avec le bras**.
- **Hauteur de transport (Carry lift, 0 à 6 cm, 3 par défaut)** (`raise_path` dans `drops.py`) : pendant le trajet vers la case ou la
  poubelle, la pièce passe plus haut, puis redescend exactement au point de dépose (tout ce qui suit le lâcher reste tel qu'enregistré).
  Cause du problème : sur le trajet enregistré vers la case 2-2 la pince passe à 2,5 cm du tapis au milieu (pièces de 1,35 cm), vers la 1-2 à 7 cm
  mais à 3,5 cm au départ. Mesuré avec la cinématique : le milieu du trajet monte de 2,9 à 3,0 cm, déplacement latéral inférieur à
  2,5 mm, changement d'articulation au plus 11,4 unités, lâcher inchangé. Réglable en direct ; 0 = trajet enregistré.
- **Visée du triangle (Triangle aim, 0 à 0,7, 0 par défaut)** : déplace la cible donnée au modèle du centre du triangle vers sa pointe la
  plus proche du bras. **Expérimental** : c'est une aide, pas la garantie de saisir « bord long contre pointe » ; la façon de saisir vient de
  l'entraînement. La vraie correction demande des démonstrations de cette prise (avec Rec) puis un réentraînement.
- **Détection avec une deuxième caméra (Paysage) : « Cross-check »** (`robot_control/target/crosscheck.py`, case à cocher dans Recognition,
  cochée par défaut). Une pièce vue du dessus doit aussi apparaître dans la vue Paysage : le centre de la pièce est projeté dans cette
  caméra et on compte, autour, les pixels de la bonne couleur qui diffèrent de la photo de la cellule vide. Mesuré sur la première image
  de chaque jeu MULTI local : pièces orange, jaune et rouge réelles de 154 à 654 pixels, endroits sans pièce de 0 à 40 ; seuil 90.
  **L'étoile verte ne peut pas être vérifiée ainsi** (le tapis est vert : étoiles réelles 92 à 267 pixels, endroits vides jusqu'à 150) :
  elle est gardée sans contrôle. **La caméra PC n'est pas utilisée** : elle est déplacée de temps en temps et sa pose n'est pas celle
  enregistrée. Garde-fou : si Paysage ne confirme aucune pièce jugeable (caméra déplacée ou masquée), le contrôle est ignoré et la
  page le dit. Contrôle hors matériel de bout en bout (vraie détection sur les images locales : les 4 pièces de chaque jeu gardées ;
  une vue Paysage d'une autre scène fait écarter les pièces). Pas essayé avec le bras.
- **Enregistrement depuis la page (Rec / Stop, puis Garder ou Supprimer)** (`robot_control/auto/recorder.py`) : pour garder les bonnes
  prises en vue d'un réentraînement. Rec enregistre états, ordres et images des trois caméras (non effacées, une image sur deux, JPEG
  encodé dans un fil à part pour ne pas ralentir la boucle ; les images en retard sont perdues et comptées, jamais la boucle ralentie).
  Stop ouvre une fenêtre : **Garder** déplace l'enregistrement dans `robot_control_data/recordings/`, **Supprimer** l'envoie à la
  **corbeille**. Rien n'est gardé sans décision. Testé hors matériel (tests, page avec de vraies images) ; pas essayé avec le bras.
- **Effacer les autres pièces : case à cocher dans Model** (`erase`), pour comparer avec et sans l'effacement. Par défaut coché.
- **Vitesse de la pince** (0,2 à 1 ; 1 = les ordres du modèle) : la cible de la pince avance au plus de 6 unités × vitesse par pas
  (99e centile des démonstrations : 4). **Force de la pince** (20 à 100 %) : écrit `Torque_Limit` de la pince ; 100 % = 500, la limite
  que LeRobot règle déjà, jamais plus. Aucune écriture tant qu'on reste à 100 %. **Pas essayé sur le bras** : à tester pièce en main.

### Corrigé
- **Caméras PC et Paysage sans image cassée** : tant que la caméra n'envoie rien, un message « En attente de la caméra… » remplace l'image
  brisée. **Paysage est affichée avec le dessus par défaut** (PC est le second interrupteur).

### Corrigé
- **Fausse étoile près de la pince** (ombre ou frange de couleur vue comme une étoile verte, signalée le 17 novembre à l'école) : une pièce
  verte doit maintenant **avoir une forme d'étoile** (`star_harmonic`) **et** se détacher du tapis alentour (`ring_ratios`). Forme : la distance
  du centre au contour en fonction de l'angle a une 5e harmonique de 0,094 à 0,141 pour les 13 vraies étoiles locales (4 jeux MULTI et
  les 9 photos guidées) et exactement 5 pointes ; triangle, hexagone et cercle restent sous 0,03 ; seuil 0,06. Couleur : en **rapport** avec le
  tapis autour (luminosité 1,21 à 1,36 fois, saturation 1,62 à 2,69 fois ; seuils 1,10 et 1,35), donc indépendante de la lumière. Un blob
  vert qui n'est pas une étoile est écarté sans passer par la poubelle. Les 13 vraies étoiles sont toujours reconnues. **Non vérifié sur la
  fausse étoile elle-même** : l'image brute n'était pas gardée. Elle l'est maintenant (`robot_control_data/auto/raw.jpg`, à chaque tour).
- **Lumière qui change** : la détection comparait l'image au fond avec un seuil absolu de 25 niveaux, alors que l'étoile verte ne diffère du
  tapis que d'environ 30 : avec la pièce 20 % plus sombre ou plus claire que la photo de la cellule vide, **elle n'était plus vue du tout**
  (mesuré sur les 13 étoiles locales, image du jour modifiée, photo vide gardée : ×0,8 et ×1,3 → 0/13 ; ×1,2 → 4/13). L'image est maintenant
  ramenée à l'éclairage de la photo vide **canal par canal et endroit par endroit** (`match_brightness` : rapport image / photo vide, estimé
  sur une image 8 fois plus petite avec une médiane plus large qu'une pièce, lissé, puis l'image est divisée par cette carte) ; forme, taille
  et couleurs sont lues après. Mesuré sur les 25 pièces conformes locales (4 jeux MULTI + 9 photos guidées) et 8 éclairages simulés : même
  lumière, ×0,6, ×0,75, dégradé 0,6 → 1,1 (fenêtre d'un côté), éclairage froid et faible : **25/25 reconnues** ; lampe chaude : 24/25 ; plus clair
  ×1,3 : 19/25 et spot lumineux : 20/25 (pixels saturés à 255 : l'information est perdue, la simulation y est plus dure qu'une vraie pièce
  sous-exposée). Avec un seul gain global (essai précédent) : fenêtre 15/25, spot 0/25, lampe chaude 2/25. Sans rien : presque 0/25 dès
  que la lumière change. La caméra n'est pas touchée : seule la lecture de l'image par la détection change, pas ce que reçoit le modèle.
- **Case « Handle stars » (Recognition)** : décochée, les étoiles restent sur le tapis, sans redémarrer. À utiliser en attendant si une
  fausse étoile revient. `--sans-etoiles` en ligne de commande l'emporte sur les réglages enregistrés.

### Ajouté
- **« Effacer » le journal redonne leur chance aux pièces mises de côté** (bouton à côté de « Journal ») : après trop d'échecs une pièce
  (le triangle, le plus difficile) est abandonnée ; effacer le journal oublie ces échecs et la remet dans la file, sans relancer le programme.
  Les compteurs (déposées, jetées, échecs) ne sont pas remis à zéro. **Essais par pièce : jusqu'à 10** (avant 5).
- **« Garder comme défaut » sur la page** (`save_current_settings`, fichier local `robot_control_data/auto/saved-settings.json`, hors Git) :
  les réglages affichés deviennent ceux de chaque nouvelle session. Réglages d'Arnaud du 17 novembre enregistrés : échange 0,5, essais 4,
  tolérance 17 %, Triangle aim 0,5, Carry lift 3 cm, hasard 0,55, Cross-check et effacement actifs.
- **Mesure des ticks dans Performance** (audit CPU/GPU de Tim, priorité 4) : période des ticks p95 / max, durée de notre pas p95 / max,
  nombre de ticks en retard (plus de 40 ms) sur les 20 dernières secondes. À lire sur la vraie cellule : l'audit n'a pas pu les mesurer.

### Modifié
- **Rapport technique réécrit : uniquement le système actuel**, plus rien sur l'ancienne méthode (YOLO, propositions multiples, vérification, mesure
  stéréo, correction bornée, que ne fait pas la séance). Plan : la cellule (matériel, repère, zones, pièces), l'architecture (processus, fils,
  fichiers, modules), la perception (calibration, chaîne de filtres avec leurs noms usuels et fonctions OpenCV, étoile, triangle, contrôle par la caméra
  paysage), le choix de la pièce et les modes (ON/OFF, formes, Poubelle), le modèle (SmolVLA, posture cible, traducteur, effacement, données), l'inférence
  en temps réel, l'exécution (règle de prise, dépose, hauteur de transport, pince, enregistrement), la page et ses réglages, la sécurité, les mesures et
  limites, la reproduction, et **21 références** citées dans le texte. L'ancienne version reste dans l'historique Git. Les renvois « section 9.3 » de
  `README.md`, `docs/strategie.md` et `docs/seance-2026-11-16.md` pointent maintenant vers la section 10.

### Modifié
- **Le menu 1 prend la photo de la cellule vide à chaque démarrage** (après les moteurs, le garde-fou et le recalage des caméras, avant la cellule) :
  elle sert de fond à la détection et de référence à la correction d'éclairage, donc une photo du jour garde les deux justes (lumière du jour, exposition, caméra bougée).
  Entrée la prend (la commande `vide` demande alors de retirer les pièces, bras au repos), `s` garde l'ancienne ; si la photo échoue, la cellule ne démarre pas.
  Poser les pièces **après** l'ouverture de la page.

### Observé
- **Toutes les pièces, un enregistrement de 223 s (9 approches, 2 réussies)** : réussites selon la distance de la pièce au pied du bras : moins de 200 mm 1/1, de 200 à 250 mm 1/3, plus de
  250 mm **0/5**. Au plus près, la pince est à 0-5 mm du centre selon la cinématique partout, et ferme à -6 à +3 mm de hauteur : l'écart n'est pas visible dans les chiffres de position. L'asservissement
  des moteurs prend du retard quand le bras est tendu : commande moins mesure de -1,3 à -2,0° à l'épaule et -1,2 à -1,8° au coude au-delà de 240 mm, contre -0,1° à 193 mm. Dans les démonstrations, l'écart
  entre la cinématique et la position vue par la caméra grandit un peu avec la distance (médiane +2,6 mm et -8 à +12 mm au-delà de 250 mm, +0,4 mm et -5 à +5 mm entre 170 et 210 mm). Cause pas établie.

### Ajouté
- **Les enregistrements notent la pièce de chaque approche** (`Recorder.note`, champ `events` de `episode.json`) : forme, conformité, case, position de la pièce et visée en mm, posture cible donnée au modèle
  et posture réellement utilisée (après « Grasp lower »). Pour analyser la profondeur selon la distance sans refaire la détection sur les images.
- **Grasp lower : descendre la cible de N mm (0 à 30, 0 par défaut)** (`drops.lower_posture`, champ dans Grasp). La posture cible donnée au modèle (les quatre angles du traducteur) est
  abaissée de N mm au début de chaque pièce : seuls `shoulder_lift` et `elbow_flex` changent (résolution 2 × 2 sur un jacobien, comme le transport surélevé), le déplacement latéral reste sous
  2 mm, au plus 12 unités sur une articulation ; le journal l'écrit. Vérifié par la cinématique sur trois positions (10 mm demandés, 10 ± 1,5 obtenus). **Pas essayé sur le bras.** Les mesures du
  17 novembre ne montraient pas de prise trop haute (fermetures à -4 à -14 mm contre +1 à +6 mm dans les démonstrations) : commencer par 3 à 5 mm et comparer avec Rec.

### Observé
- **Triangle : Triangle roll et Triangle aim dégradent la prise** (10 enregistrements Rec du 17 novembre, lus hors du bras). Avec les deux actifs : 1 prise réussie sur 12
  approches ; le roulis au plus près de la pièce valait la valeur voulue à 3° près (la case fait ce qu'elle doit), la pince arrivait à 1-11 mm du centre selon la cinématique,
  mais se refermait à côté (images : mâchoires 1 à 2 cm de côté, ouverture mesurée 0,5 à 0,9 = fermée sur rien). **Avec les deux décochés : 3 réussites sur 6 approches**, les trois
  à l'essai ou au second essai après un retour au repos. Les deux réglages restent désactivés ; forcer le roulis déplace sans doute les mâchoires de côté (elles sont à environ 1,5 cm de
  l'axe du poignet) alors que le modèle place la pince pour son propre roulis.
- **Hauteur de prise** : les fermetures de la pince sont à -4 à -14 mm (cinématique) dans la série sans réglages, contre +1 à +6 mm en médiane dans les démonstrations ; la posture demandée
  par le traducteur est à +5 mm et ne diffère de la hauteur réellement atteinte dans les démonstrations que de +0,3 mm en médiane (-6 à +6 mm au 10e-90e centile). Les chiffres ne montrent donc **pas**
  de prise trop haute ; dans les ratés, le point le plus bas atteint -14 à -17 mm. Aucun de ces enregistrements ne contient d'approche d'une autre forme que le triangle.

### Corrigé
- **Hexagone jaune non détecté près du bord gauche de la zone d'alimentation** (signalé le 17 novembre). Mesure sur la capture : le coeur de la pièce
  était teinte 36, saturation 27, valeur 255 (bord : 29, 56, 251 ; tapis : saturation 61, valeur 123) : la pièce jaune est **brûlée par la lumière** et le filtre
  « saturation d'au moins 60 » la rejetait. Une pièce pâle (saturation de 20 à 60) mais très claire (valeur d'au moins 220) et de teinte 22 à 42 est maintenant lue comme
  jaune (`is_pale_yellow`) ; le ruban blanc et le bras (saturation d'environ 11) restent écartés. Sur les 25 pièces locales avec 8 éclairages simulés : aucun
  résultat ne change. **La vraie solution est de ne plus brûler l'image** (baisser l'exposition ou le reflet de la lampe à cet endroit) : le modèle voit la même image brûlée.
- **Page : « Écartées »** (colonne de droite) liste ce que le programme a vu sans le prendre pour une pièce, avec la position et la raison (couleur trop pâle, trop près du bras,
  surface, trop fin, trop creux, vert sans forme d'étoile ou sans contraste, vue du dessus mais pas par la caméra paysage). `analyse(..., rejected=liste)`.
- **Triangle roll : l'écart maximal** entre le roulis demandé par le modèle et celui envoyé est écrit dans le journal à la fin de l'approche, pour savoir si la case a
  changé quelque chose.

### Ajouté
- **Triangle roll : prise du triangle par une pointe et le bord opposé, comme les démonstrations** (`target/grasp_roll.py`, case « Triangle roll »,
  désactivée par défaut). Analyse des 63 démonstrations `so101_TRIANGLE_V2` (lecture seule) : les mâchoires suivent systématiquement l'orientation du triangle
  (cohérence 0,79 contre 0,13 au hasard) à 1,0° d'une droite « pointe et milieu du bord opposé » ; le roulis du poignet à la prise vaut
  `orientation - azimut - α0` modulo 120° (cohérence 0,88 ; α0 = -8,3° ; épisodes mis de côté prédits à 3° d'erreur médiane, 13,5° au 90e centile, 56° au pire).
  `triangle_orientation` lit l'orientation modulo 120° sans avoir à reconnaître la pointe. Quand la case est cochée, le roulis demandé par le modèle est ramené à
  la valeur équivalente la plus proche (espacées de 120°, dans 20-180°), de 2,5° par pas, pendant l'approche, sans toucher aux autres moteurs. **Pas essayé sur le
  bras.** Pistes si ça marche : donner ce roulis au modèle comme cinquième angle cible et réentraîner.
- **Documentation de la chaîne de filtres de détection** (`docs/rapport-technique.md`, section « Détection des pièces : la chaîne de filtres ») :
  chaque filtre dans l'ordre, avec ses seuils et ce qui a été mesuré, pour que toute l'équipe puisse l'améliorer.

### Modifié
- **Pointe principale du triangle reconnue avec les vraies dimensions** (deux côtés de 31 mm, base de 28 mm, mesurés à la règle) : les trois
  côtés (divisés par leur moyenne) sont comparés au gabarit pour chacun des trois coins pris comme sommet. La base et les côtés ne diffèrent
  que de 3 mm = 2,4 pixels. Simulation à 0 / 0,5 / 1 / 1,5 pixel de bruit de contour : pointe trouvée 100 / 56 / 40 / 34 % du temps, juste
  quand trouvée 100 / 100 / 65 / 13 %. Sur les 4 triangles locaux : trouvée 2 fois sur 4. **La caméra seule ne suffit pas** : un repère de
  contraste sur la pointe (point blanc) la rendrait fiable.
- **Triangle aim vise la pointe PRINCIPALE** (le sommet entre les deux côtés égaux, comme dans `docs/depose-orientee-et-tcp-ip.md`), plus la
  pointe la plus proche du bras. `triangle_apex` : les trois coins viennent du plus petit triangle qui enveloppe le contour (stable même si le
  contour a 4 coins bruités) ; à chaque coin on compare les deux côtés qui s'y rejoignent. Si le meilleur coin n'est pas meilleur que le suivant
  d'au moins 2 mm (précision de la caméra sur une pièce de 25 pixels), **pas de choix au hasard** : la visée reste au centre et le journal le dit.
  Sur les 4 triangles locaux : pointe trouvée 3 fois sur 4 (écarts de 3,0, 2,3, 2,1 mm), incertaine 1 fois (0,8 mm). **Les côtés mesurés
  par la caméra (28 à 33 mm) sont presque égaux** : mesurer les trois côtés du vrai triangle à la règle permettra de faire reconnaître la pointe
  par gabarit, plus sûr que la comparaison des côtés.
- **Audit CPU/GPU de Tim mis en place (priorités 1 et 3, résultats identiques)** : l'effacement des autres pièces ne travaille que dans
  la boîte englobante de la zone (`erase_in_box`, boîte calculée une fois par scène), avec repli sur le calcul d'avant quand la boîte couvre plus de 60 %
  de l'image ; mesuré par Tim 20,8 → 4,7 ms pour deux petites zones, pixels strictement identiques (testé aussi ici sur des images aléatoires).
  Le contrôle Paysage convertit l'image une fois pour tous les candidats d'un tour (mêmes verdicts sur les images locales).
  **Non fait** : préparer la scène hors du tick (change le moment du recalage des caméras), réduire les fils Torch (paquets 11 % plus lents),
  AMP / compile (non validés).
- **ON / OFF plus clair** : le bouton dit ce qu'il fait (« Activer le robot » puis « Éteindre le robot »), à côté de « Robot éteint / actif » ;
  tant que le robot n'est pas activé, la ligne des modes l'indique au lieu de montrer des boutons grisés sans explication.
- **Triangle aim : 0 à 1 par pas de 0,05** (avant 0 à 0,7 par 0,1), pour régler finement autour de 0,5.
- **Les étoiles sont maintenant traitées par défaut** : le menu 1 ne pose plus la question, `so101 auto` les traite sans option
  (`--etoiles` est devenu inutile ; `--sans-etoiles` les laisse sur le tapis comme pendant la phase de test).
- **Page : réglages à gauche (compacts), caméra au centre (plus grande), file d'attente et journal à droite ; plus aucune barre de
  défilement visible** (les panneaux défilent toujours à la molette). Regardée dans le navigateur avec de vraies images des jeux
  de données locaux (dessus, PC, paysage) : pas de défilement de la page à 1366 × 768, 17 infobulles présentes et affichées au survol.
  Les interrupteurs des caméras sont dans la barre du haut.
- **Quand on demande une pièce, c'est elle qui passe en n° 1** dans la file d'attente.
- **Plus aucune vitesse au-dessus de 1** (approche, dépose échange, dépose poubelle) : jamais essayé.
- **Filtres de forme** (`shape_filter_fails`) : une pièce orange qui a le contour d'un hexagone, une pièce jaune qui a celui d'un cercle,
  ou une pièce rouge à plus de 4 coins sont jugées non conformes (« forme »). Seuils mesurés sur les 16 pièces de la première image
  de chaque jeu MULTI local : toutes restent conformes. Les cas entre les deux (remplissage 0,83 à 0,86) sont acceptés.
- **Menu du terminal réduit à 4 entrées, en couleur, sans ligne de commande affichée** : 1 Lancer la cellule (moteurs, garde-fou,
  recalage des caméras, puis le mode automatique ; une seule question : les étoiles ; le leader n'est jamais demandé), 2 Calibrer les
  caméras, 3 Annoter, 4 Plus. **Enregistrer, Tester un modèle et Données ne sont plus dans le menu** (les commandes `so101 rec`,
  `push`, `test-model`… existent toujours). Les couleurs ne s'activent que sur un vrai terminal.
- **Page refaite selon `DESIGN.md` (style WALL-E)** : les caméras sont l'élément principal (dessus toujours, PC et Paysage au choix
  par interrupteurs, encodées et téléchargées seulement quand on les affiche), la page ne défile plus, seuls les réglages défilent.
  Réglages regroupés (Motion, Grasp, Recognition, Model, Performance), **noms de paramètres en anglais, explication en infobulle**
  (survol et clavier). Tolérance de taille en %, avec l'équivalent en millimètres. Non vérifié avec la session réelle.
- **Hasard par défaut : 0,55** (valeur jugée « beaucoup mieux » sur le bras le 16 novembre) au lieu de 0,8.

### Ajouté
- **La page permet de choisir la pièce** : quatre boutons (étoile, triangle, hexagone, cercle). Le bras prend **une** pièce conforme
  de cette forme (la plus proche), la dépose dans la case de sa forme, puis s'arrête. Aucune pièce de cette forme : la page le dit.
  Marche reste le mode automatique. Contrôle hors matériel (tests) ; pas essayé avec le bras. `POST /request`, `AutoState.request`.

### Corrigé
- **Modes photo : les trois caméras s'ouvrent une par une et le programme dit laquelle ne donne pas d'image** (`open_cameras_checked`).
  Avant, `pc` et `paysage` restaient noires sans explication et seule `dessus` était enregistrée. Cause pas encore établie ; le
  message au lancement dit si c'est un câble, le hub ou une caméra tenue par un autre programme. Non essayé avec les caméras.

### Corrigé
- **Fausses pièces au bout de la pince** : la détection excluait le voisinage du bras avec une position de pince **estimée à la main**
  (0,26 ; -0,10), alors que la pince repose en (0,24 ; -0,155). Des morceaux de pince ou d'ombre, verts, à 0,003-0,02 m de l'axe du
  bras, devenaient des « étoiles non conformes » et le bras allait les jeter. La position de repos vient maintenant de la cinématique
  (`rollout_v2.py`). Vérifié sur les 9 photos guidées de l'étoile : étoile conforme reconnue 9 fois sur 9, à 1-12 mm de la case,
  sans fausse détection (avant : 8 photos sur 9 avec une pièce fantôme).

### Ajouté
- **Page en direct : tous les réglages utiles, avec une infobulle (ⓘ) qui explique chacun.** Nouveaux : **délai pour saisir**
  (10 à 90 s, 30 par défaut ; **il n'existait pas dans la session unique** : un raté n'était jamais déclaré, le bras cherchait
  sans fin), **tolérance de taille** d'une pièce conforme (0,05 à 0,4, 0,2 par défaut), et **la case de chaque forme**
  (étoile, triangle, hexagone, cercle). Les essais par pièce, la tolérance et les cases sont relus à chaque pièce, le délai
  toutes les 0,3 s. Les gains des moteurs et la pince ne sont volontairement pas proposés (risque pour le bras). Contrôle
  hors matériel : page servie, enregistrement des réglages complets vérifié.

### Modifié
- **Une case fixe par forme dans la zone d'échange** (`SHAPE_CASES`) : étoile → case 1-1 (en haut à gauche sur la vue du dessus),
  triangle → 1-2 (en haut à droite), hexagone → 2-1 (en bas à gauche), cercle → 2-2 (en bas à droite). Avant, les cases se
  remplissaient dans l'ordre 1, 2, 3, 4 quelle que soit la forme. Deux pièces de la même forme vont dans la même case.
- **Vitesses de dépose séparées** (panneau en direct) : vers la zone d'échange (0,6 par défaut) et vers la poubelle (0,7), plus lentes
  que les démonstrations ; le retour au repos après un raté suit la vitesse de la case. La vitesse d'approche (prise) garde son réglage.
- **Essais par pièce réglables en direct** (1 à 5, 2 par défaut) : après un raté, le bras revient au repos, regarde de nouveau et réessaie
  jusqu'à ce nombre, puis met la pièce de côté.
- **Photos guidées : seulement l'étoile verte** (menu 4 → 1, `so101 photo --guide etoile`), le modèle reconnaissant bien le reste.

### Ajouté
- **Trois réglages en direct de plus sur la page** (menu 3 → 2, panneau de Tim) : **vitesse du bras** (0,4 à 1,5 ; 1 = vitesse des
  démonstrations ; chaque paquet du modèle, la dépose et le retour au repos sont rejoués plus vite ou plus lentement, ordres
  interpolés dans le temps), **pas joués avant de recalculer** (10 à 50 ; 50 = le paquet entier, moins = le modèle regarde plus
  souvent les caméras) et **seuil de redemande** en asynchrone (0,5 à 0,9 ; 0,7 avant). Prise en compte au prochain calcul ;
  vitesse de la dépose à la prochaine phase. Défauts inchangés (1, 50, 0,7). Pas encore essayés sur le bras.

### Ajouté
- Panneau de réglages sur la page automatique : hasard, références 1/0,8/0,5, étapes de calcul et
  profil proche au prochain calcul ; changement synchrone/asynchrone à la prochaine pièce.
  Demandes et valeurs actives distinctes, GPU/temps de calcul/réserve/rythme affichés, historique local.
  Réglages sans rechargement du modèle ni changement de code, dans la session réelle et le jumeau.

### Corrigé
- Reprise automatique après fermeture à vide : retour au repos vérifié sur les articulations,
  images renouvelées, recherche de la même pièce et nouvelle cible avant le second essai.
  Arrêt si la pièce est absente/ambiguë, le repos non atteint ou deux prises manquées ;
  anciennes commandes invalidées et tentative bornée à 900 pas. Vérifié sans matériel.
- Écritures d'état concurrentes protégées et remplacement de fichier repris en cas de lecture
  Windows simultanée. Prédictions sérialisées lors de chevauchements entre pièces. Requêtes de réglage
  validées et anciennes révisions refusées ; réglage et Marche restent deux actions séparées.
- **Photos guidées pour régler la conformité** (`so101 photo --guide conformes|defauts`, menu 4 → 1 et 2,
  `robot_control/modes/photo_guided.py`) : le programme dit quelle pièce poser sur laquelle des **9 cases** du carré de
  prise (grille dessinée sur la vue du dessus), ESPACE = photo puis case suivante, `n` passe la case, `b` revient, `s` passe
  la série. Conformes : étoile verte, triangle rouge, hexagone jaune, cercle orange. Défauts : plus grande, plus petite,
  autre couleur. Photos dans `photos/guide/<série>/case<k>_…`. Menu 4 → 3 : plusieurs pièces à la fois (`--scene`).
  Les anciennes photos de `photos/` ont été mises à la corbeille à la demande d'Arnaud.

### Modifié
- À la demande de l'équipe : mode automatique à bruit **0,8 par défaut**, modèle step2000 et
  asynchrone conservés, profil progressif désactivé. `--noise-scale 1` revient à la référence.
- Référence du diagnostic corrigée d'après le compte rendu des sessions d'Arnaud : les prises
  réussies étaient asynchrones à bruit 1, aucune référence synchrone réussie établie. Filtres de
  câbles et exclusion temporaire des étoiles conservés. Caméra PC à remettre physiquement en place.

### Modifié
- **Menu remanié (7 entrées)** : 3 = mode automatique (sous-menu : photo de la cellule vide, lancer, lancer avec les étoiles),
  4 = **photos des pièces** (une pièce seule, une scène, annotation), 5 = tester un modèle, 6 = données, 7 = plus. L'ancienne
  entrée « Piloter le robot (choisir la pièce) » n'existait plus : retirée. La photo de la cellule vide est en 3 → 1.
- **Photos de pièces** (`so101 photo`) : formes étoile / triangle / hexagone / cercle ; états `conforme`, `plus_petit`,
  `plus_grand`, `autre_couleur`, `bord_plus_long`, `bord_plus_court` (dossier `photos/<forme>_<état>`). `--scene` démarre en mode scène.
- **Les étoiles (vert) sont ignorées par le mode automatique** pendant la phase de test (`so101 auto --etoiles` les remet).
- **Détection : les câbles ne sont plus des pièces** (une forme dont l'aire est sous la moitié de son enveloppe convexe est écartée).
- Après retour opérateur « plus fluide mais saisit à côté », le mode automatique retrouve le bruit
  habituel **1 par défaut**, sans retirer l'asynchrone ni le filtrage des commandes périmées.
  Référence synchrone et comparaison d'un seul facteur à la fois documentées (rapport 9.3).

### Ajouté
- `so101 auto --near-noise-scale` : profil expérimental désactivé par défaut, réduction progressive
  du bruit près des quatre angles cibles (bornes 20° / 5°), dans la session réelle et le jumeau.
  Aucune détection de hauteur, aucun lissage des ordres, aucun changement de pince ni de poids.
  Réglages conservés dans l'état de session. Tests hors matériel uniquement.

### Corrigé
- Mode automatique : les paquets arrivés après épuisement de la file ne rejouent plus les commandes
  déjà dépassées. Premier paquet et paquets entièrement périmés couverts par des régressions.

### Ajouté
- `so101 auto --noise-scale` : facteur de bruit initial entre 0 et 1, **0,3 par défaut**, **1 pour
  revenir au réglage habituel**, transmis à la session réelle et au jumeau. Modèle et poids inchangés.
  Diagnostic et limites dans `docs/rapport-technique.md` (9.2). Aucun mouvement matériel lancé.
- Fusion du dernier code d'Arnaud avec l'ancien atelier virtuel, toujours accessible via `so101 sim` ;
  nouveau menu d'Arnaud conservé. Documentation du diagnostic v2 intégrée.

### Hors dépôt
- Diagnostic de `smolvla_formes_v2_cible_reg` : poids vérifiés, 17 observations de test, 136 paquets.
  Bruit à 0,3 : irrégularité calculée réduite de 84 %, sans réentraînement ni essai matériel.
  Bug conditionnel de rejeu de commandes périmées reproduit dans le commit distant `94f61d2` ;
  correctif initialement préparé hors Git, puis intégré ci-dessous. Méthode, résultats et limites consignés dans
  `docs/rapport-technique.md` (9.2) et `docs/strategie.md`.

### Corrigé
- Premier essai sur le bras : `KeyError: 17` (un faux marqueur vu par une caméra latérale faisait planter la lecture de la
  scène). On ne garde que les marqueurs de notre disposition (`fit_side_camera`).

### Modifié
- **`so101 auto` sur le bras : un seul processus pour toute la séance** (`robot_control/auto/session.py`,
  `scripts/rollout_v2.py --session`). Avant, chaque pièce relançait LeRobot : le modèle se rechargeait (27 s à chaque
  pièce, 7 min au tout premier lancement). Maintenant le modèle, les caméras et le bras sont chargés une fois ; la page et
  le contrôleur tournent dans le même processus ; entre deux pièces le bras tient sa position de repos.
  **Arrêter** : retour au repos, puis le bras **reste alimenté au repos** (Ctrl+C le relâche).
- **Inférence asynchrone par défaut** (`--inference async`, `robot_control/auto/chunker.py`) : le paquet suivant est calculé
  dans un thread pendant que le bras joue le courant (demandé à 70 % du paquet joué), les deux sont fondus avec `ramp_merge`.
  `--inference sync` garde l'ancien comportement. Testé avec de faux modèles (11 tests) ; **pas encore essayé sur le bras**.

## 2026-11-09

### Ajouté
- **Rerun exploité à fond** (`robot_control/rerun_view/`, `so101 rerun …`, menus 3 et 4). Tout reste sur ce PC.
  Les enregistrements sont seulement lus.
  - **Un épisode en 3D** (`so101 rerun episode STAR_V2 3`, menu 4 → 1) : le bras d'après le URDF, placé par
    `arm_base.json` sur la vraie vue du tapis, avec les zones, la poubelle et les ArUco. Les trois caméras calées sont
    en place, avec leurs images, et la caméra du PC prend la pose mesurée pour cet épisode. Le bras s'affiche aussi
    projeté dans chaque image. Courbes ordre / mesure par articulation, trajet du bout de pince (mesuré et
    commandé), prise et dépôt dans les événements, contrôle qualité dans les propriétés. Environ 7 s par épisode.
  - **Le jumeau à côté du réel** (`--jumeau`, menu 4 → 2) : MuJoCo rejoue les ordres de l'épisode. Le bras simulé
    s'affiche en orange avec son trajet et son écart au vrai bras pour chaque articulation. Ses images sont en
    option (`--images-jumeau 6`), car lentes : environ 1 s par image.
  - **Contrôle qualité de tous les épisodes** (`so101 rerun qualite`, menu 4 → 3) : images perdues, pas de prise,
    saut du leader de plus de 25°, attente de plus de 3 s, durée anormale. Le tableau est écrit dans
    `robot_control_data/rerun/qualite.csv`. Avec `--catalogue`, un fichier Rerun allégé par épisode est créé
    (trajets de la pince, courbes, événements, sans maillages du bras : 94 Mo et 19 s pour les 247 épisodes v2,
    contre 5 Go avec les maillages) dans un catalogue local (`rerun.server`). La liste à revoir est une requête
    sur ce catalogue, et le visionneur connecté ouvre n'importe quel épisode.
  - **Chaque essai du modèle gardé** (question dans `so101 test-model`, `scripts/rollout_rerun.py`). À chaque
    pas : posture, ordre, durée du pas, et les images un pas sur trois. À chaque bloc : les 50 ordres prévus
    (courbe « prévu » et trajet prévu de la pince en 3D) et le temps de calcul. Le fichier prend le résultat
    dans son nom. Pour l’inférence synchrone de SmolVLA ; pas pour RTC (pi0.5).
- `rerun-sdk[datafusion]` (le catalogue en a besoin) dans les dépendances.
- **Données v2 avec posture cible** (`so101 cible NOM`, menu 4 → 5, `robot_control/target/`), à lancer après
  « Préparer » (menu 4 → 4). Le programme écrit les deux jeux de l'expérience décisive (E4) :
  - `so101_NOM_cible_{train,test}` : épisodes coupés 10 images après la prise, état de 10 valeurs (6 articulations, puis
    la posture cible des 4 articulations de position, éq. 9) ;
  - `so101_NOM_coupe_{train,test}` : les mêmes épisodes, coupés de la même façon, avec l'état de 6 valeurs (la base de
    comparaison).

  Les épisodes sans prise sont laissés de côté. La posture cible est celle du bras au moment où la pince tient la pièce.
  Pour 25 % des épisodes d'entraînement (tirés une fois, toujours les mêmes), c'est plutôt la prédiction du traducteur
  ĝ (éq. 10), pour que le modèle tolère ses erreurs.

  Le traducteur est ajusté sur l'entraînement seul et gardé dans `calibration/traducteur_v2.json`. La position de la
  pièce vient de la caméra du dessus, contrôlée par le bout de la pince à la prise ; si les deux sont à plus de 3 cm
  l'une de l'autre, on prend le bout de la pince. Les vidéos ne sont pas recopiées : liens physiques vers les fichiers
  d'origine, qui ne sont que lus.
- **Trajets de dépose par case** (`so101 depose`, menu 4 → 6, `calibration/depose/`) : pour chaque case d'une grille
  posée sur la zone d'échange (2 × 2 par défaut), on garde le trajet de démo qui lâche le plus près du centre de la case
  sans saut du leader, de la prise jusqu'à 1 s après le lâcher. Au départ, `blend_from` raccorde le trajet à la posture
  réelle du bras en 0,5 s. Une case qu'aucune démo n'atteint à 15 mm près est signalée « à enregistrer au leader ».

### Corrigé
- Références des caméras du 9 novembre 13 h 50 abandonnées (noms `pc` / `paysage` échangés, vues différentes du
  montage v2) : retour aux références de la séance v2 du 19 octobre dans `calibration/cameras/`.

- **Retirer des épisodes ratés** (`so101 retirer JEU N…`, menu 2 → x) : une copie sans ces épisodes est écrite et
  relue, puis l'enregistrement va à la corbeille et la copie prend son nom. Les épisodes suivants sont renumérotés et
  l'on peut continuer à enregistrer sous le même nom (vérifié par un test avec `LeRobotDataset.resume`).

- Plan v2 : MULTI réduit à 5 épisodes par forme, **pièce posée sur une autre** seulement (on prend celle du dessus).
  Les pièces côte à côte seront collées dans les images enregistrées (masquage et collage à partir du dataset,
  `robot_control/target/masking.py`) : total 300 épisodes.
- **Masquage à partir du dataset, base** (`robot_control/target/masking.py`). L'image de la cellule vide est la
  médiane, par caméra, des épisodes d'un même bloc : un nouveau bloc commence quand la caméra a bougé de plus de
  1,5 px (corrélation de phase). Les pièces sont trouvées dans la vue de dessus par différence avec la cellule vide, en
  laissant de côté ce qui longe le bras (cinématique directe). Elles sont placées dans les vues de côté par les caméras
  calibrées. L'effacement garde les pixels qui ont changé depuis la première image (le bras qui passe dessus).
  Essayé sur HEX_V2 n° 23 : l'hexagone disparaît des trois vues, au début comme en pleine approche.

- Masquage sur les épisodes MULTI. La cible est la pièce qui a disparu de la vue de dessus à la fin de l'épisode ;
  le bout de la pince à la prise n'est pas assez précis quand les pièces sont à 3 cm l'une de l'autre. On n'efface
  que les pièces encore entièrement en place à la fin et à plus de 6 mm de la cible (éq. 20). Dans les vues de côté,
  la projection désigne la pièce, et c'est l'image qui donne son contour exact ; on n'efface jamais autour de la
  cible. Si la cible est inconnue, on n'efface rien. La vue de dessus ne garde que ce qui est sur le tapis, et le seuil
  de différence passe à 25, pour l'étoile verte.
- Détection de la prise, revenue à la règle du rapport (éq. 23). Une pince qui tient la pièce lit de 5 à 20 %
  d'ouverture (au lieu de 9 à 20 %), avec un ordre de fermeture sous 10 % (au lieu de 2 %), et elle est bloquée au
  moins 3 % plus ouverte que l'ordre. Une étoile prise par une pointe est tenue à 7 ou 8 % (6 des 10 MULTI_STAR_V2,
  et STAR_V2 n° 34). Le leader n'est pas toujours serré à fond : 6 à 9 % dans MULTI_HEX n° 1 et MULTI_TRIANGLE
  n° 5 et 8, où la pièce est tenue à 13 à 15 %. Une pince vide lit 0,5 %. Les 325 épisodes v2 ont maintenant tous
  une prise.
- `so101 retirer` : un fichier de la copie qui ne contient plus aucun épisode est retiré (cas des épisodes ajoutés
  par une reprise d'enregistrement).

- **Copies effacées pour l'entraînement** (`so101 effacer`, `robot_control/target/masked_dataset.py`) :
  `so101_MULTI_*_V2_EFFACE`, où les pièces autres que la cible sont effacées des trois vues, avec le même code que
  pendant les essais (`regions_for`). La caméra du PC et la vue paysage sont recalées à chaque épisode sur les
  marqueurs et le tapis. Une planche avant / après par épisode est écrite dans `robot_control_data/masquage/`.
- **Trajet vers la poubelle** (`so101 depose`, avec POUBELLE_V2) : le trajet de démonstration qui lâche le plus
  près du centre du bac (POUBELLE_V2 n° 12, lâcher à 1 cm du centre).
- **Essai v2 sur le bras** (`so101 test-model`, mode 4, `scripts/rollout_v2.py`, `robot_control/target/trial.py` et
  `live_scene.py`) :
  - au premier pas, la pièce cible est trouvée (pièce vue contre la cellule vide, choisie par la couleur que nomme la
    consigne) et sa posture est donnée par le traducteur ; les autres pièces sont effacées comme à l'entraînement ;
  - l'état reçoit la posture cible si le modèle a été entraîné avec ;
  - dès que la pince tient la pièce (éq. 23, 0,2 s), le modèle n'est plus interrogé et le trajet de la case choisie,
    ou de la poubelle pour « Trash », est rejoué.

  `so101 vide` (menu 3 → 4) photographie la cellule vide avant les essais. Une pièce hors de la zone apprise par le
  traducteur est refusée.

  Contrôlé hors ligne sur MULTI_HEX_V2 n° 6 avec le modèle v1, sans bras : posture cible [39,6 ; 66,4 ; −80,5 ;
  102,4] contre [39,5 ; 64,1 ; −75,3 ; 101,7] en vrai, prise vue au pas 118, trajet de la case 2-2 rejoué jusqu'au
  bout. Sur 16 épisodes MULTI, la cible est trouvée dans 15 cas et le bout de pince visé tombe à 1,8 cm du vrai
  point de saisie (médiane). **Pas encore essayé sur le bras.**

- **Script Runpod : le journal part aussi sur Hugging Face** toutes les 10 minutes et à la fin, dans le dépôt
  privé `<modèle>_journal` : le journal de `lerobot-train` (pertes, `eval_loss`, vitesse), celui des envois et l'état
  du GPU. On peut ainsi relire et diagnostiquer un entraînement sans le pod. Prix de l'A100 mis à jour (1,79 $/h).
- **Recette « SmolVLA régularisé »** (menu 4 → 8). La validation interne de LeRobot (`eval_split=0.1`) met de côté
  les derniers épisodes de chaque consigne (lu dans `lerobot/datasets/factory.py`). Dans nos jeux préparés, ce sont
  les MULTI : le premier entraînement v2 n'en a donc appris qu'environ 2 sur 9 par forme. La nouvelle recette apprend
  tous les épisodes (`eval_split=0`), et la sauvegarde est choisie sur notre propre jeu de test. Elle ajoute un
  weight decay de 0,01 (celui de SmolVLA vaut 1e-10, donc rien). Script : 5 000 étapes, 10 sauvegardes.
- **Choisir une sauvegarde sans la validation de LeRobot** (`scripts/eval_checkpoints.py`, autonome, à lancer sur le
  pod après l'entraînement). Pour chaque sauvegarde, sur `formes_v2_cible_test` (épisodes jamais vus), il calcule la
  perte avec le même bruit pour toutes les sauvegardes, puis l'écart en degrés entre le geste prédit et celui de
  l'opérateur, sur 0,5 s et sur un bloc entier. Le résultat part dans le dépôt `_journal`.
- **Essai d'un modèle dans le jumeau** (`scripts/twin_trial.py`) : bras simulé avec le retard des servos, 3 caméras
  calibrées, posture cible donnée par le traducteur. Il écrit un fichier Rerun (bras en 3D, images, bloc prévu à
  chaque fois, prise) et une planche d'images JPEG à regarder sans Rerun. `twin/model_policy.py` ajoute la posture
  cible à l'état quand le modèle a été entraîné avec.
- **Journaux d'entraînement gardés dans le dépôt** (`entrainements/<modèle>/`, `scripts/fetch_training_journal.py`) :
  journaux de `lerobot-train`, des envois et du GPU, et `resume.md` (vitesse, toutes les `eval_loss`, sauvegardes).
- **Mode automatique** (`so101 auto`, menu 3 ; `robot_control/auto/`, `robot_control/modes/auto_mode.py`). La caméra du
  dessus voit les pièces, une file d'attente choisit la suivante (hors zone d'échange et poubelle, la plus proche du pied
  du bras d'abord), `scripts/rollout_v2.py` la fait prendre et déposer, puis on regarde de nouveau le tapis : la caméra est
  la seule source de vérité. Une pièce conforme va dans les cases de la zone d'échange à tour de rôle, une pièce non
  conforme à la poubelle. Une pièce ratée deux fois est mise de côté (« abandonnée ») pour ne pas bloquer les autres.
  - **La page** (http://127.0.0.1:8765, local, sans bibliothèque externe) : la vue du dessus avec les pièces cerclées
    (vert : conforme, rouge : non conforme, jaune : en cours), la file d'attente, les compteurs, le journal, et deux
    boutons, **Marche** et **Arrêter** (le robot finit la pièce en cours, le bras rentre au repos, puis il attend).
    Elle ne sert à rien d'autre : tout le reste est automatique.
  - **La boucle v2 s'arrête toute seule** : à la fin de la dépose (le bras est revenu au repos) ou après 30 s sans prise (le
    bras rentre au repos en 3 s). `rollout_v2.py` reçoit la position de la pièce (`--target-xy`), la limite de temps
    (`--timeout`) et écrit un fichier de résultat (`--result`). Les trajets de dépose vont maintenant jusqu'à la fin de la
    démonstration : l'opérateur y ramène le bras au repos.
  - **`so101 auto --jumeau [--inference async]`** : le même cycle avec le jumeau à la place du robot (bras simulé, modèle,
    pièces effacées, posture cible, trajet de dépose), sans matériel. Le jumeau connaît ses pièces : il teste la file, le
    modèle et la dépose, pas la détection.
- **Conformité d'une pièce** (`robot_control/target/conformity.py`), à partir de la caméra du dessus seule. Zone vue contre la
  photo de la cellule vide, contour affiné par la couleur de la pièce, pièces qui se touchent séparées par teinte,
  famille de couleur (orange, jaune, vert, rouge ; autre : inconnue), forme (rond, triangle, étoile ; un cercle et un
  hexagone se ressemblent à cette résolution, la couleur les distingue) et aire en mm² contre l'aire mesurée sur les 326
  épisodes (cercle 527, hexagone 458, étoile 332, triangle 322 ; dispersion de ±8 %). Conforme si couleur, forme et taille
  (±20 %) concordent. Sur les épisodes à une pièce : 59/60 hexagones, 55/60 étoiles, 62/63 triangles et 59/64 cercles
  reconnus conformes. Les pièces non conformes se règleront avec les photos (`so101 photo --state defaut_couleur`).
  Seules les pièces de la zone de prise (le carré blanc de gauche, avec une marge : x 0 à 0,26 m, y −0,26 à −0,06 m) comptent :
  les câbles, le bras et les pièces déjà déposées sont ignorés.
  Les traits fins (bord de ruban, câble) ne sont pas des pièces : côté mini 8 px, jamais plus de 3,5 fois plus long que large.
- **Arrêter** (page) : le bras retourne au repos tout de suite (mouvement droit des articulations, 3 s), puis la boucle s'arrête et
  le bras est relâché (les moteurs sont coupés, comme avec Ctrl+C, mais bras replié). Ce n'est pas compté comme un échec de la
  pièce, et le robot ne repart que sur **Marche**. `rollout_v2.py --control` lit le `control.json` de la page toutes les 10 images.
- La file de la page est numérotée dans l'ordre où les pièces seront prises (1 = la plus proche du pied du bras), pas de gauche à droite.
- `docs/outils.md` : les outils d'analyse et de données que lance Claude, sortis du menu.

### Modifié
- **Menu allégé** : 6 entrées (préparer, enregistrer, mode automatique, tester un modèle, données, plus). Les outils
  Rerun / jumeau / préparation des données ne sont plus dans le menu mais dans `docs/outils.md`.

### Corrigé
- **« Préparer » (menu 4 → 4) s'arrêtait au découpage entraînement / test** (`FileNotFoundError` sur
  `meta/episodes/chunk-000/file-001.parquet`). C'était la cause de l'échec de la préparation `formes_v2` du
  9 novembre. HEX_V2 a été enregistré en deux séances : ses métadonnées d'épisodes sont réparties sur deux fichiers.
  La fusion de LeRobot 0.6.1 les regroupe dans un seul fichier, mais garde pour chaque épisode le numéro de fichier
  d'origine. `fix_episode_file_columns` fait pointer chaque épisode vers le fichier où il est vraiment.

### Hors dépôt
- **Cycle automatique complet dans le jumeau** (`smolvla_formes_v2_cible`, trois pièces : cercle, triangle, hexagone, posées
  dans la zone de prise) : les trois sont prises puis déposées dans trois cases différentes de la zone d'échange, sans
  échec, avec les deux autres pièces effacées à chaque prise. Synchrone : 13 à 16 s par pièce (prise vers le pas 175 à 234).
  Asynchrone : prises plus tôt (pas 131 à 184), mêmes dépôts. Le temps de calcul réel du modèle et les à-coups n'y sont pas
  mesurés : c'est la boucle, pas la fluidité.
- **Le modèle v2 dans le jumeau, sans le bras** (`smolvla_formes_v2_cible`, final) : cercle en (0,115 ; −0,165) pris en
  4,0 s, bout de pince à 1,0 cm de la pièce ; hexagone en (0,080 ; −0,200) pris en 5,8 s, à 0,2 cm. Après la prise,
  le modèle n'a rien appris (les épisodes sont coupés) : sur le bras, c'est le trajet de dépose qui prend le relais.
  Sur le jeu de test (une image sur 200, sur ce PC) : perte 0,319, écart du geste sur 0,5 s de 2,4° à la base,
  3,5° à l'épaule et 4,0° au coude.
- **Premier entraînement v2** (`smolvla_formes_v2_cible`, Runpod L40S, pod `zqziry651ess4o`, démarré à 11:14 UTC le
  12 novembre). 0,85 s par étape, mémoire 20 Go, 74 images/s. `eval_loss` : 0,272 (400), 0,252 (1 600),
  **0,250 (2 000)**, 0,302 (2 800), 0,260 (3 200), 0,298 (4 400). Elle remonte alors que la perte d'entraînement
  descend à 0,08, mais elle est mesurée surtout sur les MULTI que ce modèle n'a pas appris (voir la recette
  régularisée).
- **Données v2 prêtes à entraîner** (sur ce PC). `formes_v2` est préparé à partir de CERCLE, HEX, STAR, TRIANGLE,
  POUBELLE et des 4 MULTI effacés : 326 épisodes, 294 pour l'entraînement et 32 pour le test. Quatre jeux en sont
  tirés : `formes_v2_cible_{train,test}` (état de 10 valeurs) et `formes_v2_coupe_{train,test}` (6 valeurs). Côté
  entraînement : 51 352 images après la coupe, 3,5 Go à envoyer pour chacun des deux jeux, car les vidéos complètes
  partent. Traducteur `calibration/traducteur_v2.json` : degré 2, 294 saisies, erreur sur des zones jamais vues
  1,6° (base), 5,3° (épaule), 7,9° (coude), 7,8° (poignet). 74 épisodes d'entraînement sur 294 reçoivent sa
  posture.
- Copies effacées des 4 jeux MULTI : la cible est trouvée dans 37 épisodes sur 40 (rien n'est effacé dans les 3
  autres), 91 pièces effacées. Les vues du dessus et du PC sont propres. Dans la vue paysage, une pièce qui recouvre
  la cible à l'image reste en partie, parce qu'on protège la cible.
- MULTI enregistré (10 épisodes par forme, pièces côte à côte, souvent collées, pas empilées).
- POUBELLE_V2 : 39 épisodes. L'ancien n° 4 est retiré (pince fermée à vide). L'ancien n° 10, retiré par erreur à
  cause de l'ancienne règle de prise, a été remis en recopiant la version à 39 épisodes de la corbeille. Les 6
  épisodes MULTI enregistrés là par erreur sont retirés.
- Jeux v1 locaux (CERCLE_1, HEX_1, STAR_2, TRIANGLE_1, 5,6 Go) mis à la corbeille après avoir vérifié qu'ils sont sur
  Hugging Face avec le même nombre d'épisodes et d'images.
- La préparation `formes_v2` (menu 4 → 4) s'est arrêtée en route (dossier `_prep_formes_v2` incomplet). Elle est à
  relancer quand POUBELLE et MULTI seront enregistrés.
- Contrôle qualité des 247 épisodes v2 de ce PC (CERCLE 64, HEX 60, STAR 60, TRIANGLE 63) : aucune image perdue,
  aucun saut du leader. Un seul épisode à revoir, **STAR_V2 n° 34** (pas de prise détectée : la pince s'est fermée
  presque à fond, de 0,5 à 8 %, alors qu'une étoile tenue reste vers 9 à 20 %). La pièce a sans doute été manquée.
- **Traducteur ĝ sur les jeux v2** (HEX, STAR, TRIANGLE : 182 saisies ; CERCLE_V2 était à la corbeille de ce PC
  après son envoi). Positions de la pièce en mètres dans le repère ArUco ; erreur moyenne sur des zones du tapis
  jamais vues (9 zones, chacune prédite par les autres) :

  | Degré | Base | Épaule | Coude | Flexion du poignet |
  |---|---:|---:|---:|---:|
  | 2 | 2,0° | 4,4° | 6,7° | 7,8° |
  | 3 | 2,5° | 8,8° | 10,7° | 10,4° |

  Pour comparaison, deux positions à 3 cm d'écart diffèrent de 6,5° à la base, 10 à 11° à l'épaule, 15° au coude et
  5 à 7° au poignet. Le degré 2 est retenu : la base, l'épaule et le coude distinguent deux pièces voisines, pas la
  flexion du poignet.
- Trajets de dépose tirés des 246 démos v2 (CERCLE_V2 restauré compris), grille 2 × 2 retenue : les 4 cases sont
  atteintes à 2 à 5 mm près. Sans le cercle, la case 2-2 (en bas à droite) ne l'était pas (44 mm).
- Chaîne v2 essayée de bout en bout sur des copies liées de HEX_V2 (entraînement) et TRIANGLE_V2 (test) : 60 épisodes,
  10 530 images au lieu de 19 792 après la coupe, état de 10 valeurs, images lues par LeRobot.
- **Pas d'entraînement SmolVLA sur le jeu « cible »**, fait sur ce PC à partir de `smolvla_formes_v1` (les poids de
  `smolvla_base` ne sont pas sur ce PC, le wifi était trop lent pour les télécharger). La perte passe de 0,43 à 0,35 en
  deux pas et `state_proj` (960 × 32) apprend sur les 10 valeurs. SmolVLA complète l'état par des zéros jusqu'à 32
  valeurs, mais sa configuration (comme celle de `smolvla_base`) annonce toujours un état de 6 valeurs.
  **Attention aux essais :** un modèle « cible » lancé avec `lerobot-rollout` ne reçoit que les 6 valeurs du bras, et
  la cible est remplacée par des zéros sans aucun message. Il faudra l'essayer avec notre propre boucle, qui ajoute
  ĝ(p\*) à l'état (à écrire).
- Accroche de l'essai contrôlée hors ligne, sans le bras : `smolvla_formes_v1` sur 60 images de CERCLE_V2 n° 3 donne
  2 blocs de 50 ordres, en degrés comme les vrais ordres, le 2e calculé en 0,43 s. Pas encore essayé sur le bras.

### Modifié
- Menu 4 renuméroté : 1 et 2 Rerun, 3 qualité, 4 préparer, 5 posture cible, 6 trajets de dépose, 7 envoyer,
  8 commandes d'entraînement, 9 diagnostic. Menu 3 → 3 : revoir un essai.
- Jumeau : les cartes de distorsion de l'objectif sont calculées une fois par caméra, plus à chaque image
  (`twin/fit.py`, 70 ms gagnés par image simulée).

## 2026-10-23

### Ajouté
- **Jumeau numérique, étape 1 : les trois caméras calées** (`robot_control/twin/`, `scripts/calibrate_twin.py`,
  résultat dans `calibration/twin/cameras.json`). Sans damier : les 4 ArUco (48 mm, corrigé plus bas) et la hauteur de la caméra du
  dessus (82,6 cm) donnent l'échelle ; la vue du dessus sert de plan métrique du tapis (1 px = 1 mm) pour caler la
  focale, la distorsion et la pose des deux caméras latérales sur des milliers de points du quadrillage. Sur 50
  séries d'images des jeux v2 : dessus 0,15 px d'erreur sur les marqueurs ; vue basse fixe (`paysage`, f ≈ 709 px) dont
  le centre varie de 0,2 à 1,3 mm ; caméra du PC (`pc`, f ≈ 549 px) dont la pose bougée exprès est gardée par épisode
  (`moved_poses`). Contrôle indépendant fait une fois à la main : le cylindre orange triangulé depuis les 3 vues se
  reprojette à 0,1 à 0,9 px.
- **Page web du jumeau** (`scripts/twin_viewer.py`, `robot_control/twin/web/`) : scène 3D (tapis, ArUco, bras SO-101 d'après
  le URDF, 3 caméras calées), les 3 vues réelles d'un épisode avec le jumeau en transparence (distorsion de l'objectif
  reproduite), lecture de l'épisode, bras plein = position mesurée et bras fantôme = ordre du leader, curseurs de la
  pose du pied du bras et des articulations. Serveur local (127.0.0.1) ; three.js chargé depuis un CDN.
  `scripts/export_twin_episode.py DATASET ÉPISODE...` prépare les épisodes (hors Git).
- **Échelle du monde corrigée de 4 %** : un gros carré du tapis fait 5 cm (le fabricant imprime la grille au millimètre) et
  mesurait 52 mm dans la première calibration. Les ArUco imprimés à partir du PDF de 50 mm mesurent donc 48 mm
  (`MARKER_SIDE_M`) et la caméra du dessus est à 82,6 cm, pas 86 (`--height`). `scripts/calibrate_twin.py` mesure maintenant
  le pas du quadrillage sur la vue métrique (9,96 mm après correction, attendu 10) pour que cet écart se voie tout de suite.
  Les calibrations des caméras et du bras ont été refaites dans cette échelle.
- **Bras calé dans le jumeau** (`scripts/fit_arm_pose.py`, `robot_control/twin/grasps.py`, `calibration/twin/arm_base.json`) :
  à chaque saisie et chaque dépôt (détectés par le signal de la pince), le bout de la pince doit être sur la pièce, dont la
  position est vue par la caméra du dessus. 181 saisies des 4 formes (363 points) fixent la pose du pied du bras
  (x 0,270 m, y 0,035 m, cap −96,5°), le décalage entre le zéro des angles LeRobot et celui du modèle 3D (poignet −12°,
  coude +2,3°, épaule +3,6°, pan et roulis ≈ 0) et le point d'outil. Erreur du bout de pince : 23 mm avant, 10 mm après ;
  8,2 mm sur le triangle, non utilisé pour l'ajustement. Le décalage du poignet dépend de l'échelle du monde : il valait −18°
  avec l'échelle fausse. Contrôle indépendant dans les caméras latérales (32 saisies du
  cercle) : écart du bout de pince projeté à la pièce orange, médiane 25 → 12 px dans `pc` et 15,5 → 6,9 px dans
  `paysage`, environ 6 mm. Une silhouette vue du dessus ne voit pas ces erreurs de hauteur : `scripts/fit_arm_base.py`
  (silhouette, `arm_base_silhouette.json`) reste comme recoupement de la position et du cap.
- **Ouverture de la pince** : 1,32° par % (amplitude de 132° de la calibration) avec le zéro à −8° ; le cylindre (29 mm,
  tenu à 14,4 %) tombe entre des mâchoires écartées de 29 mm sur le modèle. L'ancien réglage (110° sur 100 %) serrait les
  mâchoires d'environ 8 mm.
- **Cellule v2 entièrement en 3D** (`calibration/twin/scene.json`, `robot_control/twin/scene.py`) : tapis (610 × 448 mm) avec
  sa grille dessinée au pas de 10 mm et lignes majeures tous les 5 cm, 9 bandes blanches, 4 ArUco de 48 mm dans leur
  bordure blanche (textures générées, relues par le détecteur dans les tests), table, boîte blanche ouverte
  (120 × 84 × 60 mm, hauteur triangulée avec la vue basse) et les 4 pièces (cercle 29 mm ; hexagone, triangle et étoile
  dimensionnés d'après leur surface vue du dessus ; épaisseur 13,4 mm supposée la même pour toutes). Le même fichier sera
  lu par la page et, plus tard, par le simulateur. La page rejoue la saisie : la pièce est à sa position de départ, suit le
  bout de la pince entre la saisie et le dépôt, puis reste à sa position d'arrivée (le bout de pince de la page tombe à
  7–11 mm de la pièce, comme l'ajustement). Case « scène simulée complète dans les caméras » pour comparer au réel, case
  « photo du tapis » pour comparer le tapis simulé à la photo. Couleurs réglées pour approcher les moyennes de la vue du
  dessus (tapis ~104/126/106 simulé contre 112/133/121 réel : encore un peu plus sombre et plus jaune). Pas encore
  modélisés : rapporteurs et chiffres du tapis, trou de la boîte, pièce de poubelle, fond de la salle.
- **Simulateur du jumeau : essayer le modèle ou le bras sans le bras** (`robot_control/twin/sim.py`, `dynamics.py`, `rollout.py`,
  `model_policy.py`, `scripts/sim_rollout.py`). MuJoCo rend les 3 caméras calibrées (distorsion de l'objectif comprise) ; les ArUco
  rendus retombent à 0,3 px (dessus) et 0,7 px (caméras latérales) des positions de la calibration. Le bras suit les ordres
  comme le vrai : un premier ordre par articulation, mesuré sur les 64 enregistrements du cercle (erreur par pas 0,15–0,5°
  contre 0,9–1,9° si le bras copiait l'ordre). La saisie est une règle, pas de la physique : la pince prend la pièce quand
  elle se ferme dessus (ouverture proche de la largeur de la pièce, bout de pince à moins de 25 mm), la porte, la lâche
  quand elle s'ouvre. `ChunkScheduler` reproduit la chronologie des vrais essais (latence du modèle mesurée, synchrone ou
  asynchrone avec fondu). Réussite = pièce posée dans la zone d'échange.
  **Vérification** : `scripts/sim_rollout.py replay` rejoue les ordres réels de l'opérateur : 39 épisodes sur 44 réussis (cercle
  10/11, hexagone 11/12, étoile 7/9, triangle 11/12), bras à 0,9–1,2° près. Les échecs viennent surtout d'un bout de pince à plus
  de 25 mm de la pièce à la fermeture (précision de la calibration, ~10 mm). Premier essai du modèle `smolvla_formes_v1` en boucle
  fermée (async, bruit ×0,3, latence 0,47 s mesurée) : la boucle tourne et l'épisode s'ouvre dans la page, échec attendu (ce modèle
  a été entraîné sur l'ancien montage de caméras). **Aucun modèle v2 n'a encore été essayé** : il n'est pas encore entraîné.
- **Rendu moins « propre » : fonds réels + réglage du bras** (`robot_control/twin/plates.py`, `look.py`, `scripts/build_plates.py`,
  `fit_camera_look.py`, `measure_realism.py`, `calibration/twin/look.json`). Une caméra fixe voit la même cellule à chaque image ;
  la médiane de chaque pixel là où le bras et la pièce ne sont pas (masques tirés du simulateur) donne une photo de la cellule
  vide : mur, câbles, rapporteurs et chiffres du tapis, carton de la boîte, bruit et compression de la caméra. Le simulateur ne
  dessine plus que le bras et la pièce par-dessus. Sur le bras, un gain de couleur et un flou mesurés par caméra (dessus : gain
  0,88, flou 1,2 px, le gradient des bords passe de 188 à 141 comme le réel). Similarité des représentations visuelles de
  SmolVLA entre une vraie image et son jumeau (50 images par caméra) : simulation seule 0,976 / 0,970, avec fonds réels
  0,991 / 0,991, deux vraies images voisines 0,997 / 0,998. Les fonds sont régénérés par `scripts/build_plates.py`
  (`robot_control_data/twin_plates/`, hors Git) ; la caméra du PC (bougée exprès) prend la pose de l'épisode qui a servi au fond.
- Bibliothèque 3D : extra `twin` (MuJoCo) ; modèle du SO-101 (dépôt public SO-ARM100) dans
  `robot_control_data/so101_model_src/` (hors Git).

- **Asynchrone amélioré** : client `scripts/robot_client_ramp.py` qui fond l'ancien paquet dans le nouveau (fondu
  linéaire sur le recouvrement) au lieu de la fusion fixe 0,3 / 0,7 de LeRobot ; seuil de demande du paquet suivant 0,7
  (à 0,5 la file se vide) ; bruit de départ 0,3 par défaut. `scripts/replay_async.py` rejoue la logique du client avec le
  vrai modèle sans le bras : plus grand pas 43,7° (LeRobot) → 9,0°, secousse 1,81 → 0,31 (opérateur 0,24). **Pas
  essayé sur le bras.** Mesures dans `docs/entrainement-runpod.md` §5.

### Corrigé
- `robot_control/modes/workflows.py` ne compilait pas (chaîne coupée par un retour à la ligne, commit `0eb4d56`) :
  `so101 test-model` ne démarrait pas. Nouveau test qui compile tous les fichiers de `robot_control/` et `scripts/`.

### Corrigé
- **Scène : le quadrillage ne couvre que le rectangle bordé par les ArUco** (collés dans les angles, vérifié sur la vraie image :
  autour, le tapis est uni) ; avant, la grille allait jusqu'au bord du tapis. **Zones définies par les lignes, pas par le ruban**
  (`zones` de `scene.json`) : la prise est le carré de 15 × 15 cm et l'échange le carré de 10 × 10 cm bordés par les lignes
  majeures du quadrillage ; le ruban du carré de gauche est collé juste à l'extérieur, celui de droite est un repère approximatif
  (décalé de ~17 mm en y). Les zones sont tracées en cyan et magenta dans la vue 3D.
- Hauteurs des couches (tapis, ruban, marqueurs) ramenées à 0,1–0,5 mm : à 1,2 mm, la parallaxe décalait les marqueurs de ~2 px
  dans les caméras basses.
- **Page du jumeau : ancienne pose du pied du bras mémorisée dans le navigateur.** La première version de la page enregistrait la
  pose au chargement (−90°, avant calibrage) et la laissait passer par-dessus la pose calibrée : le bout de pince tombait à
  54 mm de la pièce au lieu de 11 mm (mesuré en réinjectant l'ancienne valeur), d'où des mâchoires décalées de plusieurs
  centimètres. L'ancienne clé est purgée ; une pose réglée à la main n'est mémorisée que si on bouge un curseur ; la page
  indique « calibrée » ou « réglée à la main » et un bouton « ↺ calibrée » revient à la pose de `arm_base.json`.
- Page du jumeau : quand la caméra du dessus ne retrouve pas la pièce (6 épisodes sur 9 à l'arrivée : les caméras surexposent
  et l'hexagone ou l'étoile deviennent presque blancs), la pièce restait à l'origine, sur l'ArUco 0. Sa position est
  maintenant déduite du bout de pince à la saisie ou au dépôt et l'écran l'indique (« pièce estimée »). Les 9 épisodes
  exportés ont été rechargés un par un : aucune erreur, aucune image manquante, bout de pince à 0–14 mm de la pièce.

### Modifié
- `logs/` (journaux du serveur asynchrone) ignoré par Git.

### Hors dépôt
- Nettoyage (corbeille) : copie du dépôt SO-ARM100 réduite à `Simulation/` (350 → 23 Mo : sans `.git`, CAD, STL, médias ;
  `git clone https://github.com/TheRobotStudio/SO-ARM100` la refait), 5 épisodes exportés de test supprimés (242 → 115 Mo,
  `scripts/export_twin_episode.py` les régénère), fichiers XML de rendu générés, `logs/`. Paquets installés dans le venv :
  `grpcio` (extra `async`), `mujoco` (extra `twin`) et leurs dépendances (matplotlib, glfw, pyopengl, absl-py, etils…).

## 2026-10-20

### Ajouté
- **Atelier virtuel MuJoCo** : menu 6 / `so101 sim`, SO-101 officiel à une révision fixe, table, quatre
  formes, poubelle, trois caméras virtuelles. Lecture des commandes ou réponse mécanique simulée,
  pause, ralenti, image par image, pilotage clavier, comparaison de modèles sur observations réelles
  et essai exploratoire en boucle fermée sur images de synthèse. Aucun matériel physique utilisé.
- Extra d'installation `sim` (MuJoCo 3.16.0), installation explicite des maillages (`--install`),
  import d'une banque depuis des enregistrements locaux (`--import-dataset`), comparaison complète
  (`--benchmark`) et vérification sans interface avec quatre rendus (`--headless`).

### Corrigé
- Atelier virtuel : base tournée de −90° pour aligner la pince avec les zones, poubelle éloignée
  de la prise, lecture de l'épisode complet (312 images / 10,4 s) plutôt que d'un extrait de 1,67 s,
  barre de lecture, dernière posture et relance corrigées. Comparaison des trois réglages sur tout
  le cycle avec les observations enregistrées. Contacts des doigts simplifiés et solveur de frottement
  corrigés ; la démonstration de référence soulève et dépose le cercle en physique, sans attache artificielle.
- Les tests sont cherchés uniquement dans `tests/`, pour ne pas collecter ceux des bibliothèques
  téléchargées dans les résultats ignorés par Git.

### Hors dépôt
- Diagnostic des sauvegardes SmolVLA v1 `step7100` et `step5680`, téléchargées en lecture seule et
  vérifiées par empreinte : commandes irrégulières sur 16 observations réelles du cercle. Réduire le
  bruit initial atténue fortement les allers-retours ; bruit nul testé hors matériel uniquement.
- MuJoCo installé sur le PC de Tim ; modèle CAD et banque d'observations dans `robot_control_data/simulation/`,
  poids, mesures et résultats dans `outputs/`. Aucun entraînement, envoi ou mouvement du vrai bras.

### Ajouté
- `so101 diagnose-training <journal>` (menu Données et entraînement, 5) : lit le journal de `lerobot-train`, donne
  la meilleure étape de validation, détecte sur-apprentissage, plateau ou courbe encore descendante, et nomme la
  sauvegarde à tester en premier.
- `scripts/diagnose_model.py` : mesure un modèle sans le bras (erreur, dispersion entre départs aléatoires,
  rugosité, saut entre paquets, `--noise-scale` pour diviser le bruit). Premières mesures dans
  `docs/entrainement-runpod.md` §5 : le hasard explique les secousses dans un paquet, pas le saut entre paquets.
- **Mode asynchrone** pour SmolVLA (`so101 test-model`, mode 3) : serveur de politique + client LeRobot, paquets
  fondus, bruit de départ réglable (`scripts/policy_server.py`). Demande `grpcio` (extra `async` du projet) ;
  commandes testées, **pas essayé sur le bras**.

### Modifié
- **Consignes courtes, dans le style de SmolVLA** (moins de 30 caractères, verbe d'abord) : « Pick the yellow
  hexagon », « Pick the red triangle », « Trash the defective piece »… La préparation les écrit sur la copie ;
  les enregistrements ne sont pas touchés.
- Recette SmolVLA : **14 passages** (≈ 20 000 étapes, comme le blog) au lieu de 5, **10 sauvegardes** au lieu de 5 ;
  le nombre de passages se choisit dans `so101 train-commands`.

### Corrigé
- **Noms de caméras échangés dans les enregistrements du 19 octobre** : la caméra près du PC (celle qu'on bouge
  exprès pour la robustesse) était enregistrée sous `paysage`, et la vue basse fixe sous `pc`. La préparation
  (`so101 prepare`) échange maintenant les deux noms sur la copie des jeux `CERCLE_V2`, `HEX_V2`, `STAR_V2` et
  `TRIANGLE_V2` ; les enregistrements d'origine ne sont pas touchés. Les prochains enregistrements doivent
  porter les bons noms (menu 5 → 2 → 3).
- Images de référence `pc.jpg` et `paysage.jpg` échangées (`calibration/cameras/`), descriptions des vues
  corrigées : `pc` = la caméra qu'on bouge exprès, `paysage` = la vue basse fixe.

## 2026-10-19

### Modifié
- **Caméras renommées pour la v2** : `dessus` (vue de dessus), `pc` (caméra près du PC), `paysage` (vue
  basse), toutes à gauche du tapis ; elles deviennent camera1, camera2, camera3 pour SmolVLA. La v1
  utilisait `globale`, `gauche`, `droite` : ses modèles ne se testent plus tels quels.
- Nouvelles images de référence des caméras (`calibration/cameras/`), prises dans le montage v2 en 16:9.

### Corrigé
- Un jeu de données créé par une session interrompue (pas encore de vidéo) passait en AV1 : sauvegarde de
  ~15 s par épisode au lieu de ~0,1 s. Il garde maintenant l'encodage rapide (H.264 pendant l'épisode).
- Le menu lance chaque commande dans un processus séparé : une commande arrêtée sur une erreur pouvait
  garder le port du bras ouvert (« Impossible d'ouvrir le port COM7 » jusqu'à la fermeture du menu).

## 2026-10-18

### Ajouté
- `scripts/aruco_sheet.py` : planche de marqueurs ArUco (4x4, id 0 à 3, 50 mm) dans un carré blanc de 8 mm
  avec un trait de découpe, pour les 4 coins du tapis (`calibration/aruco/aruco_4x4_ids0-3_50mm.pdf`). Les
  marqueurs de 40 mm découpés au ras du noir n'étaient pas détectés sur le tapis vert foncé.
- **Plan d'enregistrement v2** (`robot_control/modes/plan.py`) : 4 formes × 60 épisodes (90 au départ, ramené à 60 le 19 octobre), 40 non
  conformes, 4 × 10 pièces collées ou empilées (320), avec le nombre d'épisodes déjà enregistrés sur ce PC.

### Modifié
- **Menu simplifié** : 1 Préparer la séance (moteurs des deux bras, garde-fou, recalage des caméras, arrêt
  à la première erreur), 2 Enregistrer (plan v2), 3 Tester un modèle, 4 Données, 5 Plus (téléopération,
  caméras, vision, installation, tests moteurs, réglages avancés).
- **Caméras en 640 × 360 (16:9)** pour l'enregistrement, les tests, les photos et le recalage
  (`config.CAMERA_WIDTH/HEIGHT`) : en 640 × 480, nos caméras coupent les côtés de l'image. Les modèles v1
  (640 × 480) ne sont plus testables tels quels.
- Docs : stratégie, rapport (§2, §4.6, §7, §8), v1 (§7 résultats du 16 octobre), séance du 19 octobre
  réécrite pour le montage v2 et l'enregistrement complet.

### Hors dépôt
- 16 octobre, test de `smolvla_formes_v1` sur le bras (cercle) : dépose bonne, prise qui tâtonne (une
  dizaine d'essais), caméra globale décalée de 25 à 40 px et tournée de 3 à 4°. Décision : tout
  réenregistrer dans un nouveau montage (caméra de dessus, caméra de côté, 3e au poignet ou vers la zone
  d'échange).

## 2026-10-16

### Modifié
- `so101 test-model` : SmolVLA tourne sans RTC (inférence synchrone). Avec RTC, le bras saccadait à chaque
  changement de paquet (horizon 10, et pire avec 30).

### Corrigé
- `so101 test-model` (menu 6 → 1) proposait par défaut `Wall-E-Romo/act_formes_v1`, qui n'existe pas :
  le modèle proposé est maintenant `Wall-E-Romo/smolvla_formes_v1`.

## 2026-10-14

### Modifié
- Choix de la cible automatique par **file d'attente** (rapport §5.3, éq. 6 ; stratégie §3) : ordre de
  départ (non conformes puis conformes, du plus proche au plus loin), appariement d'une image à l'autre
  (1 à 2 cm, même forme et couleur), nouvelles pièces en fin de file, pièce refusée remise en fin de file,
  signalée après trois refus. Le choix manuel ne sert qu'aux tests.
- Tableau blanc : nouveau tableau 9 « Notre démarche, de bout en bout » (voir, choisir, gommer sur les
  3 caméras OU donner la posture cible, saisir, vérifier, déposer), les deux chemins s'allumant tour à
  tour ; tableau de la gomme précisé (3 caméras, sans réentraîner). Emoji retiré du rapport technique.
- Le masquage et la posture cible se partagent les scènes (rapport §5.8, stratégie §3) : pièces séparées,
  même identiques, effacées **sur les 3 caméras**, sans réentraîner ; posture cible pour les pièces
  collées, empilées, ou identiques et proches. Le réentraînement de la v2 sert d'abord au nouveau montage
  et aux positions extrêmes. Le traducteur reste valable tant que la calibration du bras et la position
  du pied du bras sur le tapis ne changent pas.
- Tous les documents décrivent maintenant **la v2 seule** : rapport technique réécrit (politique
  conditionnée sur la posture cible donnée par le traducteur ; postures d'entraînement déduites du signal
  de la pince, comme le relabelling a posteriori ; distracteurs ajoutés ; vérification, « pas là » pour
  contrôler que l'image est utilisée, abstention ; nouvelles références : imitation conditionnée par un
  but, HER ; premier essai T8 comme motivation ; expériences E0 à E7), figure, stratégie, défi des
  3 singes (partie 2 : « lui montrer la position de son bras ») et tableau blanc (tableaux 5 à 8 :
  traducteur, posture cible, vérification, nombre de gestes).

### Décidé
- **Plan principal de la v2 : apprendre à SmolVLA à lire la cible** (idée d'Arnaud). Le traducteur
  convertit la position de la pièce (vision + ArUco) en posture de saisie cible, ajoutée à l'état du
  robot (6 + 4 valeurs, SmolVLA en accepte 32 et entraîne la couche qui les lit). Postures cibles
  d'entraînement tirées du signal de la pince ; scènes où la cible est indispensable (épisodes à
  plusieurs pièces, pièces collées dans les images) ; comparaison v2 avec et sans cible (E8). La sélection
  de 3-Monkeys reste pour le modèle v1 et comme garde-fou. Rapport §8, stratégie §6.

## 2026-10-13

### Ajouté
- `scripts/t8_propositions.py` (+ tests) : test T8, bras immobile. Prend la zone vide puis la scène avec
  les caméras, trouve les pièces, tire K propositions de SmolVLA depuis le repos et compte vers quelle
  pièce chacune progresse (traducteur `calibration/traducteur_cercle.json`, exporté par
  `scripts/traducteur_saisie.py --export`) ; recommence en effaçant chaque pièce. Modes sans caméra :
  `--test-enregistrement`, `--test-deux` (scène à 2 cercles fabriquée).
- Premier essai sur 3 scènes fabriquées : les 32 propositions vont toutes vers la même pièce (μ = 0),
  mais le premier paquet est un mouvement commun qui n'atteint encore aucune pièce : non concluant, à
  refaire sur le robot en mouvement (rapport §7).
- Plan de la v2 (`docs/seance-2026-10-19.md`) : tests de v1 d'abord, puis ArUco, puis ≈ 345 épisodes
  (60 par forme pour l'hexagone, l'étoile et le triangle, 25 positions extrêmes pour le cercle, 80 à
  plusieurs pièces, 60 non conformes), formes mélangées et micro-variations des caméras tous les 10
  épisodes ; trajets de dépose, calibration du traducteur, photos YOLO.
- `scripts/traducteur_saisie.py` (+ tests) : extrait de chaque démonstration la position de la pièce et la
  posture de saisie (instant où la pince se ferme sur la pièce, lu sur le moteur de la pince), puis teste
  le traducteur position → posture sur des positions jamais vues. Résultat : erreur sur la base de 1,7°
  pour le cercle (7,9° entre positions voisines) et 4,1° pour les trois autres formes (6,4°).

### Modifié
- **Montage de référence = celui du cercle.** Images de référence des caméras (`calibration/cameras/`)
  remplacées par `CERCLE_1`, épisode 0 (elles venaient de `TRIANGLE_1`). `v1.md` §8 : la vue globale du
  5 octobre est mal cadrée (zone coupée au bord, bras trop présent) ; le cercle est le meilleur jeu.
- Rapport technique et stratégie refondus après la discussion avec ChatGPT : le problème est posé comme
  une communication entre deux intelligences (vision et SmolVLA) ; quatre canaux (voir, choisir,
  accepter, corriger) ; sélection par la **progression** vers la cible plutôt que la posture en fin de
  paquet ; regroupement des propositions par destination ; règle d'**abstention** ; masquage progressif
  et cohérence entre versions de l'image ; contrôle de sécurité sur la scène réelle ; contrôle en boucle
  fermée par stéréovision (caméras gauche et droite, pour la hauteur) ; correction bornée ; traducteur
  validé hors ligne (section 6.3) ; cartes de préférences et de compétences ; SmolVLA démarre toujours
  du repos. Figure et numéros d'équations mis à jour.
- Séance du 19 octobre : plusieurs pièces ramenées à 40 épisodes au total (pièces collées et empilées,
  le masquage gère les séparées), non conformes à 40 ; table vide prise par les caméras ; test T8 (32 propositions face à 2 pièces, sans faire bouger le bras) et carte de
  réussite par position.

## 2026-10-12

### Documentation refaite
- `docs/tableau/tableau-3-singes.html` : tableau blanc animé (three.js), 8 tableaux qui vulgarisent les formules
  du rapport (pile ou face, pixels → cm, conformité, gomme, propositions, carte de saisie, score et « pas
  là », nombre d'essais interactif).
- Problème reformulé partout : « comment le bras va-t-il chercher la pièce choisie quand il y en a
  plusieurs ? » ; les pièces identiques n'en sont que le cas le plus difficile.
- `strategie.md` (document du professeur) alignée sur le rapport : quatre idées sourcées (masquage,
  sélection, point cible, contraste), ce qui est à nous (la carte de saisie), masquage en premier.
- Rapport technique : positionnement revu après recherche. Le contraste avec un objet effacé existe déjà
  sans entraînement (PCD, ICLR 2026) et le guidage vers un point issu de la perception aussi (OmniGuide,
  2026) ; ajout de TACO, Guided Action Flow et DynaGuide. Notre apport est l'assemblage pour une instance
  parmi des objets identiques et la carte de saisie apprise. Le masquage est intégré en premier mécanisme
  (pièces séparées), la sélection et le contraste prennent le relais pour les pièces collées ou empilées ;
  expérience E7 ajoutée. Formules du texte écrites en caractères simples, tirets longs retirés des docs.
- **3-Monkeys** (nom de travail) : le problème et notre méthode racontés avec trois singes qui n'ont
  chacun qu'un talent (🙈 la vision voit, 🙊 l'orchestrateur décide, 🙉 le bras obéit). Ajoutés à
  `strategie.md` ; `rapport-technique.md` réécrit comme un article scientifique, sans emoji ni schéma
  Mermaid : résumé, introduction, borne $1/n$ sans canal de désignation (proposition 1), travaux connexes
  rédigés (ITPS, V-GPS, TAG, masquage, RTC) et rapportés à notre cas, méthode en 19 équations reliées
  par une règle de décision complète, figure du flux (`docs/figures/3-monkeys-flux.svg`), algorithme,
  analyse du nombre de propositions et du coût ($T(B) pprox 800 + 40B$ ms), protocole, limites ; nouveau `defi-3-singes.md` (défi grand public, indices,
  solutions et leur équivalent dans le projet).
- Le dossier `docs/` ne garde que 5 documents : `v1.md` (tout ce qui est fait jusqu'au premier modèle),
  `entrainement-runpod.md` (procédure et erreurs à ne pas refaire), `strategie.md` (simple, schémas
  Mermaid), `rapport-technique.md` (sélection guidée V-GPS / ITPS, contraste inspiré de TAG, protocole,
  sources arXiv) et `seance-2026-10-19.md` (tests de v1 et décisions).
- Anciens documents retirés (feuilles de route, checklist, architecture, guides, journal de Tim) :
  récupérables avec `git checkout docs-v1 -- docs/`. README, AGENTS.md et les renvois du code mis à jour.
- `calibration/aruco/` : planche de 4 marqueurs ArUco (`DICT_4X4_50`, 40 mm) à imprimer à 100 %.
- Mesures ajoutées à `v1.md` : positions des pièces dans les 390 épisodes (9 points serrés, coins non
  couverts) et caméras du cercle différentes de celles des 3 autres formes.

### Ajouté
- Enregistrements « poubelle » : un nom contenant `POUBELLE` (ou `TRASH`) et la forme reçoit la consigne
  « Pick the defective <forme> and place it in the trash », à l'enregistrement et à la préparation.

- `scripts/bench_smolvla.py` : mesure le temps de calcul d'un paquet de gestes SmolVLA (1 proposition,
  8 propositions, contraste), sans le bras. Sur RTX 4060 portable (8 Go) : 1 proposition 828 ms,
  lot de 2 908 ms, lot de 8 ~1 090 ms, lot de 16 1 446 ms, 1,6 Go de mémoire graphique au maximum
  (un paquet couvre 1,67 s de geste). Sur processeur : ~47 s, inutilisable.

### Corrigé
- Envoi sur Hugging Face : coller l'adresse de l'organisation (`https://huggingface.co/Wall-E-Romo`) au
  lieu d'appuyer sur Entrée faisait planter le programme ; l'adresse ou le seul nom d'organisation sont
  maintenant compris.

### Modifié
- Préparation des données : une forme connue reçoit toujours sa consigne avec la couleur (cercle :
  « Pick the orange circle and place it in the exchange zone »), même si la consigne tapée à
  l'enregistrement diffère (`CERCLE_1` : sans couleur, « exchangezone »).
- Recalage des caméras plus souple : « ok » jusqu'à 15 px / 2° / 3 %, « proche » jusqu'à 30 px / 5° / 5 %
  (avant : 5 px / 0,5°, impossible à atteindre à la main). Reste dans ce que l'augmentation absorbe.
- Recalage une vue à la fois (une seule caméra ouverte) : `gauche` et `droite` restaient noires quand
  les 3 étaient ouvertes ensemble. Entrée = valider la vue à l'œil, `n` = passer, bilan à la fin.
- Calendrier : le week-end d'entraînement n'a pas eu lieu ; tout glisse d'environ 3 jours.

### Ajouté
- `docs/architecture.md` : schémas Mermaid (les blocs, le trajet d'une pièce, la boucle de
  l'orchestrateur, de la donnée au modèle, et comment désigner la pièce à prendre).
- `docs/roadmap-vision-tri.md` : nouvelle feuille de route pour la vision, les pièces non conformes, la
  poubelle et les coordonnées (homographie, option A, YOLO, règles de taille et de couleur, niveaux de
  difficulté, plan et risques).

### Décidé (avec le professeur)
- **SmolVLA** remplace pi0.5 comme modèle principal : les deux PC ont 8 Go de mémoire graphique.
- Orchestrateur Python entre YOLO, SmolVLA, le bras et le P-Robo ; consigne écrite par un gabarit fixe.
- Défauts : plus grand, plus petit, autre couleur → taille et teinte mesurées, YOLO pour la forme.
- Poubelle par geste appris pour les 4 formes ; scènes à plusieurs pièces et superposées.
- Entraîner `formes_v1` maintenant, enregistrer poubelle et plusieurs pièces pendant ce temps, puis
  `formes_v2`.
- **Option A** pour désigner la pièce à prendre : l'orchestrateur donne au modèle sa position (x, y) en
  cm ; positions d'entraînement calculées automatiquement (première image vs table vide).
- Premier essai OpenCV sur une photo du labo : les 4 couleurs et les positions sont trouvées sans
  entraînement ; la forme et les pièces collées demandent YOLO.

### Modifié (documentation)
- `docs/roadmap-entrainement.md` : le PC de Tim a **8 Go** de mémoire graphique (et non 12) ; résultats
  mesurés de l'entraînement SmolVLA (§7.1) ; restes de pi0.5 corrigés (calendrier, §9.7, §11.3, risques) ;
  téléchargement du modèle ≈ 0,9 Go. `docs/checklist.md` : sections 3 et 5 cochées.
- `docs/journal-tim-smolvla.md` : journal de la séance (mesures, décisions, coûts, prochaines étapes).

### Hors dépôt
- Cercle orange enregistré : `CERCLE_1`, 92 épisodes, sauvegardé sur Hugging Face. Les 4 formes conformes sont prêtes
  (390 épisodes).
- Ancien dataset `so101_hexagone` supprimé de Hugging Face.
- SmolVLA entraîné sur `formes_v1` (Runpod, 7 100 étapes, lots de 64, vision gelée) :
  `smolvla_formes_v1` et sauvegardes `_step1420` à `_step7100`, privés.
- ⚠ Le cercle a été enregistré avec la caméra `globale` placée ailleurs (vue de haut, autre boîte) et
  `gauche` / `droite` légèrement décalées : biais possible forme ↔ vue, à mesurer au test.
- `formes_v1` préparé (352 / 38 épisodes, 4 consignes) et envoyé : `so101_formes_v1_train`, `so101_formes_v1_test` (privés, vérifiés) ; copies locales préparées à la corbeille.
- Décision : pas de jeu « vers la poubelle » avant d'avoir testé le geste de base (§18).
- **PC de Tim installé** (`scripts/setup.ps1`, « CUDA : True », calibrations des bras copiées, connexion
  Hugging Face avec son propre jeton). Sa carte est une **RTX 4070 Laptop de 8 Go** (la roadmap disait 12 Go).
- **SmolVLA entraîné sur `formes_v1`** (compte Runpod de Tim, H100 PCIe) : 7 100 étapes, ≈ 2 h 25, `loss`
  ≈ 0,12, `eval_loss` 0,27 → ~0,21 à 0,23 (plateau). Modèle `Wall-E-Romo/smolvla_formes_v1` et sauvegardes
  `_step1420`, `2840`, `4260`, `5680`, `7100` sur Hugging Face (privés, relus ; le modèle final est
  identique à `step7100`). Coût ≈ 9,76 $, dont ≈ 1,7 $ de pod laissé allumé après la fin. Carte bancaire
  retirée de Runpod. Détail : `docs/roadmap-entrainement.md` §7.1 et `docs/journal-tim-smolvla.md`.
  **Pas encore testé sur le bras.**

## 2026-10-06

### Ajouté
- `AGENTS.md`, règles communes à nos agents IA (vérifier le dépôt distant avant de modifier, tests verts,
  push seulement avec accord), et `CLAUDE.md` qui l'importe pour Claude Code.
- `docs/checklist.md` : la méthode en cases à cocher.
- `CHANGELOG.md` (ce fichier).
- Feuille de route complète (`docs/roadmap-entrainement.md`) : pour chaque étape, les pistes envisagées et
  pourquoi elles n'ont pas été retenues ; MLOps et régularisation ; réponses sur les coordonnées et sur une
  main devant les caméras.

### Modifié
- Commandes d'entraînement :
  - les modèles partent dans des dépôts **privés** (`--policy.private=true`) ;
  - le script Runpod envoie chaque sauvegarde sur Hugging Face pendant l'entraînement ;
  - 5 sauvegardes, la dernière sur la dernière étape.
- Bilan des essais : intervalle de Wilson affiché à côté du bootstrap (le bootstrap donnait « 100-100 % »
  à 10/10).
- Préparation des données : propose la consigne tapée à l'enregistrement quand elle est en anglais.
- Calendrier : cercle et PC de Tim le vendredi 9 octobre ; entraînement le week-end ; démo le lundi
  12 octobre.

### Hors dépôt
- Licence PaliGemma acceptée (compte d'Arnaud) : le tokenizer de pi0.5 se télécharge.
- Code sur GitHub, dépôt privé `arnvudl/wall-e`.
- Enregistrements `HEX_1`, `STAR_2`, `TRIANGLE_1` sauvegardés sur Hugging Face (privés, vérifiés fichier
  par fichier).
- Répétition de la préparation sur ces trois jeux : 6 minutes, toutes les vérifications passent. Les jeux
  d'essai ont ensuite été mis à la corbeille.

## 2026-10-05

### Ajouté
- Caméras : reconnaissance automatique des vues (menu 3 → 1) et recalage sur des images de référence
  (menu 3 → 2).
- Préparation des données (menu 7 → 2) et commandes d'entraînement Runpod / école (menu 7 → 4).
- Test des modèles sur le bras : essais notés, correction au leader (DAgger), bilan avec intervalle de
  confiance (menu 6).
- Calibrations des bras versionnées et `so101 calibrations` ; installation d'un nouveau PC (menu 1,
  `scripts/setup.ps1` avec PyTorch CUDA).

### Modifié
- Caméras renommées `globale`, `gauche`, `droite`.
- Enregistrement :
  - encodage H.264 rapide pendant l'épisode (sauvegarde en 0,1 s au lieu de ~15 s) ;
  - numéro d'épisode affiché ;
  - noms nettoyés ;
  - Rerun optionnel.
- Garde-fou : 20 ticks de mouvement suffisent ; règle adaptée près des butées.
- Menu réorganisé pour tout PC : Préparer / Utiliser / Données et modèles / Avancé.

### Hors dépôt
- Enregistrements avec la nouvelle cellule (tapis verts, 3 caméras) : `HEX_1` (103 épisodes), `STAR_2`
  (100), `TRIANGLE_1` (95).

## 2026-10-01

### Modifié
- Guide du serveur GPU : commande validée par M. Baltus (`--policy.repo_id`, `--policy.push_to_hub=true`).

### Hors dépôt
- ACT entraîné par M. Baltus sur l'ancien jeu `so101_hexagone` → `act_hexagone`. Obsolète depuis le
  changement de cellule.

## 2026-09-30

### Ajouté
- Guide d'entraînement pour le serveur GPU de l'école.

### Modifié
- Menu simplifié : anciens écrans retirés, entrée de relecture ajoutée.

## 2026-09-28

### Ajouté
- Session d'enregistrement simple : 1 = enregistrer, 2 = stopper, 3 = quitter.
- Envoi d'un enregistrement sur Hugging Face, avec vérification de chaque fichier.

### Modifié
- Webcams ouvertes en DirectShow + MJPG : détection en ~7 s au lieu de plusieurs minutes.
- Rerun : images compressées, vue des caméras entre les épisodes.
- Garde-fou : accepte une articulation en retard sous la charge.
- Connexion aux moteurs : 3 tentatives automatiques.
- Fenêtres photo et annotation : fermeture par Échap ou la croix.

### Hors dépôt
- 70 épisodes de l'hexagone avec l'ancienne cellule (table blanche) → `so101_hexagone`.

## 2026-09-26

### Ajouté
- Menu interactif (`so101` sans argument) avec aide.
- Mode photo (3 vues, pièce seule ou scène), annotation pour YOLO, session pick and place guidée.
- Guide de l'étape 1 (enregistrement des démonstrations).

## 2026-09-25

### Ajouté
- Diagnostic de la chaîne de moteurs et configuration des IDs (`so101 motors`).
- Reconnaissance des bras par le numéro de série USB.

### Modifié
- LeRobot installé depuis PyPI (0.6.1) au lieu de GitHub.
- Garde-fou plus doux : approche progressive, petit mouvement par défaut, coupure du couple tolérante en
  cas de surcharge.

## 2026-09-22

### Ajouté
- Programme `so101` : garde-fou (`check`), calibration, téléopération, contrôle clavier ; détection des
  ports, installation guidée, confirmation de sécurité.
