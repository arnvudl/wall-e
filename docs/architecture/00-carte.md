# 0 · Carte d'ensemble

La cellule trie des pièces colorées. Un bras SO-101 prend une pièce sur le tapis. Si elle est conforme, il la pose dans
une case de la zone d'échange, où Romo (le bras Stäubli de Pierre) vient la reprendre. Sinon, il la jette à la poubelle.
La caméra du dessus décide **quelle** pièce et **où**. Le modèle SmolVLA décide **comment** la saisir. Une fois la
pièce tenue, un trajet enregistré la porte à sa destination. Chaque case du schéma renvoie à son fichier.

```mermaid
flowchart LR
  PREP["1 · Préparer la séance"] -.-> VOIR
  CAM["3 caméras"] --> VOIR["2 · Voir les pièces"]
  VOIR --> CHOISIR["3 · Choisir la pièce"]
  CHOISIR --> PRENDRE["4 · Prendre<br/>SmolVLA"]
  PRENDRE --> DEPOSER["5 · Déposer et vérifier"]
  DEPOSER --> ROMO["6 · Échanger avec Romo<br/>TCP"]
  ROMO -. "demande une forme" .-> CHOISIR
  DATA["7 · Données et entraînement"] -.-> PRENDRE
  SIM["8 · Tester sans le bras"] -.-> PRENDRE
```

| Fichier | Processus |
|---|---|
| [01-preparer-seance.md](01-preparer-seance.md) | caméras recalées, photo du tapis vide, tests du bras |
| [02-voir-pieces.md](02-voir-pieces.md) | image du dessus → pièces, conformes ou non |
| [03-choisir-piece.md](03-choisir-piece.md) | file d'attente, modes, case de chaque forme |
| [04-prendre.md](04-prendre.md) | posture cible, SmolVLA, pièce tenue, serrage v4, retrait après un raté |
| [05-deposer-verifier.md](05-deposer-verifier.md) | trajet rejoué, lâcher centré, mesure après dépose |
| [06-echanger-romo.md](06-echanger-romo.md) | dialogue TCP, repère du point rouge, angle envoyé |
| [07-donnees-entrainement.md](07-donnees-entrainement.md) | enregistrer, préparer, entraîner sur Runpod, choisir le modèle |
| [08-tester-sans-bras.md](08-tester-sans-bras.md) | jumeau MuJoCo, Rerun, simulation de Romo, comparateur Gemini |

**Un seul processus en séance.** Le menu « 1 Lancer la cellule » enchaîne 1, puis `so101 auto`, qui lance
`scripts/rollout_v2.py --session`. Le modèle est chargé une fois. La boucle de LeRobot (30 Hz) et le contrôleur partagent
un objet `Bridge`. La page locale `http://127.0.0.1:8765` montre tout et règle en direct.

**Fichiers sources** : `robot_control/menu.py`, `robot_control/modes/auto_mode.py`, `scripts/rollout_v2.py`,
`robot_control/auto/session.py`, `robot_control/auto/controller.py`, `robot_control/auto/web.py`.

**Non validé sur le bras** : aucun taux de réussite mesuré. Le tri orchestré par Romo (6), le serrage v4 par défaut (4)
et l'angle par contour (6) n'ont jamais été essayés avec les deux robots.

**Règle** : tout commit qui change un processus met à jour son fichier ici, dans le même commit ([AGENTS.md](../../AGENTS.md)).
