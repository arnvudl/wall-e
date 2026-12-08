# 1 · Préparer la séance

Le menu « 1 Lancer la cellule » fait trois choses dans l'ordre :
1. recaler et valider les trois caméras du modèle, puis la DJI de mesure si son profil de production est activé :
   chaque vue passe en direct avec sa référence. La DJI attend une confirmation manuelle Entrée, sans exiger le statut vert ;
2. photographier le tapis vide. Cette photo sert de fond à la détection et à la correction d'éclairage, d'où une
   photo neuve à chaque démarrage ;
3. démarrer le mode automatique.

Les tests du bras (moteurs, puis garde-fou `check` qui bouge un peu chaque articulation) ne sont plus lancés à chaque
démarrage depuis le 23/11 : menu « 4 Plus → 4 », après un choc, un câble rebranché ou un doute.

Les calibrations des caméras et de la scène (`calibration/twin/`) et le zéro de Romo (`calibration/link/romo_frame.json`)
sont mesurés une fois et versionnés. On ne les refait pas à chaque séance.

```mermaid
flowchart TD
  MENU["Menu 1 · Lancer la cellule"] --> ALIGN["Valider les 3 vues du modèle<br/>puis DJI si activée"]
  ALIGN --> VIDE["Photo du tapis vide<br/>robot_control_data/vide/"]
  VIDE --> GARDE{"3 vues + DJI activée validées,<br/>photo vide, carte graphique ?"}
  GARDE -- non --> REFUS["Refus de démarrer"]
  GARDE -- oui --> AUTO["so101 auto<br/>ou --compare-dji CONFIG<br/>sans lien Romo"]
  TEST["Plus → 4 · moteurs<br/>et garde-fou check"] -. "si doute" .-> MENU
  CALIB["Calibrations versionnées<br/>twin/ · link/romo_frame.json"] -.-> AUTO
  DJI["DJI : 4e contrôle du menu 1<br/>paquets invalides filtrés<br/>Entrée valide, Q annule"] -. "fermer le guide avant" .-> AUTO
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


### Retrouver la position de la DJI le lendemain

`python scripts/dji_compare.py save-reference CONFIG` conserve une copie exacte de la photo vide
associée à l’étalonnage DJI dans le sous-dossier `alignment/` du profil, avec hauteur (26 cm),
résolution, recadrage propre au profil, dimensions du carré, source et empreinte de l’image. Ce chemin
ne remplace ni la photo vide ni la calibration. Une autre image ne peut pas écraser cette référence.

Avant le mode automatique, carré vide et bras au repos : `python scripts/dji_compare.py align CONFIG`.
La fenêtre DJI seule affiche les contours de référence magenta ; Espace alterne contours,
mélange et direct, Q ferme. Les appariements se font sur la zone du tapis et du marqueur, pas sur
le sol ou les câbles. Le vert exige un décalage d’au plus 2 px, une rotation d’au plus 0,4°, une
échelle à 1 % près et la validation du repère fixe sur sept images. Ce guide n’ouvre ni moteurs
ni TCP et ne change jamais l’étalonnage. Fermer le guide avant le comparatif pour libérer la DJI.
Conserver le même mode webcam, le cadrage du profil et le champ/zoom ; recaler par l’image et le marqueur, pas
seulement par la hauteur approximative du pied. Si le vert ne peut pas être retrouvé, une nouvelle
préparation DJI séparée sera nécessaire. Code : `robot_control/auto/dji_alignment.py`.

La commande `python scripts/dji_compare.py measure CONFIG --shape triangle` acquiert seulement
un lot DJI, bras maintenus immobiles/hors tension par l’opérateur : aucun port série ni TCP.
Sept PNG originaux et un JSON (profil, empreinte, résolution, mesure/refus) restent hors Git.
Les étapes exactes à 26 cm sont dans [le guide des outils](../guides/outils.md#dji-osmo-action-6-à-26-cm--essai-immobile-et-preuve-pia).


### Quatrième caméra intégrée au lancement normal (8 décembre)

Le menu `so101` → **1 Lancer la cellule** appelle `so101 cameras --align`. Après validation des
vues dessus, paysage et PC, `modes/camera_check.py:align_production_dji` lit le même fichier local
`robot_control_data/link/dji.json` que le fournisseur de production. Si la DJI est activée, elle
s’ouvre seule, avec son profil et sa référence dédiée : les indicateurs sont une aide,
puis l’opérateur presse **Entrée** pour confirmer son placement même sans statut vert. Espace ou O change l’affichage. Q/Échap, fermeture de fenêtre,
caméra indisponible ou vue non validée renvoient un échec et le menu ne lance pas la cellule.
Entrée est une confirmation visuelle manuelle, pas une acceptation métrologique. Les contrôles
de fraîcheur, repère et coordonnées sont conservés dans la mesure de production. La capture est libérée avant la photo vide et le lancement automatique.

Sans DJI activée sur ce PC, le contrôle garde ses trois vues et le dit explicitement. Les trois
entrées SmolVLA, le fichier des indices caméra et les tests moteurs de Plus → 4 restent indépendants.
La photo vide du menu concerne les trois vues du modèle : ce lancement ne remplace jamais la
référence de calibration DJI. Le guide de diagnostic seul (`dji_compare.py align CONFIG`) garde
son mode Q pour fermer ; c’est le contrôle de démarrage qui exige une validation.

Validation logicielle : touches, ordre trois vues puis DJI, annulation/erreur bloquante, mode sans
DJI, simulation d’Entrée sur sept images et libération du flux. La séquence complète avec fenêtres
et gestes de l’opérateur est encore à confirmer en séance ; aucun bras déplacé par les tests.

Le lecteur DJI partage désormais `hardware/dji.py:decoded_frames` avec la mesure : un paquet
vidéo invalide est ignoré, sans produire d’image. Le guide efface alors son tampon et sa validation
antérieure ; sept nouvelles images valides sont requises pour rétablir les indicateurs. Entrée reste une confirmation manuelle. Trente paquets invalides
consécutifs ou une erreur du périphérique restent bloquants. Cette récupération est testée avec
paquets simulés ; la reprise du vrai flux après l’erreur observée reste à confirmer.
