# SO-101 Robotic Project — Pôle IA

Projet "Intégration Robotique & IA" (Helmo, Bac 3 IA) : cellule de
conditionnement pilotée par un bras SO-101, en collaboration avec le pôle
Robotique (P-Robo, bras Stäubli) sur la zone d'échange.

## Structure

- [`robot_control/`](robot_control/) — launcher de contrôle du bras SO-101 :
  modes `check` (garde-fou), `calibrate`, `manual`, `debug`, `run` (stub).
  Voir [docs/quickstart.md](docs/quickstart.md).
- [`vision/`](vision/) — détection/classification des formes (à venir).
- [`sorting/`](sorting/) — politique de tri (à venir).
- [`communication/`](communication/) — protocole TCP/IP avec le P-Robo (à venir).
- [`docs/`](docs/) — documentation opérateur (français) et specs de design.
- [`tests/`](tests/) — tests automatisés (garde-fou testé sans matériel via un bus simulé).

## Démarrage rapide

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
```

Puis suivre [docs/quickstart.md](docs/quickstart.md).

## Tests

```powershell
.venv\Scripts\python.exe -m pytest
```
