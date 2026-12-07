# DESIGN.md — site de présentation WALL·E (`presentation/`)

Ce fichier est propre au site. Il remplace le §13 du `DESIGN.md` racine, qui décrit la page de contrôle du bras
(« WALL-E, le film », sobre, utilitaire) : cet esprit-là n'est PAS celui du site. Le site est cinématographique.

## 1. Intention
Le site **présente** (avant de vendre) une cellule de tri réelle : deux robots qui se passent le relais. Le visiteur doit
sentir une machine précise, pas lire une plaquette. Tout est vrai (photos, calibration, modèles réels) et rien n'est
inventé (pas de taux de réussite, pas d'« autonomie » ni d'« adaptation »).

Références (vues dans un navigateur) et ce qu'on leur prend, concrètement :
- **Mecha** : une scène plein cadre qui occupe l'écran, étiquettes de détection posées sur l'image, titres inclinés ou
  immenses, rotation à la souris. → hero et « Voir » : la scène REMPLIT le cadre.
- **Serve** : visuel plein cadre aux coins arrondis, titre énorme en bas à gauche, mots qui montent d'un masque, barre en pilule.
- **SafeWorld** : règle graduée de chapitres, étiquettes mono numérotées (`02 / TITRE`), fiches techniques denses.
- **Unitree** : sections plein écran, une idée par écran, transitions franches.

## 2. Ce qui rend un site « sérieux » (et que la version actuelle n'a pas)
1. **Un visuel par écran, grand.** Aucune section n'est un bloc de texte sur fond noir. Image, scène ou schéma : 60 % de l'écran au moins.
2. **Échelle typographique extrême.** Titres de 7 à 12 vw sur l'ouverture, 4 à 6 vw ailleurs, texte courant petit (16 px) et rare. Contraste d'échelle ≥ 1:8.
3. **Densité d'information technique.** Étiquettes mono, coordonnées, repères en coin de cadre (`+`), numéros, unités : le site « mesure » en permanence.
4. **Le scroll raconte.** Sections épinglées (pin) avec progression : la scène change d'état avec le défilement (ScrollTrigger), pas seulement des fondus.
5. **Un seul mouvement signature** : les cadres de détection rouges (apparition, suivi, verdict). On le retrouve partout : hero, photo, schémas.
6. **Peu de choses, très finies.** Moins de cartes, plus de plein cadre ; pas de boîtes grises identiques.

## 3. Couleur (60 / 30 / 10)
- 60 % noir `#07080a` et noirs étagés (`#0d0f12`, `#14171b`) ; 30 % blanc cassé `#f2f2ef` et gris froid ; 10 % accent rouge `#ef2b2d` (texte rouge seulement ≥ 18 px ou gras ; bouton `#d8232a` + texte blanc : 5,0:1).
- Rouge = accent ET « non conforme » : le verdict se lit toujours avec une étiquette (« NON CONFORME »), jamais par la couleur seule.
- Photos : réelles, légèrement désaturées et assombries (voile noir 30 %) pour tenir le noir ; jamais de fond clair plein écran.
- Pas de dégradé décoratif, pas de violet/orange, pas de thème clair.

## 4. Typographie
Inter (texte), Inter Tight 700 (titres), mono système (étiquettes). Titres en capitales serrées ou bas de casse très serrés (`letter-spacing -.04em`), interligne .9. Étiquettes mono 11–12 px, capitales, espacées.

## 5. Grille et cadre
- Pages en **cadres arrondis (28 px) plein écran** sur marge de 12 px ; contenu texte sur 12 colonnes, large marge gauche pour la règle de chapitres.
- Coins de cadre : repères `+` mono et légendes (`CAM 01 · DESSUS`, `SO-101 · 6 AXES`).
- Cibles ≥ 44 px, focus visible rouge 2 px, `prefers-reduced-motion` : tout reste lisible et fixe.

## 6. Mouvement
- Interactions 150–250 ms `ease-out` ; révélations 600–900 ms `power2.out` ; scrub lié au scroll pour les sections épinglées.
- Hero : le robot sort de l'obscurité (lumière puis titre). Pas d'animation sans sens.
- Schémas : boucles ≤ 6 s, pause hors écran et au bouton (un seul moteur, `src/site/diagram.js`).
- Budget : < 16 ms/image sur le PC d'Arnaud ; 3D chargée seulement là où elle sert ; un seul contexte WebGL actif à la fois.

## 7. Plan de l'accueil (écrans, pas blocs)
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

## 8. Contenu (inchangé)
- Ton : « on », « notre », phrases courtes. Aucun chiffre non mesuré. « Autonomie » et « adaptation » interdits sans mesure.
- Sources de chaque affirmation : `GATE1.md` §4.
- Honnêteté visible : les illustrations disent qu'elles sont des illustrations (cadres posés à la main, pince montrée seule).

## 9. Avant livraison
`npm test`, `npm run build`, puis contrôle visuel de chaque écran à 1440 px et 390 px, clavier, mouvement réduit.
