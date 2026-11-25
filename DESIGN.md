# DESIGN.md — la page du mode automatique

Règles de la page locale (`robot_control/auto/dashboard.html` et `dashboard.js`). On les change ici d'abord, puis dans le code.

## 1. Esprit : WALL-E, le film

Le projet s'appelle WALL-E exprès. Trois idées guident la page.

- **Le silence.** Une grande partie du film est muette. La page parle peu : des états lisibles d'un coup d'œil, pas de phrases
  quand un mot ou un chiffre suffit. Chaque texte doit servir à décider ou à agir.
- **La routine.** WALL-E refait chaque jour la même chose parce qu'un humain le lui a demandé. La page montre un cycle simple :
  voir, prendre, déposer. L'état courant est toujours visible.
- **L'humain.** L'IA a besoin d'humains qui l'aident et la comprennent. L'humain reste au centre de la page : il choisit la pièce,
  il règle, il arrête. Rien ne se fait sans qu'il puisse le voir et l'interrompre.

## 2. Ce que la page est

Un poste de contrôle posé à côté du bras, regardé de 60 cm, souvent pendant que les mains tiennent une pièce.
**L'élément principal, ce sont les caméras** (toujours celle du dessus, plus la caméra PC et la caméra paysage au choix).
La page **ne défile pas** : tout tient dans la fenêtre. Seul le panneau des réglages défile, à l'intérieur de lui-même.

## 3. Mise en page

```
+--------------------------------------------+------------------+
| barre : état · Marche · Arrêter · pièces    |  RÉGLAGES        |
+--------------------------------------------+  (défile seul)   |
|                                            |  Motion          |
|            CAMÉRAS (dessus + choix)        |  Grasp           |
|                                            |  Recognition     |
+--------------------------------------------+  Model           |
| compteurs · file d'attente · journal       |  Performance     |
+--------------------------------------------+------------------+
```

- Grille en deux colonnes : la scène (souple) et les réglages (largeur fixe 360 px). Hauteur = la fenêtre (`100dvh`).
- La scène a trois rangées : barre de commande (auto), caméras (reste de la place), bas de page (hauteur fixe 168 px, défile seul).
- Sous 900 px de large : une seule colonne, les réglages passent sous un bouton « Réglages ».

## 4. Espacement

Échelle unique de **4 px** : 4, 8, 12, 16, 24, 32. Aucune autre valeur.

| Usage | Valeur |
|---|---|
| Entre une étiquette et son champ | 4 px |
| Entre deux champs d'un groupe | 12 px |
| Entre deux boutons | 8 px |
| Intérieur d'un bloc | 16 px |
| Entre deux blocs | 16 px |
| Marge de la fenêtre | 16 px |
| Entre deux groupes de réglages | 24 px |

Les boutons ont 40 px de haut au moins (mains occupées, souris imprécise). Les cibles cliquables des réglages font 32 px de haut.

## 5. Couleurs (tokens)

Fond sombre : on regarde des caméras, l'atelier est éclairé, et le jaune de WALL-E ressort sur le métal.

| Token | Valeur | Rôle |
|---|---|---|
| `--bg` | `#1c1915` | fond de page, métal sombre chaud |
| `--panel` | `#262219` | blocs |
| `--line` | `#3a3427` | filets |
| `--text` | `#f1e8d0` | texte, sable clair |
| `--mute` | `#b3a88c` | texte secondaire (contraste 7:1 sur `--panel`) |
| `--accent` | `#f2b705` | jaune benne : l'action principale et le focus |
| `--on-accent` | `#1c1915` | texte sur jaune |
| `--rust` | `#c4622d` | rouille : avertissement, pièce non conforme |
| `--eye` | `#6fd3ff` | l'œil d'EVE : le robot travaille, la pièce en cours |
| `--ok` | `#8bc34a` | conforme, réussi |
| `--bad` | `#e5533d` | arrêt, échec |

