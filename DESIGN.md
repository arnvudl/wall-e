# DESIGN.md — la page du mode automatique

Règles de la page locale (`robot_control/auto/dashboard.html`, `dashboard.js` et le dossier `robot_control/ui/`). On les change ici d'abord, puis dans le code.

## 1. Esprit : WALL-E, le film

Le projet s'appelle WALL-E exprès. Trois idées guident la page.

- **Le silence.** Une grande partie du film est muette. La page parle peu : des états lisibles d'un coup d'œil, pas de phrases
  quand un mot ou un chiffre suffit. Chaque texte doit servir à décider ou à agir.
- **La routine.** WALL-E refait chaque jour la même chose parce qu'un humain le lui a demandé. La page montre un cycle simple :
  voir, prendre, déposer. L'état courant est toujours visible.
- **L'humain.** L'IA a besoin d'humains qui l'aident et la comprennent. L'humain reste au centre de la page : il choisit la pièce,
  il règle, il arrête. Rien ne se fait sans qu'il puisse le voir et l'interrompre.

Direction visuelle (moodboard d'Arnaud, 06/12) : **tout en noir**, filets fins, un seul accent orange, police technique,
des schémas annotés, de l'ASCII pour l'écran de chargement. La page n'imite aucun site : elle garde ce vocabulaire.

## 2. Ce que la page est

Un poste de contrôle posé à côté du bras, regardé de 60 cm, souvent pendant que les mains tiennent une pièce, et **utilisable
au doigt sur un iPad**. Elle reste **locale** (127.0.0.1) : l'iPad sert pour la mise en page, pas pour piloter par le réseau.
**L'élément principal, ce sont les caméras** (toujours celle du dessus, plus la caméra PC et la caméra paysage au choix).
**L'arrêt d'urgence reste physique** : aucun bouton de la page n'en tient lieu.

## 3. Pages et navigation

Une seule page HTML, plusieurs vues choisies par l'adresse (`#/cellule`, `#/journal`, `#/reglages/grasp`, `#/romo`). Pas de rechargement.

| Vue | Contenu |
|---|---|
| **Cellule** | modes (Auto, forme, Poubelle, Pause), Rec, caméras, interrupteurs de caméras sur une ligne, compteurs, file d'attente |
| **Journal** | la conversation Romo / WALL-E, « Effacer », journal brut replié |
| **Réglages** | cinq sous-pages : Motion, Grasp, Recognition, Model, Performance. « Appliquer » reste collé en bas |
| **Romo** | la ligne Romo (adresse, activer, mesurer, envoyer, défaut) |

- Barre du haut toujours visible : logo, état courant, message, Activer / Éteindre le robot.
- **Grand écran (> 1100 px)** : rail de navigation à gauche. **iPad et plus étroit** : barre de navigation en bas, une colonne.
- La page du haut ne défile pas ; chaque vue défile dans sa zone. Aucun défilement horizontal.

## 4. Écran de chargement

Au lancement (« 1 Lancer la cellule »), un plein écran noir reste affiché tant que `/api/status` n'annonce pas « prêt »
(serveur, cellule, caméras, modèle).

- Une main de robot et une main humaine, dessinées en caractères ASCII (demi-teintes), se tendent l'une vers l'autre autour d'un
  noyau lumineux. **L'écart se referme avec le chargement ; les mains se touchent à 100 %.**
- Titre WALL·E, une phrase (« L'humain tend la main. La machine répond. »), les quatre étapes, un pourcentage.
- Durée minimale 1,8 s (pas de flash). Après 60 s sans fin : bouton « Continuer ».
- **Coût processeur** : une petite toile, 24 images par seconde, supprimée dès que tout est prêt. Avec `prefers-reduced-motion`,
  une image fixe.

## 5. Espacement

Échelle unique de **4 px** : 4, 8, 12, 16, 24, 32. Aucune autre valeur.

| Usage | Valeur |
|---|---|
| Entre une étiquette et son champ | 4 px |
| Entre deux champs d'un groupe | 4 px + filet |
| Entre deux boutons | 8 px |
| Intérieur d'un bloc | 16 px |
| Entre deux blocs | 16 px |
| Marge de la fenêtre | 16 px |
| Entre deux groupes de réglages | 16 px |

**Cibles tactiles : 44 px de haut au moins** (doigt sur iPad, mains occupées). Exception voulue par Arnaud : les trois interrupteurs de caméras (Dessus, Paysage, PC) tiennent sur une ligne et font 40 px, pour laisser la place aux trois compteurs.

## 6. Couleurs (tokens)

Fond noir : on regarde des caméras, et l'orange ressort.

| Token | Valeur | Rôle |
|---|---|---|
| `--bg` | `#050505` | fond de page |
| `--panel` | `#0e0e0e` | blocs |
| `--raise` | `#161616` | bulles, éléments surélevés |
| `--line` | `rgba(255,255,255,.14)` | filets |
| `--text` | `#f2f2ee` | texte |
| `--mute` | `#9a9a94` | texte secondaire |
| `--accent` | `#ff6a1a` | orange : l'action principale, la page active, le focus, la voix de WALL-E |
| `--on-accent` | `#050505` | texte sur orange |
| `--eye` | `#6fd3ff` | l'œil d'EVE : le bras travaille ; la voix de Romo |
| `--ok` | `#8bd450` | conforme, réussi, Activer |
| `--rust` | `#ff9a5a` | pièce non conforme |
| `--bad` | `#ff4d3d` | arrêt, échec |

Règle : l'orange n'est utilisé que pour **une** action principale à la fois. Pas de verre dépoli. Le violet n'existe que dans le
noyau de l'écran de chargement. L'état n'est jamais porté par la seule couleur : un mot ou une forme l'accompagne.

## 7. Typographie

Polices du système uniquement (la page est servie sans accès extérieur).

- Texte : `Bahnschrift`, `SF Pro Display` / `-apple-system` (iPad), `Segoe UI`, sans-serif.
- Étiquettes, chiffres, journal, écran de chargement : `ui-monospace`, `Cascadia Mono`, `Consolas`, chiffres tabulaires.
- Échelle : 12 · 14 · 16 · 20 · 26 · 32 px. 32 pour les compteurs, 26 pour le titre de vue, 20 pour l'état courant.
- Étiquettes de groupe et de tableau : majuscules espacées, 12 px, `--mute` (orange pour le groupe de réglages ouvert).

## 8. Journal : une conversation

Le journal parle comme une messagerie entre **Romo** (à gauche, bleu) et **WALL-E** (à droite, orange).

- Un message du dialogue TCP devient une phrase (`DEMANDE,ETOILE` → « Je voudrais une étoile. »). Un appui sur la bulle montre le
  message brut. Un message inconnu s'affiche tel quel, jamais caché.
- Les lignes du bras (« Pièce 3 déposée. ») sont la voix de WALL-E ; les notes de liaison (« liaison rompue ») sont au centre, en pointillé.
- Le serveur garde **500 messages numérotés** en mémoire ; la page ne demande que les nouveaux, et seulement quand elle est affichée.
  « Effacer » et un redémarrage ouvrent une nouvelle session : la page repart de zéro.

## 9. Réglages

- **Nom du paramètre en anglais** (c'est le nom du code et de la documentation), **explication en infobulle**. Pas de phrase longue dans l'étiquette.
- L'infobulle s'ouvre au survol, **au focus clavier et au toucher**, avec un petit « i ». Elle dit : ce que ça fait, l'unité, la plage utile, quand ça s'applique.
- Cinq sous-pages : **Motion** (vitesses, décalage de dépose), **Grasp** (essais, pince, délai), **Recognition** (tolérance, cases), **Model** (noise, mode, calcul), **Performance** (mesures).
- Une unité toujours visible à côté du champ (`s`, `%`, `×`, `mm`).
- Les champs d'une sous-page prennent toute la largeur (deux colonnes quand la place le permet) et défilent dans leur zone ; la barre « Appliquer / Relire / Garder comme défaut » reste fixe en dessous, sur fond plein. Orange, seul bouton principal de la vue.
- Dans Motion : « Décalage X » / « Décalage Y », en mm de -10 à +10, avec remise à zéro.
  L'aide indique le repère ArUco 0 et l'application à la prochaine pièce seulement. La valeur
  active est affichée à part de la valeur demandée ; un clic de réglage ne lance pas le bras.
- Dans Recognition : « Triangle standard » remet la visée au centre et la correction de roulis
  hors service dans le formulaire ; « Appliquer » reste nécessaire. Les défauts enregistrés
  de l'équipe ne sont jamais écrasés silencieusement.

## 10. Caméras

- **Dessus** toujours affichée, grande, avec les contours des pièces. **PC** et **Paysage** s'ajoutent par interrupteur.
- **Une caméra qu'on n'affiche pas n'est ni encodée ni téléchargée.** Les images ne sont demandées que sur la vue Cellule et que si l'onglet est visible.
- Une image n'est encodée qu'une fois, quel que soit le nombre de pages ouvertes.
- Rafraîchissement : dessus à chaque mise à jour du contrôleur, autres caméras 2 images par seconde.
- Ajouter une caméra : son nom dans `CAMERAS` (`robot_control/auto/web.py`) et une ligne dans `OTHERS` (`dashboard.js`).

## 11. États et mouvement

- Peu d'animation, jamais décorative : l'écran de chargement, la pastille bleue qui pulse quand le bras travaille, l'arrivée d'une bulle (respect de `prefers-reduced-motion`).
- Aucun sondage quand l'onglet est caché : le bras passe avant la page.
- États vides parlants et courts : « Aucune pièce sur le tapis. »
- Erreurs en une phrase qui dit quoi faire.

## 12. À vérifier avant de livrer

- Aucun défilement horizontal à 820 × 1180 et 1180 × 820 (iPad) ni à 1366 × 768 et 1920 × 1080.
- Cibles tactiles ≥ 44 px ; contraste ≥ 4,5:1 pour tout texte, ≥ 3:1 pour les éléments d'interface.
- Tout se manipule au clavier, focus visible (anneau orange de 3 px).
- Toutes les marges sont des multiples de 4 px.
- Voir la page sans le bras : `.venv\Scripts\python.exe scripts\apercu_interface.py`.

## 13. Site de présentation (`presentation/`) — direction cinématographique
Cette partie ne vaut que pour le site. L'esprit « WALL-E, le film » des §1 à §12 (sobre, utilitaire) vaut pour la page du bras, pas pour le site : le site est cinématographique. Périmètre fermé : [presentation/GATE1.md](presentation/GATE1.md).

### 13.1 Intention
Le site **présente** (avant de vendre) une cellule de tri réelle : deux robots qui se passent le relais. Le visiteur doit
sentir une machine précise, pas lire une plaquette. Tout est vrai (photos, calibration, modèles réels) et rien n'est
inventé (pas de taux de réussite, pas d'« autonomie » ni d'« adaptation »).

Références (vues dans un navigateur) et ce qu'on leur prend, concrètement :
- **Mecha** : une scène plein cadre qui occupe l'écran, étiquettes de détection posées sur l'image, titres inclinés ou
  immenses, rotation à la souris. → hero et « Voir » : la scène REMPLIT le cadre.
- **Serve** : visuel plein cadre aux coins arrondis, titre énorme en bas à gauche, mots qui montent d'un masque, barre en pilule.
- **SafeWorld** : règle graduée de chapitres, étiquettes mono numérotées (`02 / TITRE`), fiches techniques denses.
- **Unitree** : sections plein écran, une idée par écran, transitions franches.

### 13.2. Ce qui rend un site « sérieux » (et que la version actuelle n'a pas)
1. **Un visuel par écran, grand.** Aucune section n'est un bloc de texte sur fond noir. Image, scène ou schéma : 60 % de l'écran au moins.
2. **Échelle typographique extrême.** Titres de 7 à 12 vw sur l'ouverture, 4 à 6 vw ailleurs, texte courant petit (16 px) et rare. Contraste d'échelle ≥ 1:8.
3. **Densité d'information technique.** Étiquettes mono, coordonnées, repères en coin de cadre (`+`), numéros, unités : le site « mesure » en permanence.
4. **Le scroll raconte.** Sections épinglées (pin) avec progression : la scène change d'état avec le défilement (ScrollTrigger), pas seulement des fondus.
5. **Un seul mouvement signature** : les cadres de détection rouges (apparition, suivi, verdict). On le retrouve partout : hero, photo, schémas.
6. **Peu de choses, très finies.** Moins de cartes, plus de plein cadre ; pas de boîtes grises identiques.

### 13.3. Couleur (60 / 30 / 10)
- 60 % noir `#07080a` et noirs étagés (`#0d0f12`, `#14171b`) ; 30 % blanc cassé `#f2f2ef` et gris froid ; 10 % accent rouge `#ef2b2d` (texte rouge seulement ≥ 18 px ou gras ; bouton `#d8232a` + texte blanc : 5,0:1).
- Rouge = accent ET « non conforme » : le verdict se lit toujours avec une étiquette (« NON CONFORME »), jamais par la couleur seule.
- Photos : réelles, légèrement désaturées et assombries (voile noir 30 %) pour tenir le noir ; jamais de fond clair plein écran.
- Pas de dégradé décoratif, pas de violet/orange, pas de thème clair.

### 13.4. Typographie
Inter (texte), Inter Tight 700 (titres), mono système (étiquettes). Titres en capitales serrées ou bas de casse très serrés (`letter-spacing -.04em`), interligne .9. Étiquettes mono 11–12 px, capitales, espacées.

### 13.5. Grille et cadre
- Pages en **cadres arrondis (28 px) plein écran** sur marge de 12 px ; contenu texte sur 12 colonnes, large marge gauche pour la règle de chapitres.
- Coins de cadre : repères `+` mono et légendes (`CAM 01 · DESSUS`, `SO-101 · 6 AXES`).
- Cibles ≥ 44 px, focus visible rouge 2 px, `prefers-reduced-motion` : tout reste lisible et fixe.

### 13.6. Mouvement
- Interactions 150–250 ms `ease-out` ; révélations 600–900 ms `power2.out` ; scrub lié au scroll pour les sections épinglées.
- Hero : le robot sort de l'obscurité (lumière puis titre). Pas d'animation sans sens.
- Schémas : boucles ≤ 6 s, pause hors écran et au bouton (un seul moteur, `src/site/diagram.js`).
- Budget : < 16 ms/image sur le PC d'Arnaud ; 3D chargée seulement là où elle sert ; un seul contexte WebGL actif à la fois.

### 13.7. Plan de l'accueil (écrans, pas blocs)
| # | Écran | Visuel plein cadre | Mouvement |
|---|-------|--------------------|-----------|
| 00 | Ouverture | scène 3D de la cellule, titre énorme en bas, repères mono | robot qui sort du noir, titre mot à mot |
| 01 | Le besoin | photo réelle de la table, très grande, une phrase | voile qui s'ouvre au scroll |
| 02 | Voir | photo réelle du dessus en plein cadre + cadres rouges | MODE CAMÉRA : cadres, formes, verdict, au scroll |
| 03 | Décider | schéma de décision très grand | boucle ≤ 6 s |
| 04 | Le relais | replay 3D épinglé | piloté par le scroll |
| 05 | Ingénierie | pince en vue éclatée plein cadre | éclatement au scroll, rotation souris |
| 06 | Jumeau | photo réelle + calcul, plein cadre | curseur de comparaison |
| 07 | Validation | deux colonnes, sobres, gros texte | — |
| 08 | En détail | gros bouton vers la page Technique (13 fiches) | — |

### 13.8. Contenu (inchangé)
- Ton : « on », « notre », phrases courtes. Aucun chiffre non mesuré. « Autonomie » et « adaptation » interdits sans mesure.
- Sources de chaque affirmation : `GATE1.md` §4.
- Honnêteté visible : les illustrations disent qu'elles sont des illustrations (cadres posés à la main, pince montrée seule).

### 13.9. Avant livraison
`npm test`, `npm run build`, puis contrôle visuel de chaque écran à 1440 px et 390 px, clavier, mouvement réduit.


### 13.10 Identité du site (lot 9) — « HUD de métrologie » et points

Cette section remplace la passe « verre » du lot 8 : le verre, les halos et les pilules venaient des sites de référence, pas du projet.

- **Moodboard d'Arnaud** : Qintara (deux mains en points, une lumière entre elles) et ChainGPT (traits fins, étiquettes mono, coins). Idée : une œuvre très connue en art ASCII/points comme direction artistique globale.
- **Œuvre** : *La Création d'Adam* (Michel-Ange, domaine public, Wikimédia). Les deux mains deviennent la main du robot (gris froid) et la main humaine (chair). Entre les doigts, un point rouge : le relais. Image source découpée en grille de 240 colonnes (`public/art/hands-map.png`), dessinée par `src/site/adam.js`.
- **Logo** : deux triangles de points (robot gris, humain chair) qui se font face autour d'un point rouge. `public/logo.svg`, favicon `public/favicon.svg`. Mot-symbole WALL·E en Geist 600.
- **Couleurs** : noir `#050505`, robot `#c3c9d6`, humain `#ffc3a3`, rouge `#ef2b2d` réservé au relais, à la détection et à l'arrêt. Dégradé de titre argent → chair.
- **Écriture graphique** : traits fins 1 px, angles droits, coins en équerre, boutons biseautés, étiquettes `[ 01 ] TEXTE` en Geist Mono capitales, quadrillage discret. Pas de verre, pas de halo.
- **Mouvement** : les mains se rejoignent à l'ouverture, légère respiration, une ligne de détection balaie l'image. Image fixe si le mouvement réduit est demandé. 30 images par seconde, arrêt hors écran.
- **Photos** : les portraits sont tramés en points au repos et se révèlent au survol.
- **La cellule 3D** devient le deuxième écran, avec le sélecteur de vue.
- **À ne pas faire** : prétendre que le dessin est une capture réelle ; il est dit « Dessin : La Création d'Adam, Michel-Ange (domaine public) ».

### 13.11 Sections sous l'accueil (lot 10)

Même langage que l'accueil : traits fins, étiquettes `[ 02 ] TEXTE` numérotées par CSS, titres en graisse 500 (plus de gros gras), chiffres en graisse 300 dans une fiche à 4 cases, lignes de constat en tableau à traits fins, cadres sans arrondi avec un angle repère, photos en gris (seuls les repères et le rouge restent en couleur), scène 3D en gris, repère de chapitres en points à droite. Bandeau défilant et mots qui montent supprimés : trop « jouet ».

### 13.12 Gate 1 : remise à plat du style (ADR-007)
- Variables dans `presentation/src/site/tokens.css` (couleurs, polices, espacements, traits, durées) ; `site.css` réécrite sans couleur propre ni forcing de priorité (testé dans `tests/style.test.js`).
- Menu flottant en pilule détachée du bord, onglets en texte avec soulignement fin, pas de repère rouge, pas de portrait plein écran (petits portraits sur la page Équipe).
- Le rouge est réservé à la pièce choisie ou rejetée du schéma « Décider » ; libellés mono en graisse normale.
- Accueil : mains en points + cadre réservé pour le futur rendu Blender (issu du jumeau) + schéma « Décider ». Les autres sections attendent la validation d'Arnaud.
