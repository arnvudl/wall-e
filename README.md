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
| [rapport-technique.md](docs/rapport-technique.md) | Architecture et fonctions actuelles : cellule, perception (filtres), modèle, exécution, page, mesures, références |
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
- [`vision/`](vision/), [`sorting/`](sorting/), [`communication/`](communication/) : à venir
  (YOLO, tri, protocole TCP/IP avec le P-Robo).

## Atelier virtuel (sans bras ni caméras)

Sur ce PC, MuJoCo et le modèle 3D sont installés. L’ancien atelier reste accessible en ligne de commande :

```powershell
so101 sim
```

Le navigateur ouvre l'atelier local sur la **démonstration complète** (10,4 s pour le cercle v1).
Appuyer sur **Lire** ; ralentir, avancer image par image ou utiliser la barre de lecture.
Les variantes du modèle apparaissent après comparaison. Les articulations se pilotent aussi avec les boutons.
Les vues `dessus`, `pc`, `paysage` sont virtuelles. La case « réponse mécanique » active les moteurs et
contacts simulés, activés au départ ; décochée, les angles sont affichés directement et les pièces
restent immobiles. La référence humaine soulève et dépose le cercle dans cette scène ajustée à l'épisode.

Pour un autre modèle : renseigner son dossier ou son dépôt Hugging Face, puis **Comparer le cycle
complet**. Cela recalcule tout l'épisode avec trois réglages, en utilisant ses images et postures
enregistrées. Pour mesurer aussi toutes les observations de contrôle :

```powershell
so101 sim --benchmark Wall-E-Romo/smolvla_formes_v1_step5680
```

La banque locale contient un épisode complet et 17 observations du cercle v1. Pour un autre montage, construire
une banque depuis un enregistrement local complet, sans modifier ses originaux :

```powershell
so101 sim --import-dataset "C:\chemin\so101_CERCLE_V2" --bank robot_control_data/simulation/references-v2
so101 sim --bank robot_control_data/simulation/references-v2
```

Un essai en boucle fermée sur les images de synthèse est disponible dans « Essai sur la scène 3D ».
**La scène est approximative : elle ne remplace pas une validation réelle de la prise.** Les zéros du
modèle 3D, la géométrie de la pince, les frottements et les caméras n'ont pas été recalés sur la cellule.
Voir [la stratégie](docs/strategie.md#8-tester-sans-remonter-la-cellule) pour les limites.

Sur un nouveau PC : `pip install -e ".[sim]"`, puis `so101 sim --install`. Les poids et données privés
restent à récupérer avec le compte Hugging Face de l'équipe. Le modèle 3D public est téléchargé à une
révision fixe dans `robot_control_data/simulation/`, les résultats vont dans `outputs/simulation/`.

## Tests

```powershell
.venv\Scripts\python.exe -m pytest
```


## Réduire les secousses du modèle en mode automatique

`so101 auto` garde l'inférence asynchrone et utilise un bruit légèrement réduit, **0,8**, par défaut.
Le réglage 0,3 avait rendu le mouvement plus fluide mais moins précis selon les essais de l’équipe.
Le régler avec `--noise-scale 0.5`, ou revenir au bruit habituel avec `--noise-scale 1`.
Le réglage vaut aussi pour `--jumeau`. Les poids du modèle ne changent pas.
Le modèle par défaut reste `reg_step2000` ; pour le modèle final analysé :

```powershell
so101 auto --model Wall-E-Romo/smolvla_formes_v2_cible_reg --noise-scale 0.3
```

Cette commande utilise le vrai bras après ses garde-fous et sa confirmation de mouvement.
Les mesures hors matériel montrent moins de commandes irrégulières ; la réussite de prise reste
à comparer sur le bras. Voir le rapport technique, section 9.2.


La référence qui saisissait selon les sessions d’Arnaud est **step2000, asynchrone, bruit 1** :
`--inference async --noise-scale 1`. Le synchrone est seulement un contrôle éventuel.
L'option expérimentale `--noise-scale 1 --near-noise-scale 0.3` réduit progressivement le bruit près
de la posture cible. Elle est désactivée par défaut, exige un modèle avec cible (10 valeurs) et ne
garantit pas l'alignement au-dessus de la pièce. Comparer d'abord la prise à bruit 1 avant cet essai.
Le protocole de comparaison est dans `docs/rapport-technique.md`, section 10. Pas d'essai matériel
lancé par l'agent.


Réglage du prochain essai : **menu 3 → 2 = step2000, asynchrone, bruit 0,8**, sans profil progressif.
Pour revenir à la référence observée : `so101 auto --noise-scale 1`. Avant cet essai, remettre la
caméra PC à sa place (menu 1), puis refaire la cellule vide sans câble (menu 3 → 1). Une photo vide
ne corrige pas une caméra déplacée. Le filtre anti-câbles et l'exclusion temporaire des étoiles
sont conservés ; 0,8 reste à valider sur les prises réelles.


## Régler pendant une session, sans modifier le code

Dans la page du **mode automatique (menu 3 → 2)**, le panneau **Réglages en direct** permet de
préparer une référence (1), une réduction légère (0,8), une réduction à 0,5 ou une valeur au curseur,
puis de cliquer **Appliquer les réglages**. Le hasard et les étapes de calcul s'appliquent au prochain
calcul, le choix synchrone/asynchrone à la prochaine pièce. La page distingue la demande des valeurs
utilisées par le dernier calcul. Les commandes déjà en file se terminent avec leur fondu habituel.
Aucun rechargement du modèle, changement de code ou push nécessaire entre ces essais.

Les réglages avancés proposent 5/10/20/30 étapes et le profil proche optionnel. Le panneau affiche le
calculateur réellement utilisé, le temps du calcul, la préparation des images, la réserve de commandes
et le rythme de la boucle. Ces mesures aident à identifier les retards ; elles ne prouvent pas une
cause mécanique. Les changements restent dans `robot_control_data/auto/settings-history.jsonl`.
Modifier les réglages ne lance pas le bras ; **Marche / Arrêter** restent séparés et les garde-fous
initiaux sont conservés. Un changement de modèle exige toujours une nouvelle session.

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