Règle : le jaune n'est utilisé que pour **une** action principale à la fois. Jamais de dégradé, jamais de violet, jamais de verre dépoli.
L'état n'est jamais porté par la seule couleur : un mot ou une forme l'accompagne.

## 6. Typographie

Polices du système uniquement (la page est servie sans accès extérieur).

- Texte : `Bahnschrift`, `Segoe UI`, sans-serif. Bahnschrift est la police « industrielle » de Windows.
- Chiffres et journal : `Consolas`, monospace, chiffres tabulaires.
- Échelle (rapport ≥ 1,25 à chaque marche) : 12 · 14 · 16 · 20 · 28 px. 28 pour l'état courant et les compteurs, 20 pour les titres de
  bloc, 16 pour les actions, 14 pour le texte, 12 pour les aides.
- Titres de groupe de réglages en majuscules espacées, 12 px, `--mute`.

## 7. Réglages

- **Nom du paramètre en anglais** (c'est le nom du code et de la documentation), **explication en infobulle**. Pas de phrase longue dans l'étiquette.
- L'infobulle s'ouvre au survol **et au focus clavier**, avec un petit « i ». Elle dit : ce que ça fait, l'unité, la plage utile, quand ça s'applique.
- Cinq groupes : **Motion** (vitesses), **Grasp** (essais, délai), **Recognition** (tolérance, cases), **Model** (noise, mode, calcul), **Performance** (mesures, repliées).
- Une unité toujours visible à côté du champ (`s`, `%`, `×`, `mm`).
- Un bouton « Appliquer » collant en bas du panneau. Il est jaune seulement quand quelque chose a changé.
- Dans Motion : « Décalage X » / « Décalage Y », en mm de -10 à +10, avec remise à zéro.
  L'aide indique le repère ArUco 0 et l'application à la prochaine pièce seulement. La valeur
  active est affichée à part de la valeur demandée ; un clic de réglage ne lance pas le bras.
- Dans Recognition : « Triangle standard » remet la visée au centre et la correction de roulis
  hors service dans le formulaire ; « Appliquer » reste nécessaire. Les défauts enregistrés
  de l'équipe ne sont jamais écrasés silencieusement.

## 8. Caméras

- **Dessus** toujours affichée, grande, avec les contours des pièces. **PC** et **Paysage** s'ajoutent par interrupteur (comme un multiplex).
- Une caméra qu'on n'affiche pas n'est pas encodée ni téléchargée (économie de processeur).
- Rafraîchissement : dessus à chaque mise à jour du contrôleur, autres caméras 2 images par seconde.

## 9. États et mouvement

- Pas d'animation décorative. Seul mouvement : l'œil bleu qui pulse doucement quand le bras travaille (respect de `prefers-reduced-motion`).
- États vides parlants et courts : « Aucune pièce sur le tapis. »
- Erreurs en une phrase qui dit quoi faire.

### Comparaison visuelle facultative

- Un volet « Comparaison Gemini » dans la colonne de droite, fermé au départ. Un bouton
  « Analyser avec Gemini », indépendant de l'alimentation et des modes du robot.
- Avant le clic, indiquer qu'une image part vers Google et que le résultat reste une observation.
- Afficher une image figée séparée du direct : croix bleue « L » pour les centres locaux,
  cercle jaune « G » pour Gemini. Lien pour agrandir, écarts en pixels, âge de l'image et durée.
- Afficher réserve de budget et estimation majorée, sans les présenter comme une facture.
  L'analyse est désactivée sans clé, pendant une requête ou si le budget est inutilisable.
- Aucun réglage de prise n'est changé par ce volet ; aucune orientation de triangle n'en est déduite.

## 10. À vérifier avant de livrer

- Aucun défilement de la page à 1366 × 768 et à 1920 × 1080.
- Contraste ≥ 4,5:1 pour tout texte, ≥ 3:1 pour les éléments d'interface.
- Tout se manipule au clavier, focus visible (anneau jaune de 3 px).
- Toutes les marges sont des multiples de 4 px.
