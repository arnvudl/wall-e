# Rapport technique — choisir la bonne pièce sans réentraîner

Pôle IA · Projet Robotique & IA (HELMo) · état au 12 octobre 2026. Version simple :
[strategie.md](strategie.md). Ce qui est déjà fait : [v1.md](v1.md).

Fiabilité : ✅ mesuré ou vérifié dans le code de LeRobot 0.6.1 · 📖 publié (sources §9) · ⚠ hypothèse à
tester.

---

## 1. Contexte et problème

Nous avons affiné **SmolVLA** [1] (≈ 450 M de paramètres, vision-langage gelée, expert d'action entraîné
par *flow matching* [5]) sur 315 démonstrations téléopérées (bras SO-101, 3 caméras), **chacune avec une
seule pièce** dans une zone d'alimentation de 3 × 3 cases. Le modèle `Wall-E-Romo/smolvla_formes_v1`
atteint une `eval_loss` de 0,21–0,23 (✅, [v1.md](v1.md)).

En démonstration, plusieurs pièces sont présentes (dont des **non conformes** : plus grandes, plus
petites, ou d'une autre couleur). La vision (YOLO + OpenCV) sait lesquelles sont bonnes et où elles
sont ; le modèle de geste, lui, **n'a aucune notion de nos coordonnées** et n'a jamais appris à choisir
entre plusieurs objets. Le cas difficile : **deux pièces visuellement proches** (deux étoiles vertes dont
une trop grande), que la consigne seule ne distingue pas.

**Contraintes :**
- pas de nouvel entraînement payant avant d'avoir mesuré v1 (un entraînement ≈ 8–10 $) ;
- deux PC à 8 Go de mémoire graphique ;
- matériel remonté à chaque séance : les caméras ne reviennent jamais exactement au même endroit ;
- un autre groupe utilise déjà le masquage des distracteurs.

## 2. État de l'art utile

| Travail | Idée | Réentraîne ? | Ce qu'on en retient |
|---|---|---|---|
| **V-GPS** [2] (CoRL 2024) | Échantillonner plusieurs actions d'une politique généraliste et **les re-classer** avec une fonction de valeur | Non (la politique) | Le principe « proposer K, garder la meilleure » ; il faut une politique **stochastique** |
| **ITPS** [3] (ICRA 2025) | **Orienter une politique gelée** au moment de l'inférence avec un point, un tracé ou une correction ; l'échantillonnage stochastique donne le meilleur compromis entre intention et sortie de distribution | Non | Le point cible vient chez nous de la vision, pas d'un humain |
| **TAG** [4] (2026) | Comparer la prédiction sur l'observation normale et sur une observation où **l'objet cible est effacé** ; la différence sert de guidage résiduel (comme le *classifier-free guidance* [6]) | **Oui** (données contrefactuelles : détection, segmentation, effacement vidéo) | L'idée du contraste ; nous la testons **sans** entraînement |
| **CGVD** [7] (2026) | Effacer les **distracteurs** par inpainting avant la politique : 43,0 % → 77,5 % de réussite en scène encombrée | Non | C'est le masquage : notre **référence** et filet de sécurité |
| **FM-Steer** [8] (CVPR 2026, à confirmer) | Sélection guidée par une valeur pour les politiques à *flow matching* | Non (un vérificateur appris) | Confirme que la famille de SmolVLA se prête à ce tri |
| **RTC** [9] (NeurIPS 2025) | Calculer le paquet suivant pendant l'exécution du paquet courant | Non | Évite les pauses ; disponible dans `lerobot-rollout` |

## 3. Ce que fait SmolVLA, et pourquoi on peut l'orienter

Notation :
- observation $o$ = 3 images, état $q \in \mathbb{R}^6$ (angles des moteurs), consigne $\ell$ ;
- le modèle produit un paquet $A \in \mathbb{R}^{50 \times 6}$ (1,67 s à 30 Hz) en intégrant un champ de
  vitesse $v_\theta(A_\tau, \tau \mid o, \ell)$ depuis un bruit $A_0 \sim \mathcal{N}(0, I)$, en 10 pas
  d'Euler.

✅ Vérifié dans `lerobot/policies/smolvla/modeling_smolvla.py` : `sample_actions(..., noise=None)` tire
un nouveau bruit à chaque appel, et le bruit peut être **fourni**. Donc :
1. avec $K$ bruits différents, on obtient $K$ paquets différents pour la même observation ;
2. avec les **mêmes** bruits, on peut comparer deux observations ($o$ et $o$ effacée) toutes choses
   égales par ailleurs.

**Hypothèse centrale ⚠ :** face à deux pièces, la distribution des gestes est **multimodale** : certains
tirages vont vers la pièce 1, d'autres vers la pièce 2. Si elle « moyenne » au contraire (gestes entre
les deux), la sélection seule ne suffit pas.

