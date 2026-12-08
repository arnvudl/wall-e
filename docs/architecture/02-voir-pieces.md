# 2 · Voir les pièces

La caméra du dessus est la seule vérité : rien n'est décidé de mémoire. À chaque tour, le contrôleur prend la médiane
des 7 dernières images du dessus, ce qui efface le bruit et le scintillement. Il cherche ce qui diffère de la photo du
tapis vide. Une pièce est saturée en couleur : le bras blanc, le câble et la boîte ne comptent pas. Deux pièces qui se
touchent sont séparées par leur teinte. La couleur donne la forme attendue : orange = cercle, jaune = hexagone,
vert = étoile, rouge = triangle. La forme et la surface (en mm², tolérance de 20 % réglable sur la page) jugent la
conformité. La caméra « paysage » confirme ensuite que la pièce est bien là. Elle ne juge pas le vert, trop proche du
tapis.

```mermaid
flowchart TD
  IMG["7 images du dessus<br/>médiane"] --> DIFF["Différence avec<br/>la photo du tapis vide"]
  DIFF --> SAT{"Saturé ?<br/>bras, câble, boîte exclus"}
  SAT --> SPLIT["Séparer par teinte<br/>contour exact"]
  SPLIT --> JUGE["Couleur → forme attendue<br/>forme et surface (± 20 %)"]
  JUGE --> PAYS{"Caméra paysage :<br/>pièce bien là ?"}
  PAYS -- non --> ECART["Écartée<br/>(liste « Écartées »)"]
  PAYS -- "oui, ou vert" --> LISTE["Pièces : conformes<br/>ou non, avec raisons"]
  LISTE --> PAGE["Page : vue annotée<br/>corriger conforme ↔ non conforme"]
  class SAT,PAYS guard
  classDef guard fill:#fde2e2,stroke:#c00,color:#600
```

Réglages de la page qui agissent ici : tolérance de taille, contrôle paysage (crosscheck), prise en compte des étoiles.

**Fichiers sources** : `robot_control/target/conformity.py` (`analyse`), `robot_control/target/masking.py`
(`pieces_in_top_view`), `robot_control/target/crosscheck.py` (`confirm`), `robot_control/auto/controller.py` (`look`),
`robot_control/auto/session.py` (`Bridge`, médiane), `robot_control/auto/state.py` (`annotate`).

**Non validé** : la détection est mesurée hors du bras (25/25 pièces conformes reconnues sous la même lumière, moins
sous d'autres éclairages, voir [rapport-technique.md](../rapport-technique.md) §3 et §10). Le contrôle paysage n'a pas été
essayé sur le bras. La pointe du triangle reste peu sûre à cette résolution (côtés de 31 mm, base de 28 mm : 2,4 px d'écart).

Correction opérateur dans les deux sens : « Valider conforme » ou « Marquer non conforme ».
Même photo encore courante, pièce en attente et forme connue requises ; correction limitée à une prise,
30 s et une détection unique dans 10 mm. La dernière correction remplace la précédente sur cette pièce.
Image et verdict automatique/original + verdict humain restent enregistrés localement ; aucun apprentissage automatique.
