# SO-101 Robotic Project, Pôle IA

Projet « Intégration Robotique & IA » (HELMo, Bac 3 IA, cours de G. Baltus) :
cellule de conditionnement pilotée par un bras SO-101 (LeRobot), en
collaboration avec le pôle Robotique (P-Robo, bras Stäubli) sur la zone d'échange.

**Documentation** : [`docs/README.md`](docs/README.md), l'index d'une page. Pour comprendre la cellule, commencer par la
[carte d'ensemble](docs/architecture/00-carte.md) : un schéma court par processus (préparer, voir, choisir, prendre, déposer,
échanger avec Romo, données, tests sans le bras). La stratégie en une page : [docs/strategie.md](docs/strategie.md).
L'historique est dans [CHANGELOG.md](CHANGELOG.md).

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

Dans le menu, la première fois : **4. Plus → 2. Installer ce PC** (calibrations des bras du dépôt,
ports, caméras reconnues automatiquement). Ensuite, à chaque séance : **1. Lancer la cellule** (recalage des
caméras, photo de la cellule vide, mode automatique). Pour tester le bras (moteurs, puis petit mouvement de chaque
articulation et de la pince) : **4. Plus → 4. Tester le bras**, à faire après un choc, un câble rebranché ou un doute.

Ne **jamais recalibrer** les bras sur un nouveau PC : les modèles ont appris avec les
calibrations versionnées dans [`calibration/`](calibration/).

## Structure

- [`robot_control/`](robot_control/) : le programme `so101` (menu, garde-fou, enregistrement,
  préparation des données, commandes d'entraînement, test des modèles, recalage des caméras).
- [`calibration/`](calibration/) : l'état de la cellule partagé entre les PC : calibrations des
  bras, numéros de série des adaptateurs USB, image de référence de chaque caméra.
- [`docs/`](docs/) : documentation (français).
- [`tests/`](tests/) : tests automatisés (sans matériel).
- [`communication/`](communication/) : le protocole avec le robot Romo (`robot_control/link/`).
- [`vision/`](vision/), [`sorting/`](sorting/) : dossiers réservés, un README seulement (la détection est dans `robot_control/target/`, sans YOLO).

## Modèle 3D du bras (jumeau, traducteur v3, v4)

Il n'est pas dans Git et `setup.ps1` ne l'installe pas. Sur un nouveau PC, dans le dossier du projet :

```powershell
git clone https://github.com/TheRobotStudio/SO-ARM100 robot_control_data/so101_model_src/SO-ARM100
git -C robot_control_data/so101_model_src/SO-ARM100 checkout a758567c3978dfeefe282ede0500085a48fe8f78
```

Le programme lit `Simulation/SO101/` (`so101_new_calib.xml`, `so101_new_calib.urdf`, `assets/`). Vérifié le 30/11 :
ces deux fichiers et les 13 maillages du PC d'Arnaud sont identiques à cette révision. L'installation complète sur un
autre PC n'a pas encore été essayée. MuJoCo est installé par `setup.ps1` (option `sim` de `pyproject.toml`).

## Tests

```powershell
.venv\Scripts\python.exe -m pytest
```


## Bruit du modèle et réglages pendant une session

`so101 auto` utilise l'inférence asynchrone et un bruit de **0,55** par défaut (`robot_control/auto/noise.py`), jugé
nettement meilleur que 1 sur le bras le 16/11. Le changer : `--noise-scale 0.5` ou `0.6` ; revenir au bruit d'origine :
`--noise-scale 1`. L'option expérimentale `--near-noise-scale 0.3` réduit le bruit près de la posture cible ; elle est
désactivée par défaut et exige un modèle avec cible (10 valeurs). Modèle par défaut : `smolvla_formes_v2_cible_reg_step2000`,
à nommer explicitement avec `--model` pour en essayer un autre. Les poids du modèle ne changent pas.

Dans la page du mode automatique (menu **1 Lancer la cellule**), le panneau **Réglages en direct** propose les bruits
0,50 · 0,55 · 0,60 ou une valeur au curseur, puis **Appliquer les réglages**. Le bruit et les étapes de calcul s'appliquent au
prochain calcul, le choix synchrone/asynchrone à la prochaine pièce. Modifier les réglages ne lance pas le bras : **Marche /
Arrêter** restent séparés. Les changements sont notés dans `robot_control_data/auto/settings-history.jsonl`. Changer de
modèle exige une nouvelle session. Le protocole de comparaison (une seule chose à la fois) est dans
[docs/rapport-technique.md](docs/rapport-technique.md), section 10. Ce que chaque réglage touche : [schéma 4](docs/architecture/04-prendre.md).

### Comparaison visuelle Gemini (facultative)

Dans la page du mode automatique, ouvrir **Comparaison Gemini**, puis cliquer **Analyser avec Gemini**.
Le programme envoie à Google la dernière image de détection, affiche les centres locaux et ceux proposés
par Gemini sur une image figée et mesure leur écart en pixels. Ce bouton ne lance ni ne corrige le bras.
Le traitement cloud tourne séparément ; une requête à la fois, jamais de déclenchement automatique.

Configurer soi-même `GEMINI_API_KEY` dans l'environnement du PC qui lance `so101`, puis relancer ce
processus. Aucun champ de clé dans la page, aucun secret à mettre dans le dépôt. Le compte facturé est
celui du projet Google de la clé. Le plafond **local persistant de 0,50 $ de réserve majorée** n'est pas
un plafond Google ni une facture : il inclut les réponses potentiellement facturées même si elles échouent.
Pendant une analyse, **Annuler** libère la page (la demande déjà partie peut être facturée). Tout est gardé dans
`robot_control_data\auto\gemini\` : `analyses.jsonl`, `budget.json` et les images envoyées et annotées (`images\`).
Ce dossier peut être copié tel quel pour être relu ailleurs.

Les détails et les limites sont en [section 8.1 du rapport](docs/rapport-technique.md#81-comparateur-gemini-hors-pilotage).