## 4. La méthode proposée

```mermaid
flowchart TD
    O["Observation o<br/>(3 images, angles, consigne)"] --> V["Vision : pièces p₁…pₙ en cm<br/>(homographie ArUco), conformes ?"]
    V --> T["Orchestrateur : cible p*"]
    O --> K["SmolVLA v1 : K paquets<br/>(bruits ε₁…ε_K)"]
    O --> E["o effacée : cible remplacée<br/>par la table vide"]
    E --> KE["SmolVLA v1 : K paquets<br/>(MÊMES bruits)"]
    T --> G["g(p*) : posture de saisie<br/>attendue (apprise sur nos démos)"]
    K --> S["Score de chaque paquet"]
    KE --> S
    G --> S
    S --> X["Exécuter le meilleur paquet<br/>(puis recommencer)"]
```

### 4.1 Coordonnées de table (ArUco)

4 marqueurs ArUco (`DICT_4X4_50`, 40 mm) collés sur le tapis ; à chaque démarrage, OpenCV les détecte et
calcule l'homographie image → table [10]. Les positions en cm restent valables quand la caméra a bougé,
puisque les marqueurs voyagent avec le tapis. Pour les enregistrements existants (sans marqueurs), on
calcule l'homographie une fois par jeu, à la main.

### 4.2 La posture de saisie attendue $g(p)$ — une rétro-ingénierie par les données

Pour chacun de nos 390 épisodes :
- la **position de la pièce** $p$ (première image `globale`, détection par couleur ✅ déjà testée) ;
- la **posture au moment de la saisie** $q_{\text{grasp}}$ (image où le moteur de la pince se ferme).

On ajuste $g : p \mapsto q_{\text{grasp}}$ avec une forme physique (rotation de la base ≈
$\operatorname{atan2}$ de la position par rapport au pied du bras, allongement selon la distance) plus
une petite régression. Pas de modèle 3D du bras ni de `placo` (indisponible sous Windows). La précision
demandée est faible : il suffit de **distinguer** deux pièces.

### 4.3 Score d'un paquet

Avec $q_T(A)$ la posture en fin de paquet (ou la direction prise depuis $q_0$) :

$$
s_{\text{cible}}(A) = -\,\lVert W\,(q_T(A) - g(p^{star}*)) \rVert
\;+\; \lambda \min_{j \neq *} \lVert W\,(q_T(A) - g(p_j)) \rVert
$$

($W$ pondère surtout la base, l'épaule et le coude ; le second terme pénalise les gestes qui vont vers
une autre pièce.)

**Contraste « bah non, c'est pas là » (inspiré de TAG, sans entraînement).** Pour le même bruit
$\varepsilon_k$, $A_k = \pi(o, \varepsilon_k)$ et $\tilde A_k = \pi(\tilde o, \varepsilon_k)$, où $\tilde o$
est l'observation avec la cible effacée. $\tilde A_k$ indique où le bras irait **sans** la cible ; on
favorise les paquets qui s'en écartent dans la direction de $g(p^{star}*)$ :

