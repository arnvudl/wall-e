# 1 · Préparer la séance

Le menu « 1 Lancer la cellule » fait trois choses dans l'ordre :
1. recaler les caméras : chaque caméra est comparée en direct à son image de référence, puis on la déplace jusqu'à ce
   que le contour coïncide ;
2. photographier le tapis vide. Cette photo sert de fond à la détection et à la correction d'éclairage, d'où une
   photo neuve à chaque démarrage ;
3. démarrer le mode automatique.

Les tests du bras (moteurs, puis garde-fou `check` qui bouge un peu chaque articulation) ne sont plus lancés à chaque
démarrage depuis le 23/11 : menu « 4 Plus → 4 », après un choc, un câble rebranché ou un doute.

Les calibrations des caméras et de la scène (`calibration/twin/`) et le zéro de Romo (`calibration/link/romo_frame.json`)
sont mesurés une fois et versionnés. On ne les refait pas à chaque séance.

```mermaid
flowchart TD
  MENU["Menu 1 · Lancer la cellule"] --> ALIGN["Recaler les 3 caméras<br/>sur calibration/cameras/"]
  ALIGN --> VIDE["Photo du tapis vide<br/>robot_control_data/vide/"]
  VIDE --> GARDE{"3 caméras, photo vide,<br/>carte graphique ?"}
  GARDE -- non --> REFUS["Refus de démarrer"]
  GARDE -- oui --> AUTO["so101 auto<br/>ou --compare-dji CONFIG<br/>sans lien Romo"]
  TEST["Plus → 4 · moteurs<br/>et garde-fou check"] -. "si doute" .-> MENU
  CALIB["Calibrations versionnées<br/>twin/ · link/romo_frame.json"] -.-> AUTO
  class GARDE,REFUS guard
  classDef guard fill:#fde2e2,stroke:#c00,color:#600
```

**À ne jamais faire** : recalibrer les bras sur un nouveau PC. Les modèles ont appris avec les calibrations de `calibration/`.

**Fichiers sources** : `robot_control/menu.py` (`_launch`, `ARM_TEST_STEPS`), `robot_control/modes/camera_check.py`,
`robot_control/vision/camera_alignment.py`, `robot_control/target/live_scene.py` (`capture_empty_cells`),
`robot_control/modes/auto_mode.py` (`run_auto_real`), `robot_control/modes/check.py`, `robot_control/modes/workflows.py`
(`run_install`), `robot_control/twin/calibration.py`, `scripts/calibrate_twin.py`.

**Non validé** : l'installation complète sur un autre PC que celui d'Arnaud n'a pas été essayée. Le zéro de Romo
(point rouge) est à remesurer si le tapis ou le ruban bouge ; son écart de 16 mm en Y avec l'origine de
`calibration/twin/scene.json` n'est **pas vérifié à la règle** (voir [6](06-echanger-romo.md)).

Le mode explicite `--compare-dji CONFIG` utilise une référence DJI séparée préparée par `scripts/dji_compare.py`. Il refuse une préparation manquante, désactive le lien Romo et conserve la confirmation de mouvement habituelle. Il ne fonctionne pas dans le jumeau. Le détail de l’essai est dans [5](05-deposer-verifier.md).
