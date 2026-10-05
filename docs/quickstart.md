# Guide de démarrage rapide — Launcher SO-101

> **Note (octobre 2026)** : le menu a été réorganisé (Installer ce PC, Test moteurs, Caméras, …). La référence à jour est [roadmap-entrainement.md](roadmap-entrainement.md) ; les commandes `so101 …` ci-dessous restent valables.

## Menu interactif

Lancez simplement `so101` (sans argument) : un menu propose Test moteurs, Téléopération, Configuration, Record vidéo, Contrôle clavier, et `h` affiche l'aide. Chaque entrée exécute la commande équivalente (affichée avant exécution), donc tout ce qui suit reste utilisable à la main.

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

### Option rapide : tout en une fois

```powershell
so101 setup --follower-id mon_bras_follower --leader-id mon_bras_leader
```

Ça enchaîne : détection des ports des deux bras (plus besoin de chercher le
COM à la main), calibration du follower, calibration du leader. À la fin,
vous êtes prêt pour `check` puis `manual`. Le détail de chaque étape ci-dessous
si vous préférez les lancer séparément (ou si `setup` échoue sur l'une d'elles).

### Étape par étape

1. **Détecter les ports** (remplace `lerobot-find-port` — plus besoin de
   deviner si le follower est sur COM3 ou COM4, ni de le refaire à la main
   à chaque session) :

   ```powershell
   so101 ports --follower-id mon_bras_follower --leader-id mon_bras_leader
   ```

   Le programme demande de débrancher un câble à la fois pour identifier
   quel port disparaît, puis **mémorise** le port par numéro de série USB
   (stable même si la lettre COM change plus tard). Une fois fait, les
   commandes suivantes n'ont plus besoin de `--port` : `--id` suffit, le port
   est retrouvé automatiquement. `--port COMx` reste utilisable pour forcer
   un port précis si besoin.

2. **Calibrer le bras follower** (une fois, ou après un remplacement de
   moteur — voir [calibration.md](calibration.md)) :

   ```powershell
   so101 calibrate --id mon_bras_follower
   ```

   Pour calibrer le leader (nécessaire avant `manual`) :

   ```powershell
   so101 calibrate --id mon_bras_leader --leader
   ```

3. **Lancer le garde-fou** avant toute autre manipulation :

   ```powershell
   so101 check --id mon_bras_follower
   ```

   Un `check` réussi reste valide 30 minutes (configurable dans
   `robot_control/config.py`, `CheckConfig.max_age`). Passé ce délai, ou si
   vous rebranchez le bras, relancez `check` avant `manual`, `debug` ou `run`.
   Par défaut, chaque articulation ne fait qu'un **petit mouvement** autour de
   la pose actuelle du bras (environ ±150 ticks), ce qui suffit à vérifier
   qu'elle répond, dans le bon sens, sans à-coup. Les articulations sont
   couplées : un balayage complet articulation par articulation peut pousser
   le bras contre lui-même ou la table (surcharge). Pour un balayage sur toute
   la plage, utilisez `so101 check --id ... --full`, après avoir placé le bras
   en pose dépliée (bras vertical, avant-bras horizontal, rien qui bloque).
   Comme `check` fait bouger le bras tout seul, le programme demande une confirmation avant de démarrer :
   dégagez l'espace de travail et ne retenez pas le bras. `--yes` saute cette
   confirmation pour un usage scripté/répété.

4. **Téléopération manuelle** (leader → follower) :

   ```powershell
   so101 manual --follower-id mon_bras_follower --leader-id mon_bras_leader
   ```

5. **Mode debug clavier** (pas de bras leader, une articulation à la fois) :

   ```powershell
   so101 debug --id mon_bras_follower
   ```

   Le programme affiche un exemple concret au démarrage. En résumé : les 6
   articulations sont numérotées 1 à 6 (affichées avec leur nom) ; tapez par
   exemple `1 +` puis Entrée pour avancer l'articulation 1
   (`shoulder_pan`) d'un pas, `1 -` pour reculer. `list` réaffiche les
   positions, `help` réaffiche les exemples, `quit` pour quitter. Les
   commandes s'entrent au clavier suivies d'Entrée plutôt qu'en frappe
   immédiate, pour rester fiable quel que soit le terminal utilisé.

## Dépannage : la chaîne de moteurs (`so101 motors`)

Si une commande échoue avec « Connexion au bras impossible… », le message
indique quels moteurs ne répondent pas et la cause probable (alimentation,
câble coupé après tel moteur, ou ID non configuré). Pour voir l'état de chaque
moteur :

```powershell
so101 motors --id mon_bras_follower
```

Résultat type :

```
Moteur          ID   Statut
shoulder_pan    1    OK
shoulder_lift   2    ABSENT (ne répond pas)
...
gripper         6    OK
```

Pour le leader, ajoutez `--leader` (et son `--id`).

**Configurer les IDs** (moteurs neufs, ou moteurs 2 à 5 « absents » alors que
1 et 6 répondent) :

```powershell
so101 motors --id mon_bras_follower --setup
```

Le programme demande de brancher **un seul moteur à la fois** sur la carte
(gripper d'abord, base en dernier), lui assigne son ID, vérifie qu'il répond,
puis passe au suivant. À la fin, rebranchez tous les moteurs en chaîne : il
refait le scan complet pour confirmer que la chaîne est bonne. Pour refaire un
seul moteur : `--setup --motor elbow_flex`.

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
