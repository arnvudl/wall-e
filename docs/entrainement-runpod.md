# Entraîner sur Runpod : la procédure et ce qui s'est passé

Ce document sert à **ne pas refaire les mêmes erreurs**. Il décrit la procédure qui a marché pour
SmolVLA sur `formes_v1` (12 octobre 2026, lancé par Tim) et tout ce qui a coûté du temps ou de l'argent.

## 1. La procédure

```mermaid
flowchart TD
    A["PC : menu 4 → 4<br/>modèle + jeu préparé"] --> B["Script<br/>outputs/train/JOB_runpod.sh"]
    B --> C["Runpod : déployer un pod<br/>(carte, modèle PyTorch, disque)"]
    C --> D["Jupyter : Upload du script<br/>puis bash JOB_runpod.sh"]
    D --> E["hf auth login<br/>(jeton en écriture, tapé par l'humain)"]
    E --> F["Entraînement en arrière-plan (nohup)<br/>+ envoi automatique de chaque sauvegarde"]
    F --> G{"Modèle final et dernière<br/>sauvegarde sur Hugging Face ?"}
    G -- oui --> H["TERMINATE le pod<br/>(pas Stop)"]
    G -- non --> F
```

1. **Sur le PC :** menu 4 → 4, choisir le modèle et le jeu préparé. Le script contient l'installation
   de LeRobot, la commande `lerobot-train` complète et un **envoi automatique** de chaque sauvegarde
   vers `Wall-E-Romo/<job>_step<N>` (privé) pendant l'entraînement.
2. **Sur Runpod :** déployer le pod. **Le collage dans le terminal web ne marche pas** : ouvrir Jupyter,
   « Upload » du script, puis dans un terminal Jupyter : `bash <job>_runpod.sh`.
3. **`hf auth login`** avec un jeton **en écriture** sur `Wall-E-Romo`, tapé par l'humain, jamais collé
   dans une conversation ni un fichier.
4. **Suivre** `/workspace/train_<job>.log` (étapes, `loss`, `eval_loss`) et
   `/workspace/upload_<job>.log` (« ✓ Uploaded »).
5. **Noter les `eval_loss`** au fur et à mesure : elles ne partent pas sur Hugging Face.
6. **Dès que le modèle final est en ligne : Terminate.**

## 2. Ce qui s'est passé le 12 octobre

| Élément | Valeur ✅ |
|---|---|
| Carte | **H100 PCIe** (80 Go, 2,89 $/h, 16 vCPU), modèle PyTorch 2.8.0, disque conteneur 50 Go, sans volume |
| Données | `Wall-E-Romo/so101_formes_v1_train` : 315 épisodes appris, 37 de validation |
| Recette | SmolVLA, lots de 64, 7 100 étapes, vision gelée, 100 M de paramètres appris sur 450 M |
| Mémoire | ~20 Go sur 80 |
| Vitesse | ~1,27 s/étape **validations comprises** ; ~2 h 25 au total (14:44 → 17:10 UTC) |
| Courbes | `loss` 0,649 → ~0,12 ; `eval_loss` 0,271 (400) → 0,247 (1 200) → 0,229 (4 800) → **0,209 (5 200)** → 0,234 (5 600) → 0,225 (6 000) |
| Sauvegardes | `smolvla_formes_v1_step1420`, `2840`, `4260`, `5680`, `7100` + `smolvla_formes_v1` (= `step7100`, même fichier) |
| Coût | **≈ 9,76 $** sur 10 $ rechargés : ≈ 8 $ utiles, ≈ 1,7 $ de pod resté allumé |

**Lecture des courbes :** la validation baisse puis **plafonne** autour de 0,21 et 0,23 sans remonter
nettement : pas de sur-apprentissage net. L'écart avec l'entraînement (~0,1) est normal avec 315
épisodes. La meilleure validation (étape 5 200) n'a pas de sauvegarde : on testera **`step5680` et le
modèle final**. Une `eval_loss` basse ne garantit pas la réussite sur le bras.

## 3. Les erreurs à ne pas refaire

