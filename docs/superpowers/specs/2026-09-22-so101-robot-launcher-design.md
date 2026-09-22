# SO-101 Robot Launcher — Design

Date: 2026-09-22
Auteur: Arnaud Leroy (P-IA)
Contexte: Projet "Robotique & IA" (Helmo, Bac 3 IA) — cellule de conditionnement, pôle IA.

## 1. Objectif et périmètre

Fournir un programme unique pour piloter le bras SO-101 (leader + follower) depuis un poste
Windows, avec plusieurs modes d'usage et un garde-fou de sécurité systématique avant toute
manipulation. Ce document couvre uniquement le **launcher de contrôle robot**
(`robot_control/`) : la vision, le tri des pièces et la communication TCP/IP avec le P-Robo
sont hors périmètre et seront spécifiés séparément (dossiers placeholders posés maintenant
pour fixer la structure finale du repo).

Hors périmètre explicite de cette étape :
- Détection/classification des formes (vision).
- Politique de tri / imitation learning.
- Protocole TCP/IP avec le P-Robo.
- Implémentation réelle du mode `run` (pipeline complet) — seul un stub est livré.

## 2. Contraintes connues

- Environnement de dev et d'exécution : **Windows**, aucune machine Linux utilisée par
  l'équipe (malgré la machine Ubuntu mentionnée comme ressource labo dans l'énoncé).
- **Pas d'accès physique au robot** au moment de l'implémentation : la logique doit être
  testable via un bus moteur simulé (mock), la validation réelle se fera au labo B05-06.
- Écosystème imposé/recommandé : LeRobot (`https://huggingface.co/docs/lerobot`), extras
  Feetech pour les moteurs STS3215 du SO-101.
- Code en anglais (conventions, cohérent avec LeRobot) ; documentation utilisateur
  (quickstart, procédure de calibration) en français.

## 3. Approche technique

Intégration via l'**API Python directe de LeRobot** (`lerobot.robots.so_follower.SOFollower`
et alias `SO101Follower`/`SO101Leader`, `lerobot.motors.motors_bus`), plutôt que par
sous-processus autour des commandes CLI (`lerobot-calibrate`, `lerobot-teleoperate`).

Raison : le mode `check` (garde-fou) a besoin de primitives bas niveau qui n'existent qu'en
Python (`bus.read("Present_Position", normalize=False)`, `bus.read_calibration()`,
`bus.record_ranges_of_motion()`) — il n'y a pas d'équivalent CLI. Faire aussi transiter
`calibrate` et `manual` par la même API évite de mélanger deux styles d'intégration et
permet au garde-fou de réutiliser directement les mêmes objets (`robot.calibration`) que
`calibrate` vient d'écrire, sans risque de divergence de format.

Référence API vérifiée (doc LeRobot, branche `main`) :
- `Robot.connect(calibrate: bool)`, `.disconnect()`, `.calibrate()`, `.get_observation()`,
  `.send_action()`, `.is_calibrated()`.
- `MotorsBus.read(data_name, motor, normalize)`, `.sync_read(...)`, `.read_calibration()`,
  `.record_ranges_of_motion(...)`, `.reset_calibration(...)`.

## 4. Structure du repo (squelette complet)

```
SO-101 - Robotic Project/
├── robot_control/              ← launcher (implémenté dans cette itération)
│   ├── cli.py                  ← point d'entrée, sous-commandes
│   ├── hardware/
│   │   ├── bus.py              ← interface MotorBus + implémentation réelle + MockBus
│   │   └── session.py          ← connexion/déconnexion propre follower+leader
│   ├── modes/
│   │   ├── check.py            ← garde-fou
│   │   ├── calibrate.py
│   │   ├── manual.py
│   │   ├── debug_keyboard.py
│   │   └── run.py              ← stub
│   ├── safety/
│   │   └── preflight.py        ← état "dernier check réussi" (fichier horodaté)
│   └── config.py                ← ports, ids, tolérances, chemins de calibration
├── vision/                      ← placeholder, hors scope
├── sorting/                     ← placeholder, hors scope
├── communication/                ← placeholder, hors scope
├── docs/
│   ├── quickstart.md            ← FR
│   └── calibration.md           ← FR
├── scripts/
│   └── setup.ps1                ← PowerShell (Windows)
├── tests/
│   └── robot_control/           ← tests du garde-fou avec MockBus
├── requirements.txt / pyproject.toml
└── README.md
```

