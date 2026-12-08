# 2 · Voir les pièces

La caméra du dessus actualise les positions ; le premier verdict de conformité est mémorisé par pièce. À chaque tour, le contrôleur prend la médiane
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
  PAYS -- "oui, ou vert" --> LISTE["Premier verdict fixé<br/>positions actualisées<br/>mesure triangle : médianes métriques"]
  LISTE --> PAGE["Page : vue annotée<br/>corriger le verdict mémorisé"]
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

### Verdict fixe pendant le suivi (8 décembre)

Le premier verdict et ses raisons sont conservés, sans figer les coordonnées. Association unique par
couleur et position à 15 mm ; aucune association ambiguë. Une correction opérateur dans les deux sens
remplace le verdict mémorisé tant que la pièce est suivie. La demande doit être appliquée sous 30 s,
mais sa décision appliquée ne périme plus après 30 s. Le suivi est retiré après une prise réussie ou
trois observations d’absence ; une nouvelle pièce reçoit alors son propre premier verdict.
Une substitution physique au même endroit sans absence observable reste impossible à distinguer.
Tests sans matériel ; suivi réel à confirmer. Source : `auto/controller.py`.

### Médianes du triangle après correction de perspective (8 décembre)

La métrologie projette d’abord les sommets dans le plan réel du dessus de pièce (Z=13,5 mm),
avec les paramètres de la caméra et sa distorsion. Les médianes sont calculées dans ce plan
métrique ; leur intersection G est le barycentre. La pointe choisie est le sommet le plus éloigné
de G pour notre triangle aigu 31/31 mm, base 28 mm : 18,44 mm contre 16,76 mm aux autres sommets.
Cette règle ne se généralise pas à tous les triangles isocèles possibles.

L’écart entre les deux plus grands rayons doit être ≥1 mm en natif, et entre 0,5 et 1 mm sur DJI
selon la taille de l’image de la pièce. Équilatéral, géométrie plate ou rayons trop proches : refus.
Les anciens coûts pondérés et scores normalisés sont retirés. `target/triangle_scores.py` contient
maintenant `median_apex` et le rendu des médianes. La prise du bras conserve son calcul précédent.
