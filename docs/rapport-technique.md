# 3-Monkeys : désigner l'objet à saisir à une politique vision-langage-action gelée, sans réentraînement

**Pôle IA · Projet Robotique & IA (HELMo, G. Baltus) · Arnaud, Tim · état au 12 octobre 2026**

Version simple pour le professeur : [strategie.md](strategie.md) · version grand public :
[defi-3-singes.md](defi-3-singes.md) · travail réalisé : [v1.md](v1.md).

Fiabilité des affirmations : ✅ mesuré ou vérifié dans le code de LeRobot 0.6.1 · 📖 publié (références
§10) · ⚠ hypothèse, à tester. **3-Monkeys est un nom de travail** : il ne sera conservé que si les
expériences du §6 confirment l'hypothèse centrale (H3).

---

## Résumé

Une politique vision-langage-action (VLA), SmolVLA [1], affinée sur 315 démonstrations ne contenant
**qu'un seul objet**, sait saisir une pièce mais **ne peut pas savoir laquelle** prendre lorsque plusieurs
pièces, éventuellement visuellement identiques, sont présentes : elle ne reçoit aucune information sur
la cible. Plutôt que de réentraîner la politique (coût, nouvelles données), nous proposons **3-Monkeys**,
un schéma d'**orientation au moment de l'inférence** qui répartit le problème entre trois agents : une
**perception** qui localise les pièces et juge leur conformité, un **orchestrateur** qui choisit la cible,
et la **politique gelée** qui ne fait que proposer des gestes. La cible est désignée **sans modifier la
politique** : (i) on tire $K$ propositions de geste grâce au caractère stochastique du *flow matching* ;
(ii) on les classe par un **score géométrique** fondé sur une carte position → posture de saisie apprise
sur nos propres démonstrations ; (iii) on ajoute un **contraste contrefactuel** — la prédiction obtenue
quand la cible est effacée de l'image indique où le bras irait *sans* elle. Le coût mesuré est de
$T(K) \approx 800 + 40\,K$ ms sur une carte de 8 Go, compatible avec l'exécution en temps réel ✅.

---

## 1. Introduction

### 1.1 Contexte

