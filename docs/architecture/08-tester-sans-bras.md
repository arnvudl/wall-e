# 8 · Tester sans le bras

Tout ce qui peut être vérifié sans faire bouger le bras l'est d'abord :
- **Jumeau MuJoCo** : la cellule calibrée en 3D. Le simulateur rend les 3 caméras, un bras qui suit les ordres avec le
  retard des vrais moteurs, et les pièces. `so101 auto --jumeau` fait tourner **le même contrôleur** sur cette cellule
  simulée. `scripts/twin_trial.py` y essaie un modèle et `scripts/v4_twin.py` y rejoue les approches réelles pour comparer v4
  au modèle seul.
- **Rerun** : un épisode ou un essai en 3D, avec les ordres et les mesures de chaque moteur et la qualité de tous les
  épisodes avant un entraînement.
- **Romo simulé** : `scripts/simulate_romo.py` fait parler le faux Romo de Pierre, en local, à notre vrai lien et à
  notre vraie mesure caméra, sur des images de synthèse. Chaque `FORME_PRESENTE` est comparé à la vérité. Le double chat
  (`chat_ia.py` et `chat_romo.py`) rejoue le protocole à la main.
- **Comparateur Gemini** (facultatif, sur la page) : il envoie une image figée à Google et compare ses centres aux nôtres,
  en pixels. Il ne choisit pas la pièce et ne commande jamais le bras.
- **`pytest`** : les tests sans matériel, verts avant chaque commit.

```mermaid
flowchart TD
  CODE["Changement de code"] --> PYTEST{"pytest vert ?"}
  PYTEST -- oui --> TWIN["so101 auto --jumeau<br/>même contrôleur"]
  PYTEST -- oui --> TRIAL["twin_trial.py · v4_twin.py<br/>modèle dans MuJoCo"]
  PYTEST -- oui --> SIMROMO["simulate_romo.py<br/>faux Romo en local"]
  TRIAL --> RERUN["Rerun : 3D, ordres,<br/>mesures, qualité"]
  CHAT["chat_ia + chat_romo<br/>protocole à la main"] -.-> SIMROMO
  GEMINI["Comparateur Gemini<br/>image figée, pixels"] -. "avis seulement" .-> PAGE["Page du mode auto"]
  PYTEST -- non --> FIX["Pas de commit"]
  class PYTEST,FIX guard
  classDef guard fill:#fde2e2,stroke:#c00,color:#600
```

**Fichiers sources** : `robot_control/twin/` (`sim.py`, `rollout.py`, `dynamics.py`, `scene.py`, `calibration.py`),
`robot_control/auto/twin_world.py`, `robot_control/rerun_view/`, `scripts/twin_trial.py`, `scripts/v4_twin.py`,
`scripts/simulate_romo.py`, `robot_control/link/romo_fake.py`, `scripts/chat_ia.py`, `scripts/chat_romo.py`,
`robot_control/auto/vision_compare.py`. Commandes : [guides/outils.md](../guides/outils.md).

**Limites** :
- Le jumeau ne juge pas une prise : ses images diffèrent des vraies, la détection y est court-circuitée et les contacts
  sont approchés. Il sert à vérifier des trajets et la logique.
- La simulation de Romo utilise des images propres : sans vraie lumière, sans ombre et sans pièce voisine. Elle ne teste
  ni le vrai Romo ni le vrai réseau.
- Gemini consomme du crédit (clé `GEMINI_API_KEY` dans l'environnement, plafond local de 0,50 $). Il reste à essayer
  avec de vrais déplacements de caméra.

Profilage hors matériel : `python scripts/profile_vision.py <dossier-capture>` compare le calcul complet et l’arrêt sur refus sur les mêmes images ; aucune acquisition ni inférence GPU n’est mesurée.