$$
s(A_k) = s_{\text{cible}}(A_k) + \beta \,\big\langle q_T(A_k) - q_T(\tilde A_k),\; g(p^{star}*) - q_0 \big\rangle
$$

**Variante plus forte (à essayer ensuite) :** guidage directement sur le champ de vitesse, comme le
*classifier-free guidance* [6] : $v = v_\theta(\cdot \mid o) + w\,(v_\theta(\cdot \mid o) - v_\theta(\cdot
\mid \tilde o))$. Elle demande de modifier la boucle d'intégration de SmolVLA dans LeRobot.

**Pourquoi le contraste a un sens sans entraînement ⚠ :** dans nos démonstrations, la zone d'alimentation
devient vide à la fin de chaque épisode (la pièce est partie) ; le modèle a donc déjà vu des scènes « sans
pièce ». TAG, lui, entraîne le modèle sur des vidéos effacées ; nous n'avons pas cette garantie, d'où
le test (§6).

### 4.4 Effacer une pièce

Photo de la **table vide** par caméra en début de séance ; les pixels de la pièce (contour donné par la
vision) sont remplacés par ceux de la photo vide. Caméras fixes pendant la séance, donc pas besoin d'un
modèle d'effacement (TAG utilise GroundingDINO, SAM 2 et MiniMax-Remover [4]). Pour `gauche` et `droite`,
la pièce se retrouve via l'homographie de chaque vue.

### 4.5 La dépose

Une fois la pince fermée sur la pièce, le modèle est coupé et un **trajet enregistré une fois au leader**
est rejoué vers la poubelle ou vers la case $k$ de la zone d'échange : dépose répétable, case exacte
pour le P-Robo, pas d'entraînement supplémentaire.

## 5. Coût de calcul (✅ mesuré, RTX 4060 portable 8 Go, `scripts/bench_smolvla.py`)

| Calcul | Temps | Remarque |
|---|---:|---|
| 1 paquet | 828 ms | inférence normale |
| Lot de 2 | 908 ms | contraste sur 1 tirage |
| Lot de 8 | ~1 090 ms | V-GPS / ITPS, $K = 8$ |
| Lot de 16 | 1 446 ms | $K = 8$ + contraste |
| Mémoire max | 1,6 Go | |

Tout tient sous la durée d'un paquet (1,67 s) : avec RTC [9], le bras n'attend pas. Mesure faite avec des
images aléatoires : vitesse seulement.

## 6. Protocole expérimental

| # | Question | Mesure | Bras ? |
|---|---|---|---|
| E1 | v1 réussit-il une pièce seule ? | réussite par forme, 10 essais, intervalle de Wilson [11] | oui |
| E2 | Avec 2–3 pièces **différentes**, la consigne suffit-elle ? | taux de bonne pièce / mauvaise pièce / raté | oui |
| E3 | Les $K$ tirages sont-ils **multimodaux** ? | pour des scènes à 2 pièces, part des $q_T(A_k)$ les plus proches de chaque $g(p_j)$ | **non** (bras immobile) |
| E4 | La sélection (§4.3) augmente-t-elle le taux de bonne pièce ? | E2 avec sélection, mêmes positions | oui |
| E5 | Le contraste apporte-t-il en plus ? | E4 + contraste | oui |
| E6 | Comparaison au masquage | mêmes scènes, masquage des autres pièces [7] | oui |

Pour chaque essai : **bonne pièce saisie**, **mauvaise pièce**, **raté**, comptés séparément (les
confondre masque le vrai défaut). Mêmes positions tirées pour chaque méthode.

## 7. Risques

