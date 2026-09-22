# Procédure de recalibration

## Quand relancer `calibrate`

- **Après un `check` en échec** signalant une dérive de calibration
  (`homing_offset`, `range_min` ou `range_max` hors tolérance).
- **Après un remplacement ou démontage** d'un moteur (le nouveau moteur n'a
  pas les mêmes offsets que l'ancien).
- **Après un choc ou un blocage mécanique** ayant pu déplacer un moteur sans
  passer par le logiciel (ex. arrêt d'urgence pendant un mouvement).
- **Après une réinstallation** de l'environnement sur une nouvelle machine
  (le fichier de calibration est local à la machine, sous le dossier de
  cache LeRobot — voir plus bas).

Ce n'est **pas nécessaire** de recalibrer à chaque lancement : c'est le rôle
de `check` de vérifier que la calibration existante est toujours valable.

## Lancer la calibration

```powershell
so101 calibrate --port COM3 --id mon_bras_follower
```

Suivez les instructions à l'écran (identiques à `lerobot-calibrate`) :

1. Placez le bras à mi-course sur chaque articulation, puis appuyez sur
   Entrée.
2. Bougez chaque articulation (sauf `wrist_roll`, qui fait un tour complet
   par construction) sur toute sa plage de mouvement, lentement, jusqu'à
   avoir couvert les deux butées.
3. Appuyez sur Entrée pour terminer l'enregistrement.

Le profil est écrit par LeRobot dans son dossier de cache habituel
(`%USERPROFILE%\.cache\huggingface\lerobot\calibration\robots\so_follower\<id>.json`
par défaut, ou l'emplacement pointé par la variable d'environnement
`HF_LEROBOT_CALIBRATION` si elle est définie) — c'est ce même fichier que
`check` relit ensuite pour comparer l'état courant du bras.

## Interpréter un échec de calibration

- **La commande s'arrête avec une erreur de connexion** → vérifiez le port
  COM (`--port`) et que rien d'autre n'utilise déjà le port série
  (fermez tout autre programme LeRobot ou moniteur série ouvert).
- **Une articulation ne semble pas bouger pendant l'enregistrement des
  plages** → vérifiez son câblage et qu'elle n'est pas bloquée
  mécaniquement avant de recommencer.
- **`check` échoue encore juste après une calibration réussie** → la
  tolérance par défaut (`CheckConfig.tolerance_ticks` dans
  `robot_control/config.py`) est peut-être trop stricte pour le jeu que vous
  observez normalement entre deux lectures ; ajustez-la après quelques
  essais réels plutôt qu'en changeant le code du garde-fou lui-même.