`robot_control` ne dépend ni de `vision/`, ni de `sorting/`, ni de `communication/`. Ces
trois dossiers restent des coquilles vides avec un `README.md` d'une ligne décrivant leur
rôle futur.

## 5. Modes

### `check` (garde-fou)

Exécuté systématiquement avant `manual`, `debug` et `run` (bloque le lancement sinon, sauf
flag explicite `--skip-check`).

1. Connexion sans calibration forcée (`robot.connect(calibrate=False)`), lecture brute de
   chaque moteur (`bus.read("Present_Position", normalize=False)`). Vérifie que la valeur
   brute reste dans la plage physique d'un tour — une valeur hors plage signale une
   accumulation multi-tours.
2. Balayage de chaque articulation sur sa plage connue (bornes issues du profil de
   calibration), par petits pas, avec relecture de position à chaque pas : détecte un
   à-coup ou une inversion de sens.
3. Comparaison au profil de calibration enregistré (`docs`/fichier écrit par `calibrate`) :
   si l'offset de homing ou les bornes mesurées dévient au-delà d'une tolérance
   configurable (`config.py`), échec explicite nommant le moteur, la mesure, la tolérance
   et l'action corrective attendue.
4. En cas de succès, écrit un état horodaté (`safety/preflight.py`) lu par les autres modes.

### `calibrate`

Appelle `robot.calibrate()` (même flux que `lerobot-calibrate` : position médiane puis
balayage manuel des bornes), persiste le profil au format standard LeRobot, au même endroit
que `check` le relit.

### `manual`

Boucle leader → follower (`leader.get_action()` puis `follower.send_action()` en continu),
précédée de la vérification du garde-fou.

### `debug` / `keyboard`

Pas de bras leader : sélection d'une articulation au clavier, incréments `+`/`-` ou flèches
(`send_action` relatif), tableau live des positions/angles affiché dans le terminal. Précédé
du garde-fou. La téléopération clavier LeRobot est documentée comme fonctionnelle sur
"a Windows desktop", donc pas de blocage attendu côté OS.

### `run`

Stub : vérifie le garde-fou, affiche que le pipeline complet (vision + tri + TCP/IP) n'est
pas encore branché, s'arrête proprement. Point d'accroche pour l'intégration future.

## 6. Installation (`scripts/setup.ps1`, Windows/PowerShell)

1. Crée le `.venv`, installe LeRobot (`pip install -e ".[feetech]"`) + libs vision de base.
2. Vérifie les ports série détectés (équivalent `lerobot-find-port`, remonte des `COM*` sous
   Windows).
3. Énumère les caméras via OpenCV (index 0/1/2) et compare au nombre attendu (3 Logitech
   C310), avertit sans bloquer si moins trouvées.
4. Remonte telles quelles les erreurs d'installation de dépendances plutôt que de les
   masquer (certains extras LeRobot sont plus testés sous Linux).

Si l'équipe utilise un jour la machine Ubuntu du labo, un `setup.sh` équivalent sera ajouté
à ce moment-là — non construit maintenant puisque l'équipe est 100% Windows.

## 7. Documentation livrée

- `docs/quickstart.md` (FR) : installation, premier lancement, comment lire un message
  d'échec du garde-fou.
- `docs/calibration.md` (FR) : quand relancer `calibrate`, comment interpréter un échec,
  où est stocké le profil.

## 8. Stratégie de test sans matériel

`hardware/bus.py` expose une interface minimale (`read_positions()`, `write_positions()`,
`read_calibration()`, `sweep_motor()`). Une implémentation réelle (`LeRobotBus`) s'appuie
sur `SOFollower`/`FeetechMotorsBus` ; une implémentation `MockBus` simule un bras avec
positions programmables et scénarios de panne (dépassement multi-tours, offset dérivé,
à-coup pendant le balayage).

`tests/robot_control/` couvre la logique du garde-fou contre `MockBus` (`pytest`, aucun
matériel requis) : cas nominal, dépassement multi-tours, offset hors tolérance, inversion de
sens détectée pendant le balayage.

Hors de portée des tests automatisés : comportement réel des moteurs Feetech, précision de
`record_ranges_of_motion`, latence de la boucle `manual`. À valider uniquement au labo avec
le robot branché — le quickstart le précise explicitement.

## 9. Livrables de cette itération

- Code source `robot_control/` (5 modes + garde-fou + config).
- Squelette du repo complet (`vision/`, `sorting/`, `communication/` en placeholders).
- `scripts/setup.ps1`.
- `docs/quickstart.md`, `docs/calibration.md`.
- `tests/robot_control/` (garde-fou testé sans matériel).
