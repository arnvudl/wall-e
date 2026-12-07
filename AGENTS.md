# AGENTS.md — règles communes pour les agents IA de l'équipe

Ce fichier met tous nos agents (Claude Code, Codex, Cursor…) **au même niveau d'exigence**, sur le PC
d'Arnaud comme sur celui de Tim. Un agent le lit en entier avant toute modification du dépôt. Les humains
de l'équipe suivent les mêmes règles.

## 1. Le projet en bref

- Bras SO-101 (leader + follower) piloté avec **LeRobot 0.6.1**, **Python 3.12**, **Windows uniquement**
  (PowerShell).
- Le programme `so101` (dossier `robot_control/`) : un menu et des sous-commandes.
- **Documentation :** `docs/README.md` (l'index), `docs/architecture/` (un schéma Mermaid par processus,
  à lire avant de toucher un processus), `docs/strategie.md` (la stratégie, simple), `docs/rapport-technique.md`
  (le détail, les mesures et les sources), `docs/guides/` (Runpod, outils, séances), `docs/adr/` (décisions).
  Installation : `README.md`.
- **Où on en est :** `CHANGELOG.md` (historique) et `docs/historique-idees.md` (toutes les pistes). Les documents
  dépassés sont dans `docs/archive/` ; les plus anciens dans l'étiquette Git `docs-v1`.
- **Dépôt distant :** <https://github.com/arnvudl/wall-e> (privé), branche `main`.
- **Données et modèles :** Hugging Face, organisation `Wall-E-Romo`, dépôts **privés**. Jamais dans Git.

## 2. Avant chaque modification : vérifier le dépôt distant

1. `git fetch origin`
2. `git status -sb` : la première ligne doit être `## main...origin/main`, sans `[behind …]`.
3. En retard : `git pull --ff-only`. Si ça échoue (modifications locales, branches divergentes),
   **s'arrêter et demander**. Ne jamais écraser le travail de l'autre : pas de `git reset --hard`,
   pas de `git stash` silencieux, pas de `git checkout -- .`.
4. Lire les derniers commits (`git log --oneline -10`) pour savoir ce que l'autre a changé.

## Règle de branches (Arnaud)
Seules branches autorisées : `main`, `dev`, et des branches courtes `feat/...` ou `fix/...`, supprimées après fusion dans `dev`. Pas d'autre branche, pas de tag de sauvegarde. **Personne ne pousse sur `andrej/pince-v4`** (supprimée) : le travail de Tim passe par `feat/...` ou `fix/...` puis `dev`.

## 3. Pendant la modification

- **Tests d'abord** (TDD) pour toute logique testable sans matériel ; voir le test échouer, puis coder.
- **Tous les tests verts** avant de commiter : `.venv\Scripts\python.exe -m pytest`.
- **Vérifier avant d'affirmer :** une affirmation sur LeRobot se vérifie dans le code installé
  (`.venv\Lib\site-packages\lerobot`, version 0.6.1) ou en lançant la vraie commande. Toujours dire ce
  qui a été testé (tests, matériel, commande réelle) et ce qui ne l'a pas été.
- **Écrire comme le code existant :** interface et documentation en français, code et commentaires en
  anglais. Chaque entrée du menu affiche la commande `so101 …` équivalente.
