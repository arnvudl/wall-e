# Journal de Tim — installation du PC et entraînement SmolVLA

Journal de bord du lundi 12 octobre 2026 (PC de Tim). Il dit ce qui a été **vérifié**, ce qui est une
**estimation**, et ce qui reste à faire. Mis à jour au fil de la séance.

Dernière mise à jour : 12 octobre 2026, soir (entraînement **terminé**, doc corrigée, prête à commiter).

⏰ **Fuseaux :** les heures des journaux du pod sont en **UTC** ; l'heure belge (CEST) est **UTC + 2 h**.
Début de l'entraînement : 14:44 UTC = **16:44** en Belgique. Fin estimée : ~17:10 UTC = **~19:10** en
Belgique. Les heures citées plus bas sans précision sont en UTC (heure du pod).

## 1. Le PC de Tim

| Élément | Valeur | Source |
|---|---|---|
| Modèle | ASUS ROG Zephyrus G16 (GU605MI) | vérifié |
| Processeur | Intel Core Ultra 7 155H | vérifié |
| RAM | 31,4 Go | vérifié |
| GPU | RTX 4070 Laptop, **8 Go de VRAM** (pilote 610.47) | vérifié |
| Disque C: | ≈ 549 Go libres | vérifié |

⚠ **La roadmap compte sur 12 Go de VRAM, il y en a 8.** La 4070 portable a 8 Go (la 4070 de bureau en
a 12). Conséquences (estimations, rien n'est mesuré) :
- **pi0.5** : poids de 7,2 Go en bfloat16 pour 8 Go de VRAM → probablement trop juste, sans marge pour
  les activations ni pour YOLO. Le repli sur la RAM rendrait le bras trop lent.
- **SmolVLA, ACT, YOLO** (nano ou small) : devraient tenir.
- **À mesurer** avant de compter sur pi0.5 pour la démo.

## 2. Installation (checklist, section 3)

- [x] Git 2.52 installé ; Python 3.12 présent (le `python` par défaut est 3.14, mais `scripts/setup.ps1`
      prend `py -3.12`)
- [x] Dépôt cloné, à jour avec `origin/main` (commit `d1e3b3c` au départ)
- [x] `scripts/setup.ps1` : terminé, **« CUDA : True NVIDIA GeForce RTX 4070 Laptop GPU »** (torch
      2.11.0+cu128)
- [x] Calibrations des deux bras installées (`mon_bras_follower`, `mon_bras_leader`), **sans
      recalibration**
- [x] `hf auth login` : connecté en tant que **Timdlz**, membre de l'organisation **Wall-E-Romo**
      (Arnaud l'a ajouté), jeton `tim-pc` en écriture
- [ ] Menu 1 « Installer ce PC » (ports, caméras, moteurs) : **pas fait** (bras non branchés)
- [ ] Menu 2 → 3 (garde-fou), menu 4 (téléopération) : pas fait
- [ ] Menu 3 → 1 et 3 → 2 (caméras) : pas fait
- [x] ~~Licence PaliGemma~~ : sans objet, pi0.5 est écarté (SmolVLA n'a pas d'accès restreint)

🔐 Un jeton Hugging Face a été collé par erreur dans la conversation : il devait être **supprimé** sur
<https://huggingface.co/settings/tokens>. À confirmer : il ne doit rester qu'un seul jeton `tim-pc`.

## 3. Les données

Les 4 enregistrements bruts (privés, `Wall-E-Romo`) : `so101_hex_1`, `so101_star_2`,
`so101_triangle_1`, `so101_cercle_1`.

Jeux préparés par Arnaud (menu 7 → 2 puis 7 → 3), **vérifiés** sur Hugging Face le 12 octobre :

| Jeu | Épisodes | Images | Remarque |
|---|---:|---:|---|
| `so101_formes_v1_train` | 352 | 100 551 | 38 fichiers, 4,24 Go |
| `so101_formes_v1_test` | 38 | 10 376 | gardé de côté pour la note finale |

Le pod apprend sur 315 épisodes (90 691 images) et valide sur 37 (`eval_split=0.1`).

## 4. Décision : SmolVLA d'abord

Raison : pi0.5 est trop juste sur la VRAM de Tim (§1). SmolVLA (450 M de paramètres) tient, comprend la
consigne en texte, n'a pas d'accès restreint. ACT reste la base de comparaison, gratuite au serveur de
l'école.

Le script a été généré par `so101 train-commands` (SmolVLA, jeu `formes_v1`, 100 551 images) :
[outputs/train/smolvla_formes_v1_runpod.sh](../outputs/train/smolvla_formes_v1_runpod.sh)
- lots de 64, 5 passages, **7 100 étapes** ; 5 sauvegardes, la dernière sur la dernière étape ;
- modèle final : `Wall-E-Romo/smolvla_formes_v1` (**privé**) ; chaque sauvegarde est aussi envoyée
  dans `Wall-E-Romo/smolvla_formes_v1_step<N>`.

Le programme n'a pas de ligne de prix pour la H100 (seulement L40S et A100) : les durées ci-dessous
sont des projections, pas des sorties du programme.

## 5. Runpod

- Compte de Tim, crédit ajouté : **10 $**. Une carte virtuelle Revolut limitée à ~15 € a été
  conseillée ; recharge automatique à désactiver (non vérifié).
- Choix de la carte (prix vus sur la page, 12 octobre) : H100 PCIe 2,89 $/h (80 Go, 16 vCPU), H100 NVL
  3,19 $/h, H200 SXM 5,29 $/h (12 vCPU), L40S 1,09 $/h (16 vCPU). La H200 a été écartée : gain estimé
  de 15 à 25 min pour 2 à 4 $ de plus, et le haut de la fourchette dépasse les 10 $ de crédit.
- **Pod déployé : H100 PCIe**, template PyTorch 2.8.0, container disk 50 Go, pas de volume, nom
  `smolvla-formes-v1`.
- Le terminal web ne permettait pas le collage : le script a été **envoyé par Jupyter** (Upload), puis
  lancé avec `bash smolvla_formes_v1_runpod.sh` dans un terminal Jupyter.
- Le script a installé Python 3.12 et LeRobot, vu la carte (« GPU : NVIDIA H100 PCIe »), connecté
  Hugging Face (jeton tapé par Tim) et lancé l'entraînement en arrière-plan.

## 6. Entraînement en cours

- **Démarré à 14:44:04 UTC = 16:44 en Belgique** (journal : « Start offline training »).
- 100 M de paramètres appris sur 450 M (vision gelée, recette SmolVLA).
- **Première mesure** (47 étapes en 2 min 03) : ~1 étape/s, **1 h 57 restantes** affichées par la barre.
- **Projection provisoire** (vitesse pas encore stable) : ≈ 2 h d'entraînement ≈ 5,8 $ ; avec
  l'installation (~25 min ≈ 1,2 $) : **≈ 7 $ au total, ~3 $ de marge** sur les 10 $. Estimation.
- Journaux dans le pod : `/workspace/train_smolvla_formes_v1.log` et
  `/workspace/upload_smolvla_formes_v1.log`.

**Étape 100 (14:47:15, 3 min 11 s écoulées)** — mesuré :
`loss 0.649`, `updt_s 0.621`, `data_s 1.295`, `mem_gb 19.90` (sur 80 Go), `smp/s 33`.
- ⚠ **`data_s` est le double de `updt_s`** : le chargement des vidéos freine, la carte attend. Une carte
  plus chère n'y changerait rien. Levier : `--num_workers` (8 dans le script, le pod a 16 vCPU).
- La vitesse accélère : ~2,6 s/étape (étapes 0–47), ~1,3 s/étape (47–100), ~0,7 s/étape (100–107). La
  moyenne de l'étape 100 est faussée par le démarrage.
- Projection (estimation) pour 7 100 étapes : à 0,7 s/étape ≈ 1,4 h ≈ 4 $ ; à 1,3 s/étape ≈ 2,6 h ≈
  7,5 $ ; à 1,9 s/étape ≈ 3,7 h ≈ 10,8 $ (dépasse le crédit).
- **Décision en attente :** relever la ligne de l'étape 200 ou 300 avant de toucher à quoi que ce soit
  (relancer coûte du temps déjà payé).

**Étape 200 (14:49:12, 5 min 08 s)** — mesuré : `loss 0.384` (0,649 à l'étape 100, elle baisse bien),
`updt_s 0.613`, `data_s 0.548`, `mem_gb 19.90`. `data_s` a presque été divisé par 2 : le chiffre de
l'étape 100 était faussé par le démarrage.
**Étape 259 (6 min 14 s)** : 1,33 étape/s sur le moment ; ~1,12 s/étape en moyenne depuis l'étape 100.
- **Projection (estimation, vitesse supposée stable) :** reste ≈ 6 840 étapes × 1,12 s ≈ 2 h 08, fin
  vers **16h58** ; entraînement ≈ 6,2 $ ; avec l'installation (~1,2 $) ≈ **7,6 $ au total, ~2,4 $ de
  marge** sur les 10 $.
- **Décision : on ne relance pas avec plus de workers.** Relancer coûte ~8 min payées (≈ 0,4 $) et
  repart de zéro (première sauvegarde seulement à l'étape 1 420) ; le gain possible (~1 à 2 $) est
  incertain puisque `data_s` baisse déjà seul.
- **Seuil d'alerte :** si le solde Runpod approche 9 $ avant la fin, prévenir (les sauvegardes sont sur
  Hugging Face).

**Étapes 300 à 648 (14:51 à 14:58)** — mesuré :

| Étape | `loss` | `updt_s` | `data_s` |
|---:|---:|---:|---:|
| 100 | 0,649 | 0,621 | 1,295 |
| 200 | 0,384 | 0,613 | 0,548 |
| 300 | 0,288 | 0,623 | 0,560 |
| 400 | 0,251 | 0,613 | 0,537 |
| 500 | 0,223 | 0,616 | 0,333 |
| 600 | 0,210 | 0,608 | 0,525 |

- **Première validation (étape 400) : `eval_loss = 0.2707`** pour une `loss` d'entraînement de 0,251 :
  proches, pas de sur-apprentissage à ce stade.
- ⚠ **Correction de la projection :** chaque validation prend ~70 s (14:53:06 → 14:54:16) et il y en a
  une toutes les 400 étapes (~17 au total, ~20 min). Vitesse réelle, validations comprises :
  **~1,26 s/étape** (500 étapes en 630 s entre les étapes 100 et 600).
- **Nouvelle projection (estimation) :** reste ≈ 6 450 étapes ≈ 2 h 15, fin vers **17h10 UTC = ~19h10 en Belgique** (et non
  16h58 UTC) ; coût restant ≈ 6,5 $ ; total ≈ **8,5 à 9 $ sur les 10 $, marge ≈ 1 $ ou moins**.
- **Solde Runpod relevé par Tim (~15:00 UTC = 17:00 en Belgique) : 8,93 $.** Il faut ≈ 6,5 $ pour finir → **solde estimé à la fin
  ≈ 2,4 $, pas de recharge nécessaire.** L'installation a coûté moins que prévu (~1,1 $ dépensés
  jusque-là). L'affichage du solde peut avoir du retard ; à revérifier vers 16:00 UTC (= 18:00 en Belgique) : il devrait être
  autour de 5 $.
**Étape 1 420 (15:14:09 UTC = 17:14 en Belgique)** — mesuré :
- **Première sauvegarde envoyée et vérifiée sur Hugging Face :** `Wall-E-Romo/smolvla_formes_v1_step1420`,
  privé, avec `model.safetensors`, `config.json`, `train_config.json` et les fichiers de normalisation
  (0,91 Go).
- `loss` 0,179 (étape 1 400) ; **`eval_loss` 0,2473 à l'étape 1 200** (0,2707 à l'étape 400) : la
  validation baisse encore, pas de sur-apprentissage à ce stade.
- Vitesse moyenne : étape 1 465 en 30 min 56 s ≈ 1,27 s/étape, validations comprises.
- **Projection mise à jour (estimation) :** reste ≈ 5 600 étapes ≈ 2 h ; fin vers **17:14 UTC = ~19h14
  en Belgique** ; coût restant ≈ 5,8 $ ; solde final attendu ≈ 2 à 2,5 $.
**Étape 6 165 (16:50 UTC = 18h50 en Belgique)** — mesuré :
- **Solde Runpod : 3,87 $.** Reste ≈ 935 étapes + 3 validations ≈ 23 min ≈ 1,1 $ → solde final attendu
  **≈ 2,7 $**, pas de recharge nécessaire. Fin estimée vers 17:13 UTC = ~19h13 en Belgique.
- **Sauvegardes envoyées et confirmées dans `upload_…log` (« ✓ Uploaded ») :** `step1420`, `step2840`,
  `step4260`, `step5680` (toutes dans `Wall-E-Romo/`, privées). Manquent : `step7100` et le modèle final,
  qui partent à la fin.
- **Courbes :** `loss` d'entraînement ≈ 0,12 à partir de l'étape ~4 800. `eval_loss` (validation) :
  0,2707 (étape 400) → 0,2473 (1 200) → 0,2287 (4 800) → **0,2089 (5 200)** → 0,2340 (5 600) → 0,2252
  (6 000). La validation **plafonne** autour de 0,21–0,23 sans remonter nettement : pas de sur-apprentissage
  net. Écart avec l'entraînement ≈ 0,1.
- La meilleure validation (étape 5 200) n'a pas de sauvegarde ; les plus proches sont `step5680` et
  `step7100`. ⚠ Une `eval_loss` basse ne garantit pas la réussite sur le bras : **tester au moins 2
  sauvegardes** (par ex. `step5680` et le modèle final) — roadmap §10.2.
- Lacune : les `eval_loss` aux étapes 2 800 et 4 200 (proches de `step2840` et `step4260`) n'ont pas été
  relevées dans ce qui m'a été montré.
**Fin de l'entraînement (~19h15 belges) — résultat vérifié sur Hugging Face :**
- Dépôts privés de `Wall-E-Romo` : `smolvla_formes_v1` (**modèle final**), `smolvla_formes_v1_step7100`,
  `…_step5680`, `…_step4260`, `…_step2840`, `…_step1420`.
- Le modèle final, `step7100` et `step5680` ont été relus : `model.safetensors` (0,91 Go), `config.json`,
  `train_config.json`, fichiers de normalisation présents. Les trois autres sont listés.
- **Vérification approfondie (19h10 belges) :** `smolvla_formes_v1` et `smolvla_formes_v1_step7100` ont
  le **même `model.safetensors`** (906 712 520 octets, sha256 `ee4c4fe0d8486ad3…`) → le modèle final est
  bien l'étape 7 100 ; `step5680` est différent (`fb218edf72b409e1…`). `train_config.json` : `steps =
  7100`, jeu `Wall-E-Romo/so101_formes_v1_train`, lots de 64. `config.json` : type `smolvla`, caméras
  `camera1/2/3` (le menu 6 renomme `globale/gauche/droite` pour SmolVLA). Modèle final envoyé à
  17:10:06 UTC = 19h10 belges. **Pas encore vérifié : que le modèle réussit le geste** (test sur le bras).
- ⚠ **Le pod n'a pas été terminé à la fin** : il a continué à facturer jusqu'à un solde de 0 $ (solde
  attendu ≈ 2,7 $ à la fin, donc ~50 min de pod inutile). Tim n'a plus accès au pod. À faire : vérifier
  dans la console Runpod (Pods) qu'aucun pod ne reste, et le terminer sinon. Rien n'est perdu : tout est
  sur Hugging Face.
- Le solde est tombé à 0 $ : Runpod avertit que les déploiements peuvent être terminés quand le crédit
  est épuisé, ce qui explique que Tim n'ait plus accès au pod. La liste des pods n'a pas pu être
  consultée (la page redirige vers « Deploy » et la fenêtre d'ajout de crédit). **Tim retire sa carte
  Revolut de Runpod** (jamais d'auto-pay), plus aucun prélèvement possible.
- **Coût réel (page Billing de Runpod, 12 octobre) :** ≈ **9,76 $** sur les 10 $ rechargés (9,74 $ de
  GPU + 0,02 $ de stockage ; les données ont 1 h de retard). Solde 0,00 $, **spend rate 0,000 $/h
  (aucun pod ne tourne)**, **auto-pay désactivé**. Environ 8 $ pour l'entraînement lui-même et ≈ 1,7 $
  de pod resté allumé après la fin (estimation). Leçon : **Terminate dès que `upload_…log` est fini.**
- ✅ Carte Visa •••• 6647 retirée : « No payment methods », solde 0,00 $, auto-pay désactivé. Plus aucun
  prélèvement possible sur Runpod.
- Incident : coupure de l'affichage Jupyter (Wi-Fi iPhone de Tim) ; sans effet sur l'entraînement, qui
  tourne en `nohup` sur le pod.
- (Ancienne note) Première sauvegarde attendue à l'étape 1 420 (~15:10 UTC = ~17:10 en Belgique ; le journal des envois est vide jusque-là, normal).

## 7. Fait aujourd'hui (12 octobre)

- [x] PC de Tim installé (CUDA, calibrations, Hugging Face)
- [x] SmolVLA entraîné sur `formes_v1` et relu sur Hugging Face (modèle final = `step7100`)
- [x] Solde Runpod à 0 $, aucun pod actif (spend rate 0,000 $/h), carte Visa retirée, auto-pay désactivé
- [x] Journal d'expériences rempli (ce fichier et `docs/roadmap-entrainement.md` §7.1)
- [x] Doc corrigée : 8 Go pour la 4070 de Tim, restes de pi0.5, checklist (sections 3 et 5), `CHANGELOG.md`

## 8. Prochaines étapes

### Pour Tim
- [ ] Brancher les bras et les 3 caméras (un port USB chacune, pas de hub), puis menu 1 « Installer ce
      PC », garde-fou (menu 2 → 3), caméras (menu 3 → 1 puis 3 → 2). **Ne jamais recalibrer.**
- [ ] Premiers essais du modèle **sans pièce**, main près de l'alimentation : menu 6 →
      `Wall-E-Romo/smolvla_formes_v1`
- [ ] Mesurer sur la 4070 (8 Go) la mémoire et le temps par décision de SmolVLA
- [ ] Si besoin, supprimer l'éventuel jeton exposé par erreur sur huggingface.co/settings/tokens
- [ ] Ne plus laisser un pod allumé : **Terminate** dès que `upload_…log` est fini

### À faire avec Arnaud
- [ ] **Lui montrer ce commit** (corrections de la doc, résultats du §7.1) et valider le push
- [ ] **Poubelle** : ~25 à 30 épisodes par forme, noms `POUBELLE_<FORME>_1` (checklist 6 bis)
- [ ] **Plusieurs pièces** dans l'alimentation, puis pièces superposées
- [ ] Préparer `formes_v2` (tout) et **réentraîner** ; le jeu de test des 4 formes reste le même, donc v1
      et v2 se comparent. Décider qui lance le Runpod et avec quel crédit
- [ ] **ACT** pour la comparaison : envoyer `act_formes_v1_commande_ecole.txt` à M. Baltus (jeton en
      écriture)
- [ ] Choisir les sauvegardes à tester ensemble (au moins `step5680` et le modèle final) et la feuille
      des positions tirées (les mêmes pour chaque modèle)
- [ ] Tester le modèle à deux au labo : 10 essais par forme, notés, bilan avec intervalle de Wilson

## 9. Corrections de la doc : faites

- `docs/roadmap-entrainement.md` : §2.1 (PC de Tim : 8 Go), calendrier (§3), §7.1 (nouveau, résultats
  mesurés), tableau des pistes du §7, §9.7, §11.3 (téléchargement ≈ 0,9 Go, plus de PaliGemma), §11.4,
  risques (§20).
- `docs/checklist.md` : sections 0, 3 et 5.
- `CHANGELOG.md` : entrées sous 2026-10-12 (Modifié (documentation), Hors dépôt).
- Rien n'est poussé : voir les commandes de push, à lancer **après accord**.
