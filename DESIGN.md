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

## 13. Site de présentation (`presentation/`)

Trois pages : Accueil (on vend la chaîne comme une solution), Projet (toutes les explications), Équipe (Arnaud, Tim).
Mêmes jetons de couleur que la page du bras (noir par défaut, orange), plus une **version claire** au bouton (`data-theme`).

- La scène 3D est `frame(t)` : une fonction pure du temps, sans horloge ni hasard, état gelé. Aucune requête réseau, aucune police ou script externe.
- Contenu : **aucun taux de réussite** tant qu'il n'est pas mesuré ; l'état réel (prototype) est écrit sur la page. Le texte des biographies reprend ce que chacun publie sur son site.
- Sans WebGL : un texte qui décrit le principe remplace la scène. `prefers-reduced-motion` : image fixe, lecture au bouton.
- Avant un commit : `npm test` puis `npm run build` dans `presentation/` (pas de CI).

### 13.2 Repères pris sur les sites de référence (7 décembre 2026)
Vus dans un navigateur (mise en page, animation), pas seulement lus : Mecha (scène WebGL plein écran dans un cadre arrondi, étiquettes de détection en 3D, rotation à la souris, barre en pilule), Serve (hero vidéo arrondi, navigation en pilules, très grand titre en bas à gauche, mots qui montent d'un masque), SafeWorld (règle graduée de chapitres à gauche, étiquettes mono « 02 / TITRE », fond clair), Unitree (cadre arrondi, navigation en pilule ; le site lui-même ne s'ouvre pas, seul l'aperçu Awwwards a été vu).
Repris : navigation en pilule flottante, hero en cadre arrondi, règle de chapitres, titres numérotés, révélation mot à mot. **Pas encore repris** : rotation de la scène à la souris, étiquettes de détection en 3D, bascule de scène.
Règles du Notion Manifest.AI appliquées : 60/30/10 de couleur avec un seul accent, contraste 4,5:1 (rouge `#ef2b2d` sur noir : 4,8 ; texte blanc sur bouton `#d8232a` : 5,0), cibles 44 px, `prefers-reduced-motion` respecté, animations de 150 à 250 ms en `ease-out` pour les interactions. Ne s'appliquent pas (site local, jamais publié) : SEO, légal, cookies, analytics, HTTPS.
Non fait : arborescence et wireframes validés avant code (Gate 1) ; GSAP + ScrollTrigger pour piloter le replay.

### 13.3 Périmètre fermé du site (branche `feat/presentation`)
Voir [presentation/GATE1.md](presentation/GATE1.md) : 8 sections, 5 animations (apparition, perception, décision, vue éclatée du SO-101, jumeau → photo), liste des affirmations avec leur source, lots 0 à 5. Rien d'autre n'est fait dans cette branche.

### 13.1 Direction visuelle du site (décembre 2026)
- **Direction rouge** (décembre 2026, décision d'Arnaud : la palette orange + violet est abandonnée) : accent rouge `#ef2b2d` (secondaire `#ff6b5e`), fond noir uniquement (plus de thème clair). Scène 3D aux vraies couleurs : SO-101 blanc et noir, Romo jaune-orangé comme le Stäubli, pince rouge. Polices Inter et Inter Tight (kit Onyl, `presentation/public/fonts/`). Photos réelles de la cellule dans `presentation/public/cell/`.
- Mouvement : apparitions au défilement, compteurs, replay piloté par le scroll (ralenti sur la prise). Tout respecte `prefers-reduced-motion`.
- Ton : « on » et « notre », phrases courtes, aucune valeur inventée. Chaque partie technique commence par un bloc « En clair ».