| Risque | Conséquence | Parade |
|---|---|---|
| Distribution « moyennée » au lieu de multimodale (E3) | La sélection n'a rien de bon à choisir | Contraste, puis guidage sur la vitesse ; sinon masquage |
| $g$ imprécis dans les zones peu couvertes (nos pièces sont sur 9 points ✅) | Mauvais score | Forme physique pour $g$ ; nouvelles données partout dans la zone |
| Caméras déplacées entre séances (✅ constaté : le cercle a été filmé autrement) | v1 dégradé, homographies fausses | ArUco ; réentraînement v2 sur plusieurs montages |
| Effacement imparfait (ombres, pièces collées) | Contraste bruité | Contour précis (segmentation), table vide de la séance |
| Pièces superposées | Effacement impossible proprement | Cas bonus : on prend celle du dessus |

## 8. Ce qui reste un réentraînement (v2)

Un seul, après E1–E6 : données sur plusieurs montages, formes mélangées, marqueurs en place, pièces
partout, augmentation géométrique plus forte. Les méthodes du §4 s'appliquent ensuite **telles quelles**
au modèle v2.

## 9. Sources

1. M. Shukor, R. Cadene et al., *SmolVLA: A Vision-Language-Action Model for Affordable and Efficient
   Robotics*, 2025. [arXiv:2506.01844](https://arxiv.org/abs/2506.01844)
2. M. Nakamoto, O. Mees, A. Kumar, S. Levine, *Steering Your Generalists: Improving Robotic Foundation
   Models via Value Guidance* (V-GPS), CoRL 2024. [arXiv:2410.13816](https://arxiv.org/abs/2410.13816) ·
   [PMLR](https://proceedings.mlr.press/v270/nakamoto25a.html)
3. Y. Wang et al., *Inference-Time Policy Steering through Human Interactions* (ITPS), ICRA 2025.
   [arXiv:2411.16627](https://arxiv.org/abs/2411.16627) ·
   [NVIDIA Research](https://research.nvidia.com/publication/2025-05_inference-time-policy-steering-through-human-interactions)
4. J. Zhou et al., *TAG: Target-Agnostic Guidance for Stable Object-Centric Inference in
   Vision-Language-Action Models*, 2026. [arXiv:2603.24584](https://arxiv.org/abs/2603.24584)
5. Y. Lipman et al., *Flow Matching for Generative Modeling*, ICLR 2023.
   [arXiv:2210.02747](https://arxiv.org/abs/2210.02747)
6. J. Ho, T. Salimans, *Classifier-Free Diffusion Guidance*, 2022.
   [arXiv:2207.12598](https://arxiv.org/abs/2207.12598)
7. S. Song et al., *Overcoming Visual Clutter in Vision Language Action Models via Concept-Gated Visual
   Distillation*, 2026. [arXiv:2603.10340](https://arxiv.org/abs/2603.10340)
8. *FM-Steer: Enhance Generalist Policies with Value-Guided Cascaded Denoising*, CVPR 2026 (venue à
   confirmer). [chatpaper](https://chatpaper.com/paper/293668)
9. K. Black, M. Y. Galliker, S. Levine, *Real-Time Execution of Action Chunking Flow Policies* (RTC),
   NeurIPS 2025. [arXiv:2506.07339](https://arxiv.org/abs/2506.07339)
10. S. Garrido-Jurado et al., *Automatic generation and detection of highly reliable fiducial markers
    under occlusion* (ArUco), Pattern Recognition, 2014.
11. E. B. Wilson, *Probable Inference, the Law of Succession, and Statistical Inference*, JASA, 1927.
12. Physical Intelligence, *π0.5: a Vision-Language-Action Model with Open-World Generalization*, CoRL
    2025. [arXiv:2504.16054](https://arxiv.org/abs/2504.16054) — écarté chez nous (trop gros pour 8 Go).
13. T. Zhao et al., *Learning Fine-Grained Bimanual Manipulation with Low-Cost Hardware* (ACT), 2023.
    [arXiv:2304.13705](https://arxiv.org/abs/2304.13705) — notre base de comparaison.
14. S. Ross, G. Gordon, D. Bagnell, *A Reduction of Imitation Learning and Structured Prediction to
    No-Regret Online Learning* (DAgger), AISTATS 2011. [arXiv:1011.0686](https://arxiv.org/abs/1011.0686)
