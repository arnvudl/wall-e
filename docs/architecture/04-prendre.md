# 4 · Prendre

Au début de l'essai, la scène est lue une fois :
- la pièce cible ;
- sa **posture cible** (4 angles), calculée par le traducteur à partir de sa position. C'est le polynôme v2 par défaut,
  ou le v3 par cinématique inverse si `SO101_TRANSLATOR=v3` ;
- les autres pièces, **effacées** des trois images, comme à l'entraînement.

Plongée selon la distance (réglage, **éteint par défaut**) : la posture cible peut être abaissée avant d'être donnée au
modèle. Descente = « Grasp lower » + « Dive / 100 mm » × (distance à la base − « Dive from ») / 100, comptée seulement
au-delà de « Dive from » (200 mm par défaut), 30 mm au plus. Seuls l'épaule et le coude bougent, la pince ne se décale pas
sur le côté. La descente appliquée et la distance sont notées dans l'enregistrement.

SmolVLA reçoit ces images, l'état des moteurs et la posture cible. Il calcule ses paquets d'ordres en asynchrone, avec
un bruit de **0,55** par défaut.

La pince est surveillée. **v4, « serrage » (firm grip) par défaut** : dès que le modèle commence à fermer près de la
pièce, il n'est plus interrogé. Le bras est tenu où le modèle l'a amené et la pince se ferme franchement en 0,2 s.
Pièce tenue : le modèle est coupé et le trajet de dépose prend la main (5).

Pièce ratée (ADR-002) : une seule fermeture par essai. Le bras ouvre, monte tout droit, puis se replie au repos par
au-dessus, sans balayer le tapis. Il ne cherche pas sur place.

```mermaid
flowchart TD
  CIBLE["Cible (3)"] --> SCENE["Scène lue une fois :<br/>posture cible (traducteur),<br/>autres pièces effacées"]
  SCENE --> PLONGE["Plongée selon la distance<br/>(éteinte par défaut)"]
  PLONGE --> VLA["SmolVLA asynchrone<br/>bruit 0,55"]
  VLA --> FERME{"Le modèle commence<br/>à fermer ?"}
  FERME -- "oui (v4)" --> SERRE["Bras tenu,<br/>pince serrée en 0,2 s"]
  SERRE --> TENUE{"Pièce tenue ?<br/>plage de la paire de doigts"}
  TENUE -- oui --> DEPOSE["5 · Déposer"]
  TENUE -- non --> RETRAIT["Ouvrir, monter,<br/>revenir au repos"]
  RETRAIT --> RESULT["Raté : retour à 3"]
  class TENUE,RETRAIT guard
  classDef guard fill:#fde2e2,stroke:#c00,color:#600
```

Réglages de la page qui agissent ici : bruit (0,50 · 0,55 · 0,60, et bruit réduit près de la cible), synchrone ou
asynchrone, étapes de calcul, vitesse, force et vitesse de la pince, « Grasp lower », « Dive from » et « Dive / 100 mm », « Finish grasp » (`off`, `serrage`, `geometrie` ;
un choix enregistré reste prioritaire sur le défaut), visée et roulis du triangle (désactivés).

**Fichiers sources** : `robot_control/target/live_scene.py` (`read_scene`), `robot_control/target/translator.py`,
`robot_control/target/ik_translator.py`, `robot_control/target/masked_dataset.py` (`regions_for`),
`robot_control/auto/chunker.py`, `robot_control/auto/noise.py`, `robot_control/target/trial.py` (`V2Trial`, `GraspWatch`,
`lifted_posture`, `retreat_path`), `robot_control/target/drops.py` (`dive_mm`, `lower_posture`), `robot_control/target/finish.py`, `robot_control/link/fingers.py`,
`robot_control/auto/session.py` (`SessionLoop`), `scripts/rollout_v2.py`,
[ADR-002](../adr/ADR-002-prise-ratee-retrait-securise-verification.md).

**Non validé** : aucun taux de réussite mesuré. Le serrage v4 par défaut n'a pas été essayé en séance sur les deux robots :
son effet sur les prises reste à mesurer ([guides/seance-pince-v4.md](../guides/seance-pince-v4.md)). La plage « pièce tenue »
dépend des doigts montés et se mesure par PC (`robot_control_data/link/fingers.json`, hors Git). La plongée n'a jamais été
essayée sur le bras ; la posture cible n'est qu'une entrée du modèle, qui peut ne pas la suivre.
