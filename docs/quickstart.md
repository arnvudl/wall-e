# Guide de démarrage rapide — Launcher SO-101

## Installation

Depuis la racine du projet, dans PowerShell :

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
```

Le script crée un environnement virtuel (`.venv`), installe LeRobot et ses
dépendances, puis vérifie que des ports série et des caméras sont détectés.
S'il signale une erreur d'installation, le message de `pip` affiché juste
au-dessus indique en général le paquet en cause.

## Premier lancement

Toutes les commandes se lancent avec l'environnement virtuel activé :

```powershell
.venv\Scripts\Activate.ps1
```

1. **Calibrer le bras follower** (une fois, ou après un remplacement de
   moteur — voir [calibration.md](calibration.md)) :

   ```powershell
   so101 calibrate --port COM3 --id mon_bras_follower
   ```

2. **Lancer le garde-fou** avant toute autre manipulation :

   ```powershell
   so101 check --port COM3 --id mon_bras_follower
   ```

   Un `check` réussi reste valide 30 minutes (configurable dans
   `robot_control/config.py`, `CheckConfig.max_age`). Passé ce délai, ou si
   vous rebranchez le bras, relancez `check` avant `manual`, `debug` ou `run`.

3. **Téléopération manuelle** (leader → follower) :

   ```powershell
   so101 manual --follower-port COM3 --follower-id mon_bras_follower --leader-port COM4 --leader-id mon_bras_leader
   ```

4. **Mode debug clavier** (pas de bras leader, une articulation à la fois) :

   ```powershell
   so101 debug --port COM3 --id mon_bras_follower
   ```

   Tapez `1 +` / `1 -` pour bouger l'articulation 1 (`shoulder_pan`), `list`
   pour réafficher les positions, `quit` pour quitter. Les commandes
   s'entrent au clavier suivies d'Entrée plutôt qu'en frappe immédiate, pour
   rester fiable quel que soit le terminal utilisé.

## Lire un échec du garde-fou (`check`)

Un message d'échec ressemble à :

```
Garde-fou : ÉCHEC — lancement bloqué. Détails :
  - [wrist_roll] homing_offset mesuré 142 hors tolérance (±20) par rapport au profil enregistré (100)
```

Il indique toujours, dans l'ordre : **quel moteur**, **quelle mesure**
(position brute, saut pendant le balayage, ou dérive de calibration), et la
**tolérance** utilisée. Actions possibles :

- **Position brute hors plage encodeur** → le moteur a probablement
  accumulé plusieurs tours ; vérifiez qu'il n'a pas été tourné à la main
  hors service, puis relancez `calibrate`.
- **À-coup ou inversion de sens pendant le balayage** → vérifiez le câblage
  et la fixation mécanique du moteur concerné avant de relancer `check`.
- **Dérive de calibration au-delà de la tolérance** → voir
  [calibration.md](calibration.md) pour savoir s'il faut recalibrer.

Le launcher refuse de démarrer `manual`, `debug` ou `run` tant que `check`
n'a pas réussi récemment (`--skip-check` existe pour du débogage avancé
uniquement — à éviter en usage normal).

## Important — non testé sur matériel réel

Ce launcher a été écrit et testé (tests automatisés, `pytest`) sans accès au
robot. La logique du garde-fou est validée contre un bus moteur simulé, mais
le comportement réel des moteurs Feetech, la précision de la calibration et
le fonctionnement de `manual`/`debug` doivent être vérifiés lors du premier
essai au labo B05-06 avant toute utilisation en conditions réelles.
