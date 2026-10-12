# Checklist — suivre la méthode, étape par étape

À cocher au fur et à mesure (`- [x]`). Le détail de chaque point est dans
[roadmap-entrainement.md](roadmap-entrainement.md) (les § renvoient à ce document). Les règles de travail
sur le dépôt sont dans [AGENTS.md](../AGENTS.md).

## 0. Une seule fois

- [x] Licence PaliGemma acceptée (compte d'Arnaud) — §9.2
- [x] ~~Licence PaliGemma acceptée par Tim~~ : sans objet, pi0.5 est écarté (8 Go) ; SmolVLA n'a pas d'accès restreint
- [x] Dépôt GitHub privé créé (`arnvudl/wall-e`)
- [ ] Tim invité sur GitHub (Settings → Collaborators) et invitation acceptée
- [x] Les 3 enregistrements sauvegardés sur Hugging Face (`so101_hex_1`, `so101_star_2`, `so101_triangle_1`)
- [x] Ancien dataset `Wall-E-Romo/so101_hexagone` supprimé (par un humain)
- [ ] Ancien modèle `Wall-E-Romo/act_hexagone` supprimé ou passé en privé (il est public)

## 1. Au début de chaque séance au labo (sur chaque PC)

- [ ] Programme à jour : menu 9 → 8 (`git pull`)
- [ ] Les 6 moteurs répondent : menu 2 → 1 (follower) et 2 → 2 (leader)
- [ ] Garde-fou réussi : menu 2 → 3 (valable 30 min)
- [ ] Caméras reconnues si un câble a été rebranché : menu 3 → 1
- [ ] Caméras recalées une par une et **validées (Entrée)** à l'œil sur les repères fixes, bras au repos : menu 3 → 2 — §13.3
- [ ] Même scène que pendant les enregistrements : tapis fixés, zones, boîte, lampe, rien d'autre dans le
      champ (ni main, ni téléphone, ni objet)
- [ ] Le Stäubli ne travaille pas dans la zone d'échange

## 2. Enregistrer le cercle (menu 5) — §15 — fait le lundi 12 octobre

- [x] Section 1 faite
- [x] Nom `CERCLE_1` ; consigne en anglais (enregistrée sans la couleur : la préparation propose la bonne, « orange circle ») ; Rerun : non
- [x] ~100 épisodes : les 9 cases × ~11, orientations variées (**92** enregistrés)
- [x] Chaque épisode : bras au repos → saisie → dépose dans la zone d'échange → retour au repos
- [x] `2` = sauvegarder, `d` = annuler un raté
- [x] Quitter avec `3` tous les 10 à 15 épisodes, puis relancer avec le même nom
- [ ] Relire 2 ou 3 épisodes : menu 7 → 1
- [x] Sauvegarde sur Hugging Face : menu 7 → 3 (`so101_cercle_1`)

## 3. Installer le PC de Tim — §14

- [x] Python 3.12 et Git installés
- [x] `git clone https://github.com/arnvudl/wall-e.git`, puis `cd wall-e`
- [x] `powershell -ExecutionPolicy Bypass -File scripts/setup.ps1` ; la fin affiche « CUDA : True » (fait le 12 octobre : RTX 4070 Laptop, **8 Go** de mémoire graphique)
- [x] `.venv\Scripts\Activate.ps1`, puis `hf auth login` (Tim : `Timdlz`, membre de `Wall-E-Romo`)
- [ ] Menu 1 « Installer ce PC » — **ne jamais recalibrer** (les calibrations des bras sont déjà copiées par `setup.ps1` ; reste les ports, caméras, moteurs : bras à brancher)
- [ ] Menu 2 → 3 (garde-fou), puis menu 4 (téléopération)

## 4. Préparer et envoyer les données — §8

- [x] Menu 7 → 2 : les 4 enregistrements, Entrée pour les consignes proposées, nom `formes_v1`, puis `o`
- [x] Résultat attendu : 4 consignes, **352** épisodes pour l'entraînement et **38** pour le test
- [x] Menu 7 → 3 : envoyer `formes_v1_train`, puis `formes_v1_test` (vérifiés fichier par fichier ; copies locales préparées à la corbeille)

## 5. Entraîner SmolVLA sur Runpod (remplace pi0.5 depuis le 12 octobre) — §9, §7.1

- [x] Crédit suffisant : 10 $ rechargés par Tim (dépensés : ≈ 9,76 $)
- [x] Menu 7 → 4 : SmolVLA, jeu `formes_v1` → `outputs/train/smolvla_formes_v1_runpod.sh` (7 100 étapes)
- [x] Pod **H100 PCIe** (la L40S n'était pas retenue : plus rapide), modèle de départ « Runpod PyTorch », disque conteneur de 50 Go
- [x] Script envoyé au pod (Jupyter : Upload, puis `bash …`) ; `hf auth login` avec un jeton **en écriture** sur Wall-E-Romo
- [x] Après 5 minutes : `updt_s` et `data_s` relevés, coût projeté — §9.4
- [x] Suivi de `loss` et `eval_loss` : validation 0,2707 → ~0,21–0,23, sans remontée nette — §10.2
- [x] Sur Hugging Face : `smolvla_formes_v1` et les `smolvla_formes_v1_step…` sont arrivés (relus)
- [x] **Terminate** le pod : fait par épuisement du crédit, **trop tard** (~1,7 $ de pod laissé allumé) ; carte retirée de Runpod
- [ ] ACT pour la comparaison : menu 7 → 4, ACT → envoyer `act_formes_v1_commande_ecole.txt` à M. Baltus
      (jeton en écriture)
- [x] Journal d'expériences rempli : [journal-tim-smolvla.md](journal-tim-smolvla.md) et §7.1

## 6. Tester sur le bras (menu 6) — §10.4, §11

- [ ] Section 1 faite (caméras recalées !)
- [ ] Le modèle est déjà téléchargé sur le PC de Tim (fait à la maison)
- [ ] Premiers essais **sans pièce**, main près de l'alimentation
- [ ] Feuille des positions tirées : les mêmes pour chaque modèle, plus 1 ou 2 cases jamais vues
- [ ] 10 essais par forme, notés `r` / `e` / `a`
- [ ] 2 ou 3 sauvegardes testées, pas seulement la dernière
- [ ] Test de perturbation : la main passe devant une caméra, **loin du bras** — §5.8
- [ ] Bilan (menu 6 → 2) : citer l'intervalle **de Wilson**

## 6 bis. Pendant l'entraînement de `formes_v1` — §16.4, §18

- [ ] Poubelle : ~25 à 30 épisodes **par forme** (les 4), pièces plus grandes / plus petites / d'une autre
      couleur, nom `POUBELLE_<FORME>_1` (ex. `POUBELLE_HEX_1`) : le programme propose « Pick the defective hexagon and place it in the trash »
- [ ] Plusieurs pièces dans l'alimentation, une seule prise par épisode
- [ ] Pièces superposées : prendre celle du dessus
- [ ] Sauvegarde sur Hugging Face (menu 7 → 3), puis préparation `formes_v2` (tout) et réentraînement
- [ ] Photos des pièces pour YOLO (menu 8), dont les défectueuses

## 7. Après les premiers tests — §12

- [ ] Correction au leader sur les ratés : menu 6 → 1, mode 2 (DAgger)
- [ ] Ajouter les corrections à la préparation, réentraîner, remesurer → courbe « avant / après »

## 8. À chaque modification du code — AGENTS.md

- [ ] Avant : `git fetch` + `git pull --ff-only`
- [ ] Tests verts : `.venv\Scripts\python.exe -m pytest`
- [ ] `CHANGELOG.md` complété sous la date du jour
- [ ] Commit clair
- [ ] Push **seulement avec l'accord** d'un membre de l'équipe
- [ ] Doc à jour, y compris le tableau « Pistes envisagées »

## 9. Présentation au professeur (lundi 12 octobre)

- [ ] Architecture (§4) et choix des modèles (§6, §7)
- [ ] Données (§2) et préparation (§8)
- [ ] Garde-fous et régularisation (§10)
- [ ] Protocole de test et premiers taux de réussite, avec leur intervalle (§10.4, §10.5)
- [ ] Pistes écartées et pourquoi (tableaux en fin de chaque partie)
- [ ] Questions à lui poser (§20)
