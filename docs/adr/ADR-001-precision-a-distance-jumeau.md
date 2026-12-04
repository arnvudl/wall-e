# ADR-001 — Précision loin du pied du bras : jumeau calibré d'abord, RL ensuite

- Statut : **en partie réalisé** (mis à jour le 04/12/2026 d'après [historique-idees.md](../historique-idees.md)) : jumeau calibré et traducteur v3 codés, v3 désactivé par défaut et en réserve (jamais essayé sur le bras) ; correction de l'affaissement écartée ; apprentissage par renforcement en réserve
- Date : 2026-11-20 (vendredi) — objectif : mesure sur le bras lundi 23/11
- Auteur : Werner Vogels (architecture)
- Périmètre : SO-101 « chaîne industrielle » (cellule de conditionnement). Le pilotage à la main
  (Leap Motion) du repo `Jordaine777/so101-leap-teleop` est **hors périmètre**.

## 1. Contexte : ce qui est mesuré

| Fait | Source |
|---|---|
| Réussite selon la distance pièce → pied du bras : < 200 mm 1/1, 200-250 mm 1/3, > 250 mm **0/5** | `CHANGELOG.md`, enregistrement du 17/11 (223 s) |
| Retard de l'asservissement bras tendu : commande − mesure −1,3 à −2,0° (épaule), −1,2 à −1,8° (coude) au-delà de 240 mm, −0,1° à 193 mm | idem |
| Écart cinématique ↔ caméra qui grandit : ±5 mm (170-210 mm), −8 à +12 mm (> 250 mm) | idem, « cause pas établie » |
| Servos réglés P=16, **I=0**, D=32 par LeRobot 0.6.1 (réécrits à chaque connexion) | `.venv/.../so_follower/config_so_follower.py`, `so_follower.py:configure` |
| Jumeau actuel : angles posés (`mj_forward`), servo = retard du 1er ordre sans gravité | `robot_control/twin/sim.py`, `twin/dynamics.py` |
| Recalage du bras dans le jumeau : bras rigide (pied + zéros), erreur **9,9 mm RMS** | `calibration/twin/arm_base.json` |
| Traducteur pièce → posture : polynôme degré 2, erreur sur zones jamais vues **5 à 10°** (épaule/coude) | `calibration/traducteur_v2.json` |

**Calcul fait aujourd'hui (MuJoCo, modèle SO-101 amont, sans bouger le bras)** : couple de gravité sur
1 945 postures de prise, divisé par la raideur réaliste du servo (kp = 17,8 N·m/rad, `joints_properties.xml`).

| Portée | Affaissement épaule | Affaissement coude | Erreur au bout de la pince |
|---|---|---|---|
| 120-150 mm | 0,3° | 1,1° | 4,8 mm |
| 180-210 mm | 0,8° | 1,0° | 7,1 mm |
| 240-270 mm | 1,35° | 1,05° | 10,4 mm |
| 300-330 mm | 2,1° | 1,15° | 14,2 mm (surtout vers le bas) |

L'épaule colle aux mesures (−0,1° → −1,3/−2,0°). Le coude du modèle est plus plat que le réel. Les signes
LeRobot/MuJoCo ne sont pas alignés dans ce calcul : seules les amplitudes sont comparées.
Script : `Agents/.../scratch/gravity_sag.py` (lecture seule).

## 2. Diagnostic : trois erreurs qui grandissent avec la portée

1. **E1 — Le servo plie sous la gravité.** Régulation P seule, sans intégrale : l'écart final est
   proportionnel au couple, et ce couple grandit avec le bras de levier. **Probable** : les ordres de grandeur collent.
2. **E2 — La cinématique du jumeau est rigide.** Un bras rigide avec des zéros fixes ne représente ni la flexion
   des pièces imprimées ni une erreur de zéro (qui pèse plus loin). 9,9 mm RMS ≈ la tolérance des mâchoires.
   **Hypothèse** à trancher (étape 1).
3. **E3 — Le traducteur extrapole mal.** Un polynôme degré 2 en (x, y) n'est pas une cinématique inverse ;
   loin du centre des démonstrations, il dérive de 5 à 10°. **Mesuré.**

Conséquence pour le RL : le jumeau actuel ne reproduit **aucune** des trois erreurs. Une politique entraînée
dedans apprendrait un bras qui n'existe pas.

## 3. Décision

Construire un **jumeau quasi-statique calibré** (géométrie + flexion sous gravité), l'utiliser comme
**traducteur physique** (cinématique inverse sur le jumeau), puis seulement ajouter la dynamique du servo et le RL.
La fidélité visuelle (rendu) n'est pas prioritaire pour ce problème.

## 4. Alternatives et compromis

| Option | Gain attendu | Coût | Risque | Verdict |
|---|---|---|---|---|
| A. Monter P à 32-48 (comme le repo Leap) | Réduit E1 tout de suite | 1 ligne | Le modèle a appris sur le bras à P=16 : les démonstrateurs compensaient l'affaissement. Le bras raidi dépasserait. Bourdonnement au-delà de 64 (README du repo) | Variante à tester **après** l'étape 3, en A/B, pas avant |
| B. Jumeau calibré + traducteur physique (**choisi**) | Corrige E2 et E3, mesure E1 | 2-3 jours, hors bras, données déjà sur le PC | Si la flexion n'explique pas l'erreur, l'étape 1 le montre vite | **Oui** |
| C. Identification complète + randomisation + RL sur SmolVLA | Robustesse | Semaines ; RL sur un VLA avec 8 Go = recherche | Écart sim-réel non maîtrisé | Non pour lundi |
| D. Réenregistrer des démonstrations loin + réentraîner | Fiable sur E3 | Séance + GPU Runpod (crédit) | Ne corrige pas E1/E2 | Plan de secours si B échoue |

## 5. Plan (tout hors bras jusqu'à lundi)

| # | Travail | Critère de réussite (sinon on s'arrête et on le dit) |
|---|---|---|
| 1 | Ajouter à l'ajustement du bras (`scripts/fit_arm_pose.py`, `twin/grasps.py`) une flexion par articulation Δq = c·τ_gravité(q), sur les 9 jeux v2 du cache local, avec un jeu mis de côté | RMS < 5 mm (contre 9,9) et erreur résiduelle **plate** selon la portée sur le jeu mis de côté |
| 2 | Traducteur v3 : cinématique inverse sur le jumeau calibré (+ affaissement), petit polynôme seulement en correction | Erreur sur zones jamais vues < 2° (contre 5-10°) ; erreur bout de pince < 5 mm de 120 à 350 mm |
| 3 | Servo du jumeau : actionneurs MuJoCo en physique (kp, kv, frottement identifiés sur les commandes/mesures des Rec du 17/11), gravité active | Le jumeau reproduit le retard par bande de portée à 0,3° près |
| 4 | **Lundi, sur le bras, avec l'accord d'Arnaud** : A/B traducteur v2 vs v3, 3 bandes de distance (< 200, 200-250, > 250 mm), mêmes réglages (step2000, async, bruit 0,8 prévu le 20/11 ; le défaut actuel est 0,55) | Voir §6 |

Les étapes 1-2 suffisent pour l'essai de lundi. L'étape 3 sert au RL.

## 6. « 75 % » : ce qu'on pourra dire honnêtement lundi

Le jumeau ne certifie rien : seul le bras compte. Intervalle de confiance à 95 % (Wilson) :

| Essais | Réussites | Intervalle réel probable |
|---|---|---|
| 24 | 18 (75 %) | 55 à 88 % |
| 40 | 30 (75 %) | 60 à 86 % |

Pour dire « 75 % » sans crainte, il faut **au moins 40 approches réparties sur les 3 bandes**, et donner
le taux par bande. Avec 24 essais on peut seulement dire « environ 75 %, au moins 55 % ».

## 7. RL, après validation du jumeau

Ne pas réentraîner SmolVLA par RL. Entraîner un **petit correctif** (position de la pièce → correction de
2-4 angles de la posture cible), PPO dans MuJoCo sans rendu, sur CPU/GPU local, en partant du traducteur v3.
Pas d'image à simuler, donc pas d'écart visuel sim-réel ; le gain se mesure par bande de portée comme au §6.

## 8. Garde-fous

- Travail sur une branche dédiée, jamais `main` (règle du canal, dépôt partagé avec Tim).
- Aucun mouvement du bras, aucun changement de gain servo, aucun crédit GPU sans accord explicite.
- Tests d'abord (`pytest`), `CHANGELOG.md` et `docs/rapport-technique.md` à jour (AGENTS.md du dépôt).
- Ce qu'on n'a pas vérifié : la cause exacte de E2 (étape 1), l'écart du coude entre modèle et réel,
  la couverture des démonstrations au-delà de 250 mm.
