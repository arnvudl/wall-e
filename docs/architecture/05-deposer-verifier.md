# 5 · Déposer et vérifier

Avant la prise, le contrôleur refuse de viser une case déjà occupée. Avec Romo, c'est un défaut. Il prépare le trajet de
dépose de la case ou de la poubelle. Ce trajet a été enregistré au leader, puis choisi parmi les démonstrations : c'est
celui qui lâche le plus près du centre de la case. Une copie est corrigée vers le centre (3 cm au plus), puis décalée du
réglage X/Y de la page (−10 à +10 mm). Si la cible n'est pas atteignable, l'essai est refusé avant la prise. Une fois la
pièce tenue, le modèle est coupé : le trajet est raccordé en douceur à la posture du bras, joué jusqu'au bout, puis le
bras revient au repos.

Après la dépose, une nouvelle image du dessus vérifie la case : une seule pièce, de la bonne forme, conforme, au centre
de la case. La mesure va dans `robot_control_data/auto/deliveries.jsonl`, et le programme ne remplace jamais une mesure
manquante par la cible. Avec Romo, ce contrôle de sous-case est remplacé par la mesure automatique du carré complet après stabilisation (6), avec reprises caméra sans abandon.

```mermaid
flowchart TD
  CIBLE["Cible + case (3)"] --> OCC{"Case libre ?"}
  OCC -- non --> STOP["Arrêt · défaut si Romo"]
  OCC -- oui --> PLAN["Trajet de la case :<br/>centré, + décalage X/Y,<br/>atteignable ?"]
  PLAN --> TENUE["Pièce tenue (4) :<br/>modèle coupé"]
  TENUE --> JOUE["Trajet rejoué, retour au repos<br/>réussi : compteur +1"]
  JOUE -- "Romo : stabilisation,<br/>mesure et envoi auto (6)" --> ROMO["Tout le carré ; refus caméra :<br/>attendre 2 s puis remesurer"]
  JOUE -- "démo : trajet exécuté" --> JOURNAL
  JOUE -- "hors Romo et hors démo" --> MESURE{"Image du dessus :<br/>1 pièce, bonne forme,<br/>conforme ou validée opérateur ?"}
  MESURE -- oui --> JOURNAL["deliveries.jsonl<br/>confirmation ou trajet démo"]
  MESURE -- non --> NON["À vérifier :<br/>tri maintenu, compteur inchangé"]
  class OCC,MESURE,STOP guard
  classDef guard fill:#fde2e2,stroke:#c00,color:#600
```

Réglages de la page qui agissent ici : décalage de dépose X/Y, hauteur de transport, vitesse vers la case et vers la poubelle,
case de chaque forme.

Le journal `deliveries.jsonl` contient aussi un champ `exchange_pose` dans l'ancien repère `exchange_bottom_left` (coin du
rectangle d'échange configuré). Il n'est plus envoyé à Romo : Romo reçoit les coordonnées du point rouge (6).

**Fichiers sources** : `robot_control/target/drops.py` (`DropPath`, `blend_from`, `center_drop`, `DropPlanner`),
`robot_control/auto/controller.py` (`_report_delivery`), `robot_control/auto/delivery.py` (`delivery_measurement`),
`robot_control/auto/state.py`, `robot_control/target/trial.py`.

**Non validé** : la précision du lâcher centré n'est mesurée que par la cinématique du bras, pas sur le tapis. Le réglage
X/Y n'a pas été calé en séance.

Hors Romo, une validation opérateur de la prise reste reconnue lors du contrôle de cette dépose : une seule pièce de la forme attendue doit être identifiée dans la case. Une mauvaise forme ou plusieurs pièces restent refusées. L’événement de dépose indique `operator_validated`.

Une dépose non confirmée par la vision augmente seulement le compteur `unconfirmed` affiché « à vérifier », pas `failed`. « Prises ratées » compte uniquement les essais dont le runner signale un échec. Chaque trajet conforme terminé est compté une seule fois dans `delivered`, avant toute mesure, y compris avec Romo ; une mesure manquante ne devient jamais une confirmation fictive. La remise à zéro efface également le compteur à vérifier.

En démo locale, les trajets terminés sont comptés comme déposes exécutées sans mesure métrologique après chaque pièce (`status=demo_executed`, `measurement_valid=false`). La zone est toujours observée pour vérifier sa case habituelle avant la prise ; aucun envoi à Romo.

Les compteurs déposées/jetées suivent le trajet terminé signalé par le runner, sans dépendre de la caméra. Hors Romo, une mesure refusée reste un diagnostic et ne coupe plus le tri. Un trajet interrompu ou raté n’est pas compté comme terminé.