- **Un commit qui change un processus met à jour son schéma, dans le même commit** (ADR-003) : le fichier
  `docs/architecture/0X-….md` du processus touché (schéma Mermaid de 10 cases au plus, fichiers sources, ce qui
  n'est pas validé sur le bras), en plus du `CHANGELOG.md`. Les schémas décrivent le code réel, pas l'intention.
- **Tenir la doc à jour :** quand une décision change, mettre à jour `docs/strategie.md` (en simple) et
  `docs/rapport-technique.md` (en détail, avec les sources). Garder peu de documents : l'historique va
  dans `CHANGELOG.md`, pas dans de nouveaux fichiers ; un document dépassé va dans `docs/archive/`
  (`git mv`), il n'est pas supprimé. `pytest` vérifie qu'aucun lien vers un document n'est mort.
- **Tenir le `CHANGELOG.md` à jour :** une ligne sous la date du jour (la créer au besoin), dans « Ajouté »,
  « Modifié », « Corrigé » ou « Hors dépôt », pour tout changement du programme, des commandes ou de la
  méthode. Pas besoin pour une simple faute de frappe.
- **Cocher le document de séance** (`docs/guides/seance-…md`) quand une étape est faite.

## 4. Après la modification : commit, puis push avec approbation

1. Tests verts ; `CHANGELOG.md` et la doc à jour. **Si le commit touche `presentation/`** (site de présentation, Node) :
   `npm test` puis `npm run build` dans ce dossier, sans erreur. Pas de CI GitHub pour l'instant (décision d'Arnaud) : c'est une règle écrite.
   `so101` et le bras ne dépendent jamais de Node.
2. Commit avec un message clair : quoi et pourquoi.
3. **Demander l'approbation explicite d'un humain avant tout `git push`**, en montrant les commits
   concernés (`git log origin/main..HEAD --oneline`). Pas d'approbation, pas de push.
4. Juste avant de pousser : `git fetch origin`. Si `origin/main` a avancé, `git pull --ff-only`, relancer
   les tests, puis pousser. En cas de conflit, s'arrêter et demander.
5. Jamais de `git push --force`, jamais de réécriture d'historique sur `main`.

## 5. Jamais sans l'accord explicite d'un humain

- **Faire bouger le bras.** Le garde-fou (`so101 check`) passe d'abord ; jamais `--skip-check` ni `--yes`
  sans accord.
- **Recalibrer un bras.** Les fichiers de `calibration/` sont la référence de tous les modèles entraînés.
- **Remplacer les images de référence des caméras** (`calibration/cameras/`).
- **Modifier ou supprimer un enregistrement** (`%USERPROFILE%\.cache\huggingface\lerobot\helmo-ia\`). La
  préparation des données travaille sur des copies.
- **Supprimer quoi que ce soit.** Corbeille uniquement, jamais d'effacement définitif. Les dépôts Hugging
  Face et GitHub ne se suppriment que par un humain.
- **Envoyer sur Hugging Face, louer un GPU, dépenser du crédit.**
- **Manipuler un jeton** (Hugging Face, GitHub). L'humain tape `hf auth login` lui-même. Jamais de jeton
  dans le code, un commit, un fichier ou la conversation.

## 6. Ce qui ne va jamais dans Git

`.venv/`, `outputs/`, `photos/`, `robot_control_data/` (déjà ignorés), les enregistrements et les modèles.
Ils vont sur Hugging Face, en privé. Exception : les petits fichiers de `calibration/`, versionnés
exprès.

## Protocole d'Exécution Économe
1. **Batch Python plutôt que appels unitaires :** Si une action porte sur plusieurs fichiers (recherche, refactoring, vérification, parsing de logs/PDF/transcriptions), écris et exécute un seul script Python concis dans le terminal au lieu d'enchaîner des dizaines de lectures/éditions individuelles.
2. **Zéro dump brut dans le contexte :** Ne lis jamais intégralement un fichier massif (>500 lignes, gros log, transcription de 2h). Filtre, découpe ou extrais uniquement les lignes pertinentes via Python avant de les afficher.
3. **Fonctions réutilisables :** Si une tâche d'analyse ou de vérification doit être répétée, sauvegarde un petit script Python propre dans un dossier local scripts/ pour le réutiliser aux tours suivants.
4. **Preuve par commande avant clôture :** Avant d'affirmer qu'une tâche code/config est terminée, exécute la commande de validation (tests, build, linter ou dry-run) et vérifie que le code de sortie est 0.