Cellule de conditionnement : un bras SO-101 prend une pièce dans une zone d'alimentation 3 × 3 et la
dépose dans une zone d'échange (reprise par un bras Stäubli) ou à la poubelle si elle est non conforme
(plus grande, plus petite, ou d'une autre couleur que prévu). La politique de saisie est apprise par
imitation (téléopération leader → follower), selon la recommandation de l'énoncé.

### 1.2 Le problème, avec les 3 singes

| Agent | Rôle | Voit | Décide | Agit |
|---|---|:---:|:---:|:---:|
| 🙈 Perception (caméras + YOLO + OpenCV) | localise, classe, juge la conformité | ✅ | ❌ | ❌ |
| 🙊 Orchestrateur (humain en test, puis programme) | connaît la mission, choisit la cible | ❌ | ✅ | ❌ |
| 🙉 Politique (SmolVLA, gelée) | produit le geste | ✅ *pixels, sans savoir quoi chercher* | ❌ | ✅ |

L'orchestrateur connaît la cible **en coordonnées de table** ; la politique ne comprend que des images,
des angles et des consignes en langage naturel apprises sur des scènes à un seul objet. **Le canal entre
🙊 et 🙉 ne transporte pas l'information « laquelle ».**

### 1.3 Contributions

1. Une formulation du problème de **désignation de cible** pour une politique gelée (§2).
2. **3-Monkeys** : sélection parmi $K$ propositions par un score géométrique **appris sur nos
   démonstrations** (sans modèle 3D du bras), et contraste contrefactuel **sans entraînement** (§4).
3. Une mesure de coût sur matériel grand public (§5) et un protocole expérimental (§6).

---

## 2. Formulation du problème

### 2.1 Notations

| Symbole | Signification |
|---|---|
| $o_t$ | observation à l'instant $t$ : 3 images, état $q_t$, consigne $\ell$ |
| $q_t \in \mathbb{R}^6$ | angles des 6 moteurs (base, épaule, coude, poignet ×2, pince) |
| $\ell$ | consigne en anglais (« Pick the green star and place it in the exchange zone ») |
| $A \in \mathbb{R}^{H \times 6}$ | paquet d'actions, $H = 50$ pas (1,67 s à 30 Hz) |
| $\pi_\theta$ | politique SmolVLA, paramètres $\theta$ **gelés** |
| $\mathcal{P} = \{p_1, \dots, p_n\}$ | positions des pièces sur la table, en cm |
| $p^\star \in \mathcal{P}$ | position de la pièce cible, choisie par l'orchestrateur |
| $\tilde o_t$ | observation contrefactuelle : $o_t$ où la cible a été effacée |
| $K$ | nombre de propositions tirées |

### 2.2 Énoncé

On cherche une règle de décision $\mathcal{D}$ qui, à partir de $o_t$, de $\mathcal{P}$ et de $p^\star$,
produit un paquet $A_t$ tel que le bras saisisse la pièce en $p^\star$ :

$$
A_t = \mathcal{D}\big(\pi_\theta,\; o_t,\; \mathcal{P},\; p^\star\big)
\qquad\text{avec } \theta \text{ inchangé.}
$$

**En clair :** on n'a pas le droit de toucher au modèle. On cherche seulement une façon de **l'utiliser**
pour qu'il aille vers la pièce voulue.

### 2.3 Pourquoi la politique seule échoue

Pendant l'entraînement, chaque scène contient une seule pièce $p$ : la consigne et l'image désignent
**toujours le même objet**. Rien n'oblige donc la politique à associer une entrée à **une** pièce parmi
plusieurs. Avec deux pièces de même forme et même couleur, la consigne $\ell$ est identique pour les
deux : l'information « laquelle » est **absente de l'entrée**. Aucun modèle, si bon soit-il, ne peut la
deviner.

---

## 3. Travaux liés

| Travail | Mécanisme | Ce qui est appris | Entraînement de la politique | Lien avec 3-Monkeys |
|---|---|---|---|---|
| **V-GPS** [2] (CoRL 2024) | tirer $K$ actions, les **re-classer** | une fonction de valeur (RL hors ligne) | aucun | même principe ; notre score est **géométrique** au lieu d'une valeur apprise |
| **ITPS** [3] (ICRA 2025) | orienter l'échantillonnage vers un **point**, un tracé ou une correction | rien | aucun | le point cible vient chez nous de la perception, pas d'un humain |
| **TAG** [4] (2026) | différence entre prédiction normale et prédiction sur **objet effacé**, utilisée comme guidage | la politique, sur des données contrefactuelles | **oui** | nous reprenons le contraste **sans** entraînement |
| **CGVD** [7] (2026) | **effacer les distracteurs** par inpainting | rien | aucun | le masquage : notre **référence** (43,0 % → 77,5 % 📖) |
| **FM-Steer** [8] (CVPR 2026, à confirmer) | sélection guidée par valeur pour politiques à *flow matching* | un vérificateur | aucun | même famille de politique que SmolVLA |
| **CFG** [6] | combinaison de deux prédictions (avec / sans condition) | rien de plus | — | forme de la variante « guidage du champ » (§4.7) |
| **RTC** [9] (NeurIPS 2025) | calcul du paquet suivant pendant l'exécution | rien | aucun | absorbe le surcoût de calcul (§5) |

**Positionnement :** à notre connaissance, aucun de ces travaux ne combine (a) un score de ciblage
**appris sur les démonstrations du robot lui-même**, (b) un contraste contrefactuel **sans
entraînement**, (c) sur un bras à bas coût avec des cartes grand public. Cette affirmation reste à
vérifier par une recherche bibliographique plus large.

---

## 4. Méthode

### 4.1 Vue d'ensemble

```mermaid
flowchart TD
    O["Observation oₜ<br/>(3 images, angles, consigne)"] --> V["🙈 Perception<br/>pièces p₁…pₙ en cm, conformité"]
    V --> T["🙊 Orchestrateur<br/>cible p*"]
    O --> K["🙉 Politique gelée<br/>K paquets, bruits ε₁…ε_K"]
    O --> E["Effacement de la cible<br/>→ õₜ"]
    E --> KE["🙉 Politique gelée<br/>K paquets, MÊMES bruits"]
    T --> G["Posture de saisie attendue g(p*)"]
    K --> S["Score sₖ"]
    KE --> S
    G --> S
    S --> X["Exécuter argmax sₖ<br/>puis recommencer au paquet suivant"]
```

### 4.2 Génération des gestes par la politique (rappel)

SmolVLA produit un paquet par *flow matching* [5] : partant d'un bruit, il le transforme
progressivement en geste en suivant un champ de vitesse appris.

$$
A^{(0)} = \varepsilon \sim \mathcal{N}(0, I), \qquad
A^{(i+1)} = A^{(i)} + \Delta\tau \; v_\theta\big(A^{(i)}, \tau_i \mid o_t, \ell\big), \qquad
A = A^{(N)}
$$

| Élément | En français |
|---|---|
| $\varepsilon \sim \mathcal{N}(0, I)$ | un tirage au hasard (bruit gaussien) de la même taille que le paquet |
| $v_\theta(\cdot)$ | la « flèche » que le modèle indique : dans quelle direction modifier le geste brouillon |
| $\Delta\tau$, $N = 10$ | on avance par 10 petits pas ✅ (`num_steps = 10`) |
| $A$ | le geste final : 50 positions successives des 6 moteurs |

**Conséquence clé ✅** (vérifié dans `modeling_smolvla.py` : `sample_actions(..., noise=None)`) : un
autre bruit $\varepsilon$ donne un autre geste ; et le bruit peut être **imposé**. On peut donc tirer $K$
gestes différents, et comparer deux observations **avec les mêmes tirages**.

### 4.3 Perception : des pixels aux centimètres

Quatre marqueurs ArUco [10] de positions connues sur le tapis donnent une **homographie** $H$ de l'image
vers la table, recalculée à chaque démarrage (le montage change à chaque séance).

$$
\begin{pmatrix} x \\ y \\ 1 \end{pmatrix} \sim H \begin{pmatrix} u \\ v \\ 1 \end{pmatrix},
\qquad H \in \mathbb{R}^{3 \times 3}
$$

| Élément | En français |
|---|---|
| $(u, v)$ | position d'un point dans l'image, en pixels |
| $(x, y)$ | la même position sur la table, en cm |
| $H$ | la « règle de conversion » image → table, calculée à partir des 4 marqueurs |
| $\sim$ | égal à un facteur près (on divise par la 3ᵉ coordonnée à la fin) |

La conformité d'une pièce de forme $c$ se juge par deux mesures (défauts définis par le professeur) :

$$
\text{conforme}(i) \iff \big|\,S_i - \bar S_c\,\big| \le \delta_S \;\;\wedge\;\; d_{\text{teinte}}(h_i, \bar h_c) \le \delta_h
$$

| Élément | En français |
|---|---|
| $S_i$ | surface de la pièce $i$ en cm² (pixels convertis par $H$) |
| $\bar S_c$, $\delta_S$ | surface normale d'une pièce de forme $c$ et marge tolérée, **mesurées** sur nos 390 épisodes |
| $h_i$, $\bar h_c$ | teinte mesurée et teinte attendue (hexagone jaune, étoile verte, triangle rouge, cercle orange) |
| $d_{\text{teinte}}$, $\delta_h$ | écart de couleur sur le cercle des teintes, et écart toléré |
| $\wedge$ | « et » : la pièce est conforme si **les deux** tests passent |

### 4.4 La carte de saisie $g$ : rétro-ingénierie du bras par les données

Pour chaque démonstration $j$ : la position de la pièce $p_j$ (première image) et la posture du bras au
moment où la pince se ferme, $q^{\text{saisie}}_j$. On ajuste :

$$
\hat g = \arg\min_{g \in \mathcal{G}} \sum_{j=1}^{M} \big\lVert\, g(p_j) - q^{\text{saisie}}_j \big\rVert^2
\qquad\text{avec}\qquad g_{\text{base}}(p) = \operatorname{atan2}(y - y_0,\; x - x_0) + b
$$

| Élément | En français |
|---|---|
| $M$ | nombre de démonstrations utilisées (jusqu'à 390) |
| $g(p)$ | la posture que le bras prend **d'habitude** pour saisir une pièce posée en $p$ |
| $\arg\min \sum \lVert \cdot \rVert^2$ | on choisit la carte qui se trompe le moins sur nos exemples (moindres carrés) |
| $\mathcal{G}$ | la famille de cartes autorisées : une forme physique + une petite correction |
| $\operatorname{atan2}(\cdot)$ | l'angle vers la pièce vu depuis le pied du bras $(x_0, y_0)$ : la rotation de la base suit la géométrie |
| $b$ | décalage de calibration de la base |

Pas de modèle 3D du bras ni de bibliothèque de cinématique (`placo` n'existe pas sous Windows) : c'est
le bras **lui-même**, à travers nos démonstrations, qui nous apprend sa géométrie. La précision requise
est faible : $g$ doit seulement **séparer** des pièces distantes de quelques cm.

### 4.5 Sélection parmi $K$ propositions (inspirée de V-GPS et ITPS)

$$
A_k = \pi_\theta(o_t, \varepsilon_k), \quad k = 1, \dots, K
$$

$$
s^{\text{cible}}_k = -\,\big\lVert W \big(q_H(A_k) - \hat g(p^\star)\big) \big\rVert
\;+\; \lambda \min_{p_j \ne p^\star} \big\lVert W \big(q_H(A_k) - \hat g(p_j)\big) \big\rVert
$$

| Élément | En français |
|---|---|
| $A_k$ | la $k$-ième proposition de geste (même image, tirage différent) |
| $q_H(A_k)$ | où se trouve le bras **à la fin** de ce paquet de 50 pas |
| $\hat g(p^\star)$ | où il **devrait** aller pour saisir la cible |
| $W$ | poids : on regarde surtout la base, l'épaule et le coude, pas la pince |
| 1ᵉʳ terme | **pénalité** : plus le geste finit loin de la cible, plus le score baisse |
| 2ᵉ terme | **bonus** : plus il finit loin des **autres** pièces, mieux c'est ($\lambda$ règle l'importance) |

### 4.6 Contraste contrefactuel « pas là » (inspiré de TAG, sans entraînement)

On efface la cible de l'image (pixels remplacés par la photo de la table vide prise en début de séance),
puis on rejoue **les mêmes tirages** :

$$
\tilde A_k = \pi_\theta(\tilde o_t, \varepsilon_k), \qquad
\Delta_k = q_H(A_k) - q_H(\tilde A_k)
$$

$$
s_k = s^{\text{cible}}_k + \beta \,\Big\langle \Delta_k ,\; \frac{\hat g(p^\star) - q_t}{\lVert \hat g(p^\star) - q_t \rVert} \Big\rangle,
\qquad A_t = A_{k^\star}, \;\; k^\star = \arg\max_k s_k
$$

| Élément | En français |
|---|---|
| $\tilde A_k$ | le geste que le bras ferait **si la cible n'était pas là** (même tirage) |
| $\Delta_k$ | **l'effet de la cible** : de combien la présence de la cible a déplacé le geste |
| $\frac{\hat g(p^\star) - q_t}{\lVert \cdot \rVert}$ | la direction « d'ici vers la cible » (longueur 1) |
| $\langle \cdot , \cdot \rangle$ | produit scalaire : grand si l'effet de la cible pousse **vers** la cible |
| $\beta$ | importance donnée à ce contraste |
| $k^\star$ | la proposition gagnante, exécutée par le bras |

**Pourquoi ça peut marcher sans entraînement ⚠ :** dans nos démonstrations, la zone d'alimentation
devient vide à la fin de chaque épisode ; la politique a donc déjà vu des scènes « sans pièce ». TAG
apprend ce contraste ; nous faisons l'hypothèse qu'il existe déjà, faiblement, dans la politique.

### 4.7 Variante : guidage du champ de vitesse (à essayer ensuite)

Au lieu de comparer des gestes finis, on mélange les deux « flèches » à chaque pas, comme le
*classifier-free guidance* [6] :

$$
\hat v = v_\theta(\cdot \mid o_t) + w \,\big( v_\theta(\cdot \mid o_t) - v_\theta(\cdot \mid \tilde o_t) \big)
$$

| Élément | En français |
|---|---|
| $v_\theta(\cdot \mid o_t)$ | la direction proposée en voyant la scène réelle |
| $v_\theta(\cdot \mid \tilde o_t)$ | la direction proposée **sans** la cible |
| la différence | « ce que la cible attire » |
| $w$ | on **exagère** cette attraction ($w = 0$ : modèle normal) |

Demande de modifier la boucle d'intégration de SmolVLA dans LeRobot ; risque de sortir de la zone où le
modèle est fiable si $w$ est trop grand (observé par ITPS [3]).

### 4.8 Algorithme

```
Entrées : politique gelée π, observation o, positions P, cible p*, K, β, λ
1. õ ← effacer(o, p*)                         # table vide de la séance
2. tirer ε₁ … ε_K ~ N(0, I)
3. [A₁…A_K, Ã₁…Ã_K] ← π([o…o, õ…õ], [ε₁…ε_K, ε₁…ε_K])   # un seul lot de 2K
4. pour k = 1…K : s_k ← score (§4.5 + §4.6)
5. exécuter A_{argmax s_k} ; au paquet suivant, recommencer en 1
6. si la pince est fermée sur une pièce : couper π, rejouer le trajet vers poubelle / case d'échange
```

### 4.9 Dépose

Une fois la pince fermée sur la pièce (le moteur de la pince s'arrête avant la fermeture complète), un
trajet enregistré une fois au leader est **rejoué** vers la poubelle ou la case $k$ de la zone d'échange.
Dépose répétable, coordonnées exactes pour le P-Robo, aucune donnée supplémentaire.

---

## 5. Coût de calcul (✅ mesuré, RTX 4060 portable 8 Go, `scripts/bench_smolvla.py`)

| Taille du lot $B$ | Usage | Temps mesuré |
|---:|---|---:|
| 1 | politique seule | 828 ms |
| 2 | contraste sur 1 tirage | 908 ms |
| 8 | $K = 8$ (§4.5) | ~1 090 ms |
| 16 | $K = 8$ + contraste (§4.6) | 1 446 ms |

Ajustement linéaire par moindres carrés sur ces 4 points :

$$
T(B) \approx 800 \text{ ms} + 40 \text{ ms} \times B
$$

| Élément | En français |
|---|---|
| 800 ms | la partie **fixe** : lire les images et la consigne |
| 40 ms par geste | ce que coûte **chaque proposition en plus** : la carte graphique les calcule en parallèle |

Un paquet couvre $H / 30 = 1{,}67$ s de mouvement. Pour $B = 16$, $T \approx 1{,}44$ s $< 1{,}67$ s : avec
RTC [9] (calcul du paquet suivant pendant l'exécution), le bras n'attend pas. Mémoire maximale : 1,6 Go.
Mesure faite avec des images aléatoires : elle porte sur la **vitesse**, pas sur la qualité.

---

## 6. Protocole expérimental

### 6.1 Hypothèses

| # | Hypothèse | Test | Bras en mouvement ? |
|---|---|---|---|
| H1 | v1 saisit une pièce seule (≥ 7/10 par forme) | E1 | oui |
| H2 | Avec des pièces **différentes**, la consigne seule désigne la bonne | E2 | oui |
| **H3** | **Face à deux pièces, les $K$ tirages sont multimodaux** (certains vers chaque pièce) | E3 | **non** |
| H4 | La sélection (§4.5) augmente le taux de bonne pièce | E4 vs E2 | oui |
| H5 | Le contraste (§4.6) apporte un gain en plus de H4 | E5 vs E4 | oui |
| H6 | 3-Monkeys est au moins aussi bon que le masquage | E6 vs E5 | oui |

**H3 est l'hypothèse centrale** : si la politique « moyenne » au lieu de choisir, la sélection n'a rien
de bon à choisir. Elle se teste **sans faire bouger le bras** (on calcule les propositions et on regarde
où elles finissent).

### 6.2 Mesures

Pour chaque essai : **bonne pièce saisie** ($r$), **mauvaise pièce** ($m$), **raté** ($e$), comptés
séparément.

$$
\hat\rho = \frac{r}{n}, \qquad
\text{IC}_{95\%} = \frac{\hat\rho + \frac{z^2}{2n} \pm z\sqrt{\frac{\hat\rho(1-\hat\rho)}{n} + \frac{z^2}{4n^2}}}{1 + \frac{z^2}{n}},
\quad z = 1{,}96
$$

| Élément | En français |
|---|---|
| $\hat\rho$ | taux de réussite observé ($r$ réussites sur $n$ essais) |
| $\text{IC}_{95\%}$ | **intervalle de Wilson** [11] : la plage où se trouve probablement le vrai taux |
| $z = 1{,}96$ | valeur pour une confiance de 95 % |
| pourquoi Wilson | avec 10 essais, « 10/10 » ne veut pas dire 100 % : Wilson donne 72–100 % |

**Indice de multimodalité (E3).** Pour une scène à deux pièces $p_1, p_2$ :

$$
\mu = \min\big(f_1, f_2\big), \qquad f_i = \frac{1}{K}\,\#\Big\{k : \big\lVert q_H(A_k) - \hat g(p_i)\big\rVert < \big\lVert q_H(A_k) - \hat g(p_{3-i})\big\rVert\Big\}
$$

| Élément | En français |
|---|---|
| $f_i$ | la part des $K$ propositions qui vont plutôt vers la pièce $i$ |
| $\mu$ | la plus petite des deux parts : 0 = il va toujours vers la même, 0,5 = il partage parfaitement |
| critère | H3 acceptée si $\mu \ge 1/K$ dans la plupart des scènes (au moins une proposition vers chaque pièce) |

### 6.3 Plan

Mêmes positions tirées pour toutes les méthodes ; 10 essais par condition ; ordre des méthodes
alterné pour éviter l'effet d'usure ou de lumière. Détail de la séance du 19 octobre :
[seance-2026-10-19.md](seance-2026-10-19.md).

---

## 7. Menaces à la validité

| Type | Menace | Parade |
|---|---|---|
| Interne | Montage des caméras différent entre les données (✅ constaté : le cercle filmé autrement) | Résultats **par forme** ; ArUco ; v2 sur plusieurs montages |
| Interne | Lumière qui change entre méthodes | Ordre alterné, même séance |
| Interne | Effacement imparfait (ombres, pièces collées) | Contour précis, table vide de la séance |
| Construction | « Réussite » mal définie | Bonne / mauvaise pièce / raté séparés |
| Externe | Positions jamais vues (✅ nos pièces sont sur 9 points) | Positions tirées incluant coins et bords |
| Statistique | 10 essais = intervalles larges | Wilson ; ne conclure qu'aux écarts nets |

## 8. Limites

- **Pièces superposées :** l'effacement de la pièce du dessous est mal défini ; on prend celle du dessus.
- **Si H3 est rejetée**, 3-Monkeys n'a rien à sélectionner : repli sur le masquage, puis réentraînement
  sur des scènes à plusieurs pièces (v2).
- $\hat g$ est moins sûre dans les zones peu couvertes par nos démonstrations.

## 9. Travaux futurs

1. Réentraînement unique (v2) : plusieurs montages, formes mélangées, marqueurs en place, pièces
   partout, augmentation géométrique plus forte. 3-Monkeys s'applique ensuite tel quel.
2. Remplacer le score géométrique par une petite fonction de valeur apprise (comme V-GPS [2]).
3. Guidage du champ de vitesse (§4.7).

## 10. Références

1. M. Shukor, R. Cadene et al., *SmolVLA: A Vision-Language-Action Model for Affordable and Efficient
   Robotics*, 2025. [arXiv:2506.01844](https://arxiv.org/abs/2506.01844)
2. M. Nakamoto, O. Mees, A. Kumar, S. Levine, *Steering Your Generalists: Improving Robotic Foundation
   Models via Value Guidance* (V-GPS), CoRL 2024. [arXiv:2410.13816](https://arxiv.org/abs/2410.13816) ·
   [PMLR](https://proceedings.mlr.press/v270/nakamoto25a.html)
3. Y. Wang et al., *Inference-Time Policy Steering through Human Interactions* (ITPS), ICRA 2025.
   [arXiv:2411.16627](https://arxiv.org/abs/2411.16627)
4. J. Zhou et al., *TAG: Target-Agnostic Guidance for Stable Object-Centric Inference in
   Vision-Language-Action Models*, 2026. [arXiv:2603.24584](https://arxiv.org/abs/2603.24584)
5. Y. Lipman et al., *Flow Matching for Generative Modeling*, ICLR 2023.
   [arXiv:2210.02747](https://arxiv.org/abs/2210.02747)
6. J. Ho, T. Salimans, *Classifier-Free Diffusion Guidance*, 2022.
   [arXiv:2207.12598](https://arxiv.org/abs/2207.12598)
7. S. Song, S. Kodagoda, M. Carmichael, K. Thiyagarajan, *Overcoming Visual Clutter in Vision Language
   Action Models via Concept-Gated Visual Distillation*, 2026.
   [arXiv:2603.10340](https://arxiv.org/abs/2603.10340)
8. *FM-Steer: Enhance Generalist Policies with Value-Guided Cascaded Denoising*, CVPR 2026 (venue à
   confirmer). [chatpaper](https://chatpaper.com/paper/293668)
9. K. Black, M. Y. Galliker, S. Levine, *Real-Time Execution of Action Chunking Flow Policies* (RTC),
   NeurIPS 2025. [arXiv:2506.07339](https://arxiv.org/abs/2506.07339)
10. S. Garrido-Jurado et al., *Automatic generation and detection of highly reliable fiducial markers
    under occlusion* (ArUco), Pattern Recognition 47(6), 2014.
11. E. B. Wilson, *Probable Inference, the Law of Succession, and Statistical Inference*, JASA 22, 1927.
12. Physical Intelligence, *π0.5: a Vision-Language-Action Model with Open-World Generalization*, CoRL
    2025. [arXiv:2504.16054](https://arxiv.org/abs/2504.16054) — écarté (trop gros pour 8 Go).
13. T. Zhao et al., *Learning Fine-Grained Bimanual Manipulation with Low-Cost Hardware* (ACT), 2023.
    [arXiv:2304.13705](https://arxiv.org/abs/2304.13705) — base de comparaison.
14. S. Ross, G. Gordon, D. Bagnell, *A Reduction of Imitation Learning and Structured Prediction to
    No-Regret Online Learning* (DAgger), AISTATS 2011. [arXiv:1011.0686](https://arxiv.org/abs/1011.0686)
