# SO-101 Robotic Project — Pôle IA

Projet « Intégration Robotique & IA » (HELMo, Bac 3 IA, cours de G. Baltus) :
cellule de conditionnement pilotée par un bras SO-101 (LeRobot), en
collaboration avec le pôle Robotique (P-Robo, bras Stäubli) sur la zone d'échange.

**Documentation principale : [docs/roadmap-entrainement.md](docs/roadmap-entrainement.md)**
(feuille de route, choix des modèles, entraînement, garde-fous, calendrier).

**Checklist à suivre, étape par étape :** [docs/checklist.md](docs/checklist.md).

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

Dans le menu : **1. Installer ce PC** (calibrations des bras du dépôt, ports, caméras
reconnues automatiquement), puis **2. Test moteurs** et **3. Caméras → Recaler**.

Ne **jamais recalibrer** les bras sur un nouveau PC : les modèles ont appris avec les
calibrations versionnées dans [`calibration/`](calibration/).

## Structure

- [`robot_control/`](robot_control/) — le programme `so101` (menu, garde-fou, enregistrement,
  préparation des données, commandes d'entraînement, test des modèles, recalage des caméras).
- [`calibration/`](calibration/) — l'état de la cellule partagé entre les PC : calibrations des
  bras, numéros de série des adaptateurs USB, image de référence de chaque caméra.
- [`docs/`](docs/) — documentation (français).
- [`tests/`](tests/) — tests automatisés (sans matériel).
- [`vision/`](vision/), [`sorting/`](sorting/), [`communication/`](communication/) — à venir
  (YOLO, tri, protocole TCP/IP avec le P-Robo).

## Tests

```powershell
.venv\Scripts\python.exe -m pytest
```
