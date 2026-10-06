# AGENTS.md — règles communes pour les agents IA de l'équipe

Ce fichier met tous nos agents (Claude Code, Codex, Cursor…) **au même niveau d'exigence**, sur le PC
d'Arnaud comme sur celui de Tim. Un agent le lit en entier avant toute modification du dépôt. Les humains
de l'équipe suivent les mêmes règles.

## 1. Le projet en bref

- Bras SO-101 (leader + follower) piloté avec **LeRobot 0.6.1**, **Python 3.12**, **Windows uniquement**
  (PowerShell).
- Le programme `so101` (dossier `robot_control/`) : un menu et des sous-commandes.
- **Documentation de référence :** `docs/roadmap-entrainement.md` (feuille de route, choix, garde-fous,
  pistes écartées). Installation : `README.md`.
- **Où on en est :** `docs/checklist.md` (étapes à cocher) et `CHANGELOG.md` (historique des changements).
- **Dépôt distant :** <https://github.com/arnvudl/wall-e> (privé), branche `main`.
- **Données et modèles :** Hugging Face, organisation `Wall-E-Romo`, dépôts **privés**. Jamais dans Git.

## 2. Avant chaque modification : vérifier le dépôt distant

1. `git fetch origin`
2. `git status -sb` : la première ligne doit être `## main...origin/main`, sans `[behind …]`.
3. En retard : `git pull --ff-only`. Si ça échoue (modifications locales, branches divergentes),
   **s'arrêter et demander**. Ne jamais écraser le travail de l'autre : pas de `git reset --hard`,
   pas de `git stash` silencieux, pas de `git checkout -- .`.
4. Lire les derniers commits (`git log --oneline -10`) pour savoir ce que l'autre a changé.

## 3. Pendant la modification

- **Tests d'abord** (TDD) pour toute logique testable sans matériel ; voir le test échouer, puis coder.
- **Tous les tests verts** avant de commiter : `.venv\Scripts\python.exe -m pytest`.
- **Vérifier avant d'affirmer :** une affirmation sur LeRobot se vérifie dans le code installé
  (`.venv\Lib\site-packages\lerobot`, version 0.6.1) ou en lançant la vraie commande. Toujours dire ce
  qui a été testé (tests, matériel, commande réelle) et ce qui ne l'a pas été.
- **Écrire comme le code existant :** interface et documentation en français, code et commentaires en
  anglais. Chaque entrée du menu affiche la commande `so101 …` équivalente.
- **Tenir la doc à jour :** quand une décision change, mettre à jour `docs/roadmap-entrainement.md`, y
  compris le tableau « Pistes envisagées » de la partie concernée.
- **Tenir le `CHANGELOG.md` à jour :** une ligne sous la date du jour (la créer au besoin), dans « Ajouté »,
  « Modifié », « Corrigé » ou « Hors dépôt », pour tout changement du programme, des commandes ou de la
  méthode. Pas besoin pour une simple faute de frappe.
- **Cocher `docs/checklist.md`** quand une étape de la méthode est faite.

## 4. Après la modification : commit, puis push avec approbation

1. Tests verts ; `CHANGELOG.md` et la doc à jour.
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