| Erreur | Ce que ça a coûté | À faire la prochaine fois |
|---|---|---|
| **Pod pas terminé** à la fin | ~1,7 $ ; le pod a tourné jusqu'à un solde de 0 $ | **Terminate** dès que `upload_<job>.log` montre le modèle final |
| Durée estimée sans les **validations** | Fin à 19 h 10 au lieu de ~17 h | Compter ~70 s de validation toutes les 400 étapes (~20 min) |
| Prix de la H100 absents du programme (seulement L40S et A100) | Projection faite à la main | Ajouter la H100 au tableau des cartes, ou choisir une L40S (plus lente, moins chère) |
| **Jeton collé par erreur** dans une conversation | Jeton à révoquer | Le taper seulement dans `hf auth login` ; révoquer tout jeton exposé sur huggingface.co/settings/tokens |
| Collage impossible dans le terminal web | Temps perdu | Passer directement par Jupyter (Upload) |
| Coupure Wi-Fi de l'affichage Jupyter | Rien : l'entraînement tourne en `nohup` | Ne pas paniquer ; relire les journaux à la reconnexion |
| `data_s` (chargement des vidéos) au double de `updt_s` au démarrage | Rien : ça s'est stabilisé seul (~0,5 s) | Relever l'étape 200 ou 300 avant de décider de relancer |

**Sécurité du compte :** carte bancaire retirée de Runpod, **auto-pay désactivé**, solde 0 $. Recharger
seulement le montant nécessaire, juste avant de lancer.

## 4. Avant de payer le prochain entraînement

- [ ] Jeu préparé et **vérifié** sur Hugging Face
- [ ] Crédit rechargé : coût estimé + ~2 $ de marge (installation ~0,5 à 1 $)
- [ ] Carte choisie : H100 PCIe (~2 h 25 pour 7 100 étapes, ≈ 8 $) ou L40S (plus lente ⚠, moins chère à
      l'heure)
- [ ] Qui surveille, et qui fait **Terminate**
- [ ] Où noter les `eval_loss` (journal, puis `CHANGELOG.md`)

## 5. Diagnostiquer un entraînement et un modèle (sans le bras)

**Combien d'étapes.** Le blog de SmolVLA fine-tune ses données SO-100 en **20 000 étapes** (lots de 64). Notre
premier essai en a fait 7 100 (~5 passages). La recette SmolVLA du programme vise maintenant **14 passages**
(≈ 20 000 étapes pour 100 000 images) avec **10 sauvegardes** ; le nombre de passages se change à l'écran
(`so101 train-commands`). Le chiffre « 200 000 étapes » du papier concerne le préentraînement (lots de 256), pas
notre adaptation : ne pas s'y fier.

**Lire la courbe.** Copier `train_<modèle>.log` du pod ou du serveur, puis :

```powershell
.venv\Scripts\python.exe -m robot_control.cli diagnose-training train_smolvla_v2.log --steps 20000 --save-every 2000
```

Le programme donne la meilleure étape de validation, dit si la courbe sur-apprend, plafonne ou baisse encore, et
nomme la sauvegarde à tester en premier. Une validation basse ne garantit pas la réussite sur le bras : tester 2 ou 3
sauvegardes.

**Mesurer un modèle sans le bras** (`scripts/diagnose_model.py`) : pour quelques images d'épisodes de test, il
demande plusieurs paquets au modèle avec des départs aléatoires différents et affiche l'erreur (écart au geste de
l'opérateur), la **dispersion** (le hasard), la **rugosité** (secousses dans un paquet) et le **saut** (écart entre
la fin d'un paquet et le début du suivant, en pas normaux).

Mesure du 20 octobre sur `smolvla_formes_v1` (v1, 3 images × 4 tirages sur `CERCLE_1`, **petit échantillon**) :

| Bruit de départ | Erreur | Dispersion | Rugosité | Saut entre paquets |
|---|---:|---:|---:|---:|
| × 1 (normal) | 10,7 | 3,5 | 1,95 | 6,5 |
| × 0,5 | 8,2 | 1,9 | 0,70 | 7,7 |
| × 0,01 | 8,0 | 0,04 | 0,15 | 9,1 |

Lecture : le hasard explique les **secousses à l'intérieur d'un paquet** (rugosité divisée par 13) et un peu de
l'erreur, mais **pas le saut entre deux paquets**, qui reste de 6 à 10 pas normaux quel que soit le bruit. Il faut
donc les deux : moins de hasard **et** l'inférence asynchrone (le serveur calcule le paquet suivant pendant que le
bras joue le courant, et les deux paquets sont fondus). Réserve : un bruit presque nul rend le modèle déterministe,
ce qui peut le faire choisir une « moyenne » quand deux gestes sont possibles ; à vérifier sur le bras. Le saut est
mesuré avec les images de l'opérateur, pas celles du modèle en action : c'est un indice, pas une preuve.

**Asynchrone sur le bras** : `so101 test-model`, mode 3 (SmolVLA). Demande `grpcio`
(`.venv\Scripts\python.exe -m pip install "lerobot[async]"`). Pas encore essayé sur le bras.

