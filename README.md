# SO-101 Robotic Project, Pôle IA

Projet « Intégration Robotique & IA » (HELMo, Bac 3 IA, cours de G. Baltus) :
cellule de conditionnement pilotée par un bras SO-101 (LeRobot), en
collaboration avec le pôle Robotique (P-Robo, bras Stäubli) sur la zone d'échange.

**Documentation** (dossier [`docs/`](docs/)) :

| Document | Pour quoi |
|---|---|
| [v1.md](docs/v1.md) | Tout ce qui a été fait jusqu'au premier modèle (cellule, programme, données, SmolVLA, problèmes connus) |
| [entrainement-runpod.md](docs/entrainement-runpod.md) | Entraîner sur Runpod : la procédure et les erreurs à ne pas refaire |
| [strategie.md](docs/strategie.md) | La stratégie, en simple, avec schémas |
| [rapport-technique.md](docs/rapport-technique.md) | **3-Monkeys**, version scientifique : formulation, formules expliquées, protocole, références |
| [tableau/tableau-3-singes.html](docs/tableau/tableau-3-singes.html) | Le tableau blanc animé (three.js) : les formules en 8 tableaux vulgarisés ; à ouvrir dans un navigateur |
| [defi-3-singes.md](docs/defi-3-singes.md) | Le problème expliqué à tout le monde, sous forme de défi, et les solutions |
| [seance-2026-10-19.md](docs/seance-2026-10-19.md) | La prochaine séance : tester v1 et décider la suite |

L'historique est dans [CHANGELOG.md](CHANGELOG.md). Les anciens documents (feuilles de route,
checklist, guides) : `git checkout docs-v1 -- docs/`.

**Règles de travail sur le dépôt** (agents IA et équipe) : [AGENTS.md](AGENTS.md).

## Installer sur un nouveau PC (Windows)

Prérequis : [Python 3.12](https://www.python.org/downloads/) (cocher « Add python.exe to PATH ») et Git.

```powershell
git clone https://github.com/arnvudl/wall-e.git
cd wall-e
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
.venv\Scripts\Activate.ps1
hf auth login
so101
```

Dans le menu, la première fois : **5. Plus → 4. Installer ce PC** (calibrations des bras du dépôt,
ports, caméras reconnues automatiquement). Ensuite, à chaque séance : **1. Préparer la séance**
(moteurs, garde-fou, recalage des caméras), puis **2. Enregistrer** (le plan v2 avec les compteurs).

Ne **jamais recalibrer** les bras sur un nouveau PC : les modèles ont appris avec les
calibrations versionnées dans [`calibration/`](calibration/).

## Structure

- [`robot_control/`](robot_control/) : le programme `so101` (menu, garde-fou, enregistrement,
  préparation des données, commandes d'entraînement, test des modèles, recalage des caméras).
- [`calibration/`](calibration/) : l'état de la cellule partagé entre les PC : calibrations des
  bras, numéros de série des adaptateurs USB, image de référence de chaque caméra.
- [`docs/`](docs/) : documentation (français).
- [`tests/`](tests/) : tests automatisés (sans matériel).
- [`vision/`](vision/), [`sorting/`](sorting/), [`communication/`](communication/) : à venir
  (YOLO, tri, protocole TCP/IP avec le P-Robo).

## Tests

```powershell
.venv\Scripts\python.exe -m pytest
```
