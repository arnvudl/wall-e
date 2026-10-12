# 3-Monkeys : désigner l'objet à saisir à une politique vision-langage-action gelée, sans réentraînement

**Arnaud, Tim** — Pôle IA, projet « Intégration Robotique & IA », HELMo (Liège). Encadrement : G. Baltus.
Document de travail, 12 octobre 2026.

---

### Résumé

Les politiques vision-langage-action (VLA) affinées par imitation apprennent à reproduire un geste à
partir d'images, de l'état du robot et d'une consigne en langage naturel. Lorsque les démonstrations ne
contiennent qu'un seul objet, la politique ne reçoit, au moment de l'exécution, aucune information lui
permettant de savoir *lequel* de plusieurs objets saisir ; le problème devient insoluble dès que deux
objets sont visuellement indiscernables. Nous formalisons ce problème de *désignation de cible* et
montrons que, sans canal supplémentaire, le taux de réussite d'une politique est borné par $1/n$ pour
$n$ objets également probables comme cibles. Nous proposons **3-Monkeys**, une méthode d'orientation
*au moment de l'inférence* qui ne modifie aucun paramètre de la politique. Elle répartit la tâche entre
trois agents — une perception qui localise et contrôle les pièces, un orchestrateur qui choisit la
cible, et la politique qui ne fait que proposer des gestes — et transmet la cible par deux mécanismes :
(i) la *sélection* parmi $K$ propositions tirées grâce au caractère stochastique du *flow matching*,
notées par un score géométrique fondé sur une carte position → posture de saisie apprise sur les
démonstrations du robot lui-même ; (ii) un *contraste contrefactuel* qui compare chaque proposition à
celle obtenue lorsque la cible est effacée de l'image. Sur une carte graphique grand public de 8 Go, le
coût mesuré est $T(B) \approx 800 + 40\,B$ ms pour un lot de $B$ propositions, compatible avec une
exécution en temps réel. Nous décrivons le protocole qui permettra de valider l'hypothèse centrale de la
méthode : la multimodalité des propositions face à plusieurs objets.

*Le nom 3-Monkeys est provisoire : il ne sera conservé que si les expériences de la section 7
confirment l'hypothèse de multimodalité.*

---

## 1. Introduction

**Contexte.** Notre cellule de conditionnement associe un bras à bas coût SO-101 à un bras industriel
Stäubli. Le SO-101 prend une pièce posée dans une zone d'alimentation de $3 \times 3$ cases et la dépose
soit dans une zone d'échange, où le Stäubli la reprend, soit dans une poubelle lorsqu'elle est non
conforme. Une pièce est non conforme si elle est plus grande, plus petite, ou d'une autre couleur que
prévu pour sa forme. Conformément à l'énoncé du projet, le geste de saisie est appris par *imitation* :
un opérateur déplace un bras « meneur » et le bras de travail le copie, ce qui produit des démonstrations
sur lesquelles une politique est entraînée.

**Le problème.** Nous avons affiné la politique SmolVLA [1] sur 315 démonstrations ne comportant *qu'une
seule pièce*. Face à une seule pièce, la politique sait la trouver : elle la voit. Face à plusieurs
pièces, en revanche, rien dans ce qu'elle reçoit ne lui indique laquelle est voulue. La consigne
(« *pick the green star* ») ne lève pas l'ambiguïté lorsque deux étoiles vertes sont présentes, l'une
conforme et l'autre trop grande : les deux répondent à la même description. Le module de vision, lui,
sait parfaitement laquelle est défectueuse et où elle se trouve, mais la politique ne comprend ni les
coordonnées, ni les relations spatiales (« à gauche », « la plus grande »), qu'elle n'a jamais
rencontrées à l'entraînement.

**L'image des trois singes.** Nous décrivons le système comme trois agents qui ne possèdent chacun
qu'une seule compétence. La *perception* voit toutes les pièces mais ignore la mission et ne peut pas
agir. L'*orchestrateur* connaît la mission et décide, mais ne voit pas les images et ne peut pas agir. La
*politique* agit, mais regarde la scène sans savoir ce qu'elle doit y chercher. La difficulté tient
entièrement au canal entre l'orchestrateur et la politique : il transporte une consigne, pas une
désignation.

| Agent | Voit la scène | Connaît la mission et décide | Agit |
|---|:---:|:---:|:---:|
| Perception (caméras, YOLO, OpenCV) | oui | non | non |
| Orchestrateur (opérateur en essai, programme ensuite) | non | oui | non |
| Politique (SmolVLA, paramètres gelés) | oui, sans savoir quoi y chercher | non | oui |

*Tableau 1 — Les trois agents et leur unique compétence.*

**Approche.** La solution la plus directe consisterait à réentraîner la politique sur des scènes à
plusieurs objets, en lui fournissant explicitement la cible. Elle exige de nouvelles démonstrations et
un nouvel entraînement payant. Une autre solution, adoptée par d'autres équipes et proche de [7],
consiste à effacer de l'image tous les objets non désirés. Nous proposons une troisième voie : *laisser
la politique inchangée et choisir parmi ce qu'elle sait déjà faire*. Une politique fondée sur le *flow
matching* produit un geste différent pour chaque tirage aléatoire ; face à deux pièces, ses propositions
devraient se répartir entre les deux. Il suffit alors d'en tirer plusieurs, de reconnaître celle qui se
dirige vers la cible, et de l'exécuter.

**Contributions.**
1. Une formulation du problème de désignation de cible pour une politique gelée, et une borne montrant
   qu'il est insoluble sans canal supplémentaire (section 3).
2. **3-Monkeys**, qui combine une sélection parmi $K$ propositions, notées par une carte position →
   posture apprise sur les démonstrations du robot, et un contraste contrefactuel sans entraînement
   (section 5).
3. Une analyse du nombre de propositions nécessaires et une mesure du coût de calcul sur du matériel
   grand public (section 6).
4. Un protocole expérimental fondé sur six expériences, dont une réalisable sans mouvement du robot
   (section 7).

---

## 2. Cadre expérimental

**Matériel.** Le bras SO-101 possède six moteurs (base, épaule, coude, deux axes de poignet, pince). La
scène est filmée par trois caméras de $640 \times 480$ pixels à 30 images par seconde : une vue globale
au-dessus de la table et deux vues latérales. Le matériel est démonté et remonté à chaque séance ; les
caméras ne reviennent donc jamais exactement à la même position.

**Données.** Nous avons enregistré 390 démonstrations réparties sur quatre formes (hexagone jaune, étoile
verte, triangle rouge, cercle orange), chacune avec une seule pièce. Un épisode sur dix de chaque forme
est réservé au test final (38 épisodes) ; la bibliothèque LeRobot [12] réserve en outre 10 % des 352
épisodes restants pour la validation, soit 315 épisodes d'apprentissage et 100 551 images au total.
L'analyse des premières images montre que les pièces ont été posées sur neuf positions très resserrées,
une par case, et que les trois premières formes et le cercle ont été filmés avec des montages de caméras
différents. Ces deux constats limitent la généralisation spatiale de la politique ; nous y revenons en
section 8.

**Politique.** SmolVLA [1] compte environ 450 millions de paramètres. Un modèle vision-langage compact
encode les trois images, la consigne et l'état du robot ; un « expert d'action » produit un paquet de
$H = 50$ actions (1,67 s de mouvement) par *flow matching* [5]. Nous avons gelé le modèle vision-langage
et entraîné l'expert (environ 100 millions de paramètres) pendant 7 100 étapes par lots de 64. La perte
de validation décroît de 0,271 à un minimum de 0,209, puis plafonne entre 0,21 et 0,23 sans remonter
nettement, ce qui n'indique pas de sur-apprentissage marqué. L'entraînement a duré environ 2 h 25 sur
une carte H100 louée.

---

## 3. Formulation du problème

**Notations.** À l'instant $t$, l'observation $o_t$ regroupe les trois images, l'état
$q_t \in \mathbb{R}^6$ (angles des moteurs) et la consigne $\ell$. La politique $\pi_\theta$, de
paramètres $\theta$ *gelés*, produit un paquet $A \in \mathbb{R}^{H \times 6}$, c'est-à-dire la suite des
50 postures que le bras doit atteindre. La table porte $n$ pièces de positions
$\mathcal{P} = \{p_1, \dots, p_n\} \subset \mathbb{R}^2$, exprimées en centimètres dans le repère de la
table. L'orchestrateur choisit une cible $p^\star \in \mathcal{P}$. L'ensemble des notations est
récapitulé en annexe B.

**Définition 1 (désignation de cible).** On cherche une règle de décision $\mathcal{D}$ qui, sans
modifier $\theta$, produit à chaque instant un paquet

$$
A_t = \mathcal{D}\big(\pi_\theta,\; o_t,\; \mathcal{P},\; p^\star\big) \tag{1}
$$

tel que la séquence des paquets exécutés conduise à la saisie de la pièce située en $p^\star$.

La règle triviale $\mathcal{D} = \pi_\theta(o_t)$ ignore $p^\star$. La proposition suivante montre
qu'elle ne peut pas faire mieux que le hasard.

**Proposition 1 (borne sans canal de désignation).** Soit $G \in \{1, \dots, n\}$ l'indice de la pièce
saisie par la politique et $J$ l'indice de la cible. Si la politique ne reçoit pas $J$, alors $G$ et $J$
sont indépendants sachant $o_t$, et

$$
\Pr(G = J \mid o_t) \;=\; \sum_{i=1}^{n} \Pr(G = i \mid o_t)\,\Pr(J = i \mid o_t) \;\le\; \max_i \Pr(J = i \mid o_t). \tag{2}
$$

En particulier, si toutes les pièces ont la même probabilité d'être la cible, le taux de réussite est au
plus $1/n$.

*Démonstration.* La politique calcule $G$ à partir de $o_t$ seulement ; la cible $J$ n'intervient pas
dans ce calcul. Les deux variables sont donc indépendantes conditionnellement à $o_t$, d'où l'égalité. La
somme est une moyenne des $\Pr(J = i \mid o_t)$ pondérée par des poids positifs de somme au plus 1 ; elle
est donc inférieure à leur maximum. $\square$

*Interprétation.* Si l'on ne transmet pas d'une manière ou d'une autre la cible à la politique, celle-ci
« tire à pile ou face » entre les pièces, aussi performante soit-elle. Le problème ne se résout pas par
un meilleur modèle, mais par un meilleur *canal*. 3-Monkeys construit ce canal sans toucher à la
politique : il ne lui transmet pas la cible, il agit sur le choix parmi ses propositions.

---

## 4. Travaux connexes

**Orienter une politique gelée au moment de l'inférence (ITPS).** Wang *et al.* [3] étudient comment un
humain peut corriger l'intention d'une politique générative pré-entraînée sans la réentraîner.
L'utilisateur fournit un point cible, un tracé ou une correction physique ; ces indications servent à
biaiser le processus d'échantillonnage de la politique pour qu'il produise des trajectoires proches de
l'intention, par exemple en minimisant la distance moyenne entre les états de la trajectoire et le point
désigné. Les auteurs montrent qu'une intervention naïve fait sortir la politique de sa distribution
d'entraînement et provoque des échecs, et que l'échantillonnage stochastique offre le meilleur
compromis entre respect de l'intention et stabilité. *Dans notre cas*, le point cible ne vient pas d'un
humain mais de la perception : c'est $p^\star$. Nous reprenons l'idée de mesurer l'accord entre une
trajectoire proposée et un point, mais la distance est calculée dans l'espace des postures du bras,
grâce à la carte $\hat g$ de la section 5.5, car nous ne disposons pas de la position de la pince en
coordonnées cartésiennes.

**Re-classer des actions candidates (V-GPS, FM-Steer).** Nakamoto *et al.* [2] améliorent des politiques
généralistes en tirant plusieurs actions candidates et en exécutant celle qu'une fonction de valeur,
apprise par apprentissage par renforcement hors ligne, juge la meilleure. La politique n'est ni modifiée
ni même inspectée ; la seule condition est qu'elle soit stochastique. FM-Steer [8] applique la même
logique aux politiques à *flow matching*, la famille de SmolVLA. *Dans notre cas*, nous reprenons le
principe « proposer $K$, garder le meilleur », mais le critère n'est pas une valeur générale de
réussite : c'est la *cohérence avec la cible* $p^\star$. Il ne s'apprend pas par renforcement : il se
calcule directement à partir des positions données par la perception.

**Contrefactuels et guidage (CFG, TAG).** Le *classifier-free guidance* [6] combine, dans un modèle
génératif, une prédiction conditionnée et une prédiction non conditionnée, et amplifie leur différence
pour renforcer l'effet de la condition. Zhou *et al.* [4] transposent cette idée aux VLA avec TAG : ils
construisent, pour chaque démonstration, une version où l'objet cible est effacé de la vidéo (détection,
segmentation puis effacement automatiques), entraînent la politique à prédire à partir des deux
observations, et utilisent au moment de l'inférence la différence entre la prédiction normale et la
prédiction « sans cible » comme guidage résiduel. Cette différence isole l'influence de l'objet visé et
réduit les saisies de l'objet voisin. *Dans notre cas*, nous reprenons le contraste mais *sans
entraînement* : nous effaçons la cible au moment de l'exécution, nous observons où la politique irait
sans elle, et nous favorisons les propositions qui s'en écartent dans la direction de la cible. Comme nos
caméras restent fixes pendant une séance, l'effacement se réduit à recopier les pixels d'une photo de la
table vide.

**Supprimer les distracteurs.** Song *et al.* [7] effacent de l'image les objets qui ne sont pas visés,
par inpainting, avant de la donner à la politique ; le taux de réussite en scène encombrée passe de
43,0 % à 77,5 %. C'est l'approche dite de masquage. Elle a l'avantage de remettre la politique dans ses
conditions d'entraînement, mais modifie l'entrée sur les trois vues et ne traite pas les objets
superposés. Elle constitue notre méthode de référence.

**Exécution en temps réel.** Black *et al.* [9] calculent le paquet suivant pendant l'exécution du
paquet courant, ce qui supprime les pauses aux frontières entre paquets. Cette technique absorbe le
surcoût de calcul de notre méthode (section 6.2).

**Positionnement.** À notre connaissance, aucun de ces travaux ne combine une notation des propositions
fondée sur une carte posture–position apprise sur les démonstrations du robot lui-même et un contraste
contrefactuel appliqué sans entraînement, sur un bras à bas coût. Cette affirmation devra être confirmée
par une recherche bibliographique plus large.

| Travail | Mécanisme | Composant appris | Réentraîne la politique | Emprunt de 3-Monkeys |
|---|---|---|:---:|---|
| ITPS [3] | biais de l'échantillonnage vers un point | aucun | non | accord trajectoire–point |
| V-GPS [2] | re-classement de $K$ candidats | fonction de valeur | non | proposer $K$, garder le meilleur |
| FM-Steer [8] | idem, politiques à *flow matching* | vérificateur | non | même famille de politique |
| CFG [6] | différence conditionné / non conditionné | aucun | — | forme du guidage (éq. 13) |
| TAG [4] | contraste avec la cible effacée | la politique | oui | contraste, sans entraînement |
| Masquage [7] | effacement des distracteurs | aucun | non | méthode de référence |
| RTC [9] | calcul pendant l'exécution | aucun | non | absorbe le surcoût |

*Tableau 2 — Positionnement de 3-Monkeys par rapport aux travaux connexes.*

---

## 5. La méthode 3-Monkeys

### 5.1 Vue d'ensemble

La figure 1 résume le flux complet d'une décision. La perception transforme les images en une liste de
pièces localisées et contrôlées (section 5.2). L'orchestrateur choisit la cible $p^\star$
(section 5.3). La politique, inchangée, produit $K$ propositions sur l'observation réelle et $K$
propositions sur une observation où la cible a été effacée, avec les mêmes tirages aléatoires
(section 5.4). Chaque proposition reçoit un score qui mesure si elle se dirige vers la cible
(section 5.6) et si la présence de la cible l'y attire (section 5.7). La meilleure est exécutée, puis tout
recommence au paquet suivant. Lorsque la pince s'est refermée sur une pièce, un trajet enregistré prend
le relais pour la dépose (section 5.8).

![Figure 1](figures/3-monkeys-flux.svg)

*Figure 1 — Flux d'une décision de 3-Monkeys. Les blocs grisés sont les trois agents ; les numéros
renvoient aux équations.*

La règle de décision complète, que les sections suivantes construisent pas à pas, s'écrit :

$$
k^\star = \arg\max_{k \in \{1,\dots,K\}}
\Big[\, -\big\lVert W\big(q_H(A_k) - \hat g(p^\star)\big)\big\rVert
\;+\; \lambda \min_{p_j \ne p^\star} \big\lVert W\big(q_H(A_k) - \hat g(p_j)\big)\big\rVert
\;+\; \beta\, \big\langle \Delta_k,\, u^\star \big\rangle \,\Big],
\qquad A_t = A_{k^\star}. \tag{3}
$$

Elle se lit ainsi : parmi $K$ gestes que la politique propose d'elle-même, on exécute celui qui finit le
plus près de la posture de saisie de la cible (premier terme), le plus loin de celle des autres pièces
(deuxième terme), et dont la direction est le plus clairement due à la présence de la cible (troisième
terme). Les sections 5.2 à 5.8 définissent chaque élément, dans l'ordre où il est calculé.

### 5.2 Perception : des pixels aux centimètres

Quatre marqueurs fiduciaires ArUco [10], collés aux coins du tapis à des positions mesurées, sont
détectés dans l'image globale à chaque démarrage. Ils déterminent une homographie
$\Phi \in \mathbb{R}^{3 \times 3}$ qui convertit un point de l'image $(u, v)$ en un point de la table
$(x, y)$ :

$$
\begin{pmatrix} x \\ y \\ 1 \end{pmatrix} \sim \Phi \begin{pmatrix} u \\ v \\ 1 \end{pmatrix}, \tag{4}
$$

où $\sim$ signifie « égal à un facteur près » : on divise par la troisième coordonnée. Comme les
marqueurs sont solidaires du tapis, cette conversion reste juste lorsque la caméra a été déplacée entre
deux séances. Un détecteur YOLO localise chaque pièce et reconnaît sa forme $c$ ; son centre, converti
par (4), donne $p_i$.

La conformité se décide par deux mesures, qui correspondent exactement aux défauts définis par
l'encadrant :

$$
\text{conforme}(i) \iff \big| S_i - \bar S_c \big| \le \delta_S \;\;\text{et}\;\; d_h\big(h_i, \bar h_c\big) \le \delta_h . \tag{5}
$$

$S_i$ est la surface de la pièce en cm², obtenue en convertissant son contour par (4) ; $\bar S_c$ est la
surface habituelle d'une pièce de forme $c$ et $\delta_S$ l'écart toléré, tous deux mesurés sur nos 390
démonstrations. $h_i$ est la teinte mesurée, $\bar h_c$ la teinte attendue et $d_h$ l'écart angulaire
sur le cercle des teintes. Une pièce trop grande ou trop petite échoue au premier test, une pièce d'une
autre couleur au second.

### 5.3 Choix de la cible

L'orchestrateur applique la mission : traiter d'abord les pièces non conformes (vers la poubelle), puis
les pièces conformes (vers la zone d'échange), en commençant par la pièce la plus accessible, mesurée par
la distance au pied du bras $b_0$ :

$$
p^\star = \arg\min_{p_i \in \mathcal{P}_{\text{prio}}} \lVert p_i - b_0 \rVert,
\qquad
\mathcal{P}_{\text{prio}} =
\begin{cases}
\{ p_i : \lnot\,\text{conforme}(i) \} & \text{s'il en existe,} \\
\mathcal{P} & \text{sinon.}
\end{cases} \tag{6}
$$

La consigne est écrite à partir d'un gabarit fixe (« *Pick the defective star and place it in the
trash* ») : elle n'est jamais rédigée librement, ce qui évite toute formulation que la politique
n'aurait pas vue. Pendant les essais, ce rôle est tenu par un opérateur humain.

### 5.4 Propositions de la politique

SmolVLA construit un paquet en partant d'un bruit gaussien qu'il transforme progressivement, en suivant
un champ de vitesse appris $v_\theta$, en $N = 10$ pas d'Euler :

$$
A^{(0)} = \varepsilon \sim \mathcal{N}(0, I), \qquad
A^{(i+1)} = A^{(i)} + \tfrac{1}{N}\, v_\theta\big(A^{(i)}, \tau_i \,\big|\, o_t\big), \qquad
A = A^{(N)} =: \pi_\theta(o_t, \varepsilon). \tag{7}
$$

Le geste final dépend donc du tirage $\varepsilon$. Nous avons vérifié dans l'implémentation de LeRobot
0.6.1 que ce tirage est refait à chaque appel et qu'il peut être imposé. Nous exploitons ces deux
propriétés en tirant $K$ bruits et en les utilisant deux fois :

$$
A_k = \pi_\theta(o_t, \varepsilon_k), \qquad \tilde A_k = \pi_\theta(\tilde o_t, \varepsilon_k), \qquad k = 1, \dots, K, \tag{8}
$$

où $\tilde o_t$ est l'observation dans laquelle la cible a été effacée :

$$
\tilde o_t = \mathcal{E}(o_t, p^\star), \qquad
\mathcal{E}(o, p^\star)[u, v] =
\begin{cases}
I_{\text{vide}}[u, v] & \text{si } (u, v) \in \Omega(p^\star), \\
o[u, v] & \text{sinon,}
\end{cases} \tag{9}
$$

avec $\Omega(p^\star)$ l'ensemble des pixels de la cible dans chaque vue et $I_{\text{vide}}$ une photo de
la table sans pièce, prise au début de la séance. Utiliser *les mêmes* tirages pour $o_t$ et $\tilde o_t$
est essentiel : la seule différence entre $A_k$ et $\tilde A_k$ est alors la présence de la cible. Les
$2K$ calculs sont regroupés en un seul lot, ce qui est déterminant pour le coût (section 6.2).

### 5.5 Carte de saisie apprise sur les démonstrations

Pour juger si une proposition se dirige vers la cible, il faut savoir quelle posture le bras adopte pour
saisir une pièce posée en $p$. Plutôt que d'utiliser un modèle géométrique du bras, nous l'apprenons sur
nos propres démonstrations. Pour chaque épisode $j$, on relève la position de la pièce $p_j$ (première
image) et la posture $q^{\text{s}}_j$ à l'instant où la pince se ferme, puis on ajuste

$$
\hat g = \arg\min_{g \in \mathcal{G}} \sum_{j=1}^{M} \big\lVert g(p_j) - q^{\text{s}}_j \big\rVert^2,
\qquad
g_{\text{base}}(p) = \operatorname{atan2}\big(y - y_0,\; x - x_0\big) + b . \tag{10}
$$

La famille $\mathcal{G}$ impose une forme physique : l'angle de la base est l'angle sous lequel le pied
du bras $(x_0, y_0)$ voit la pièce, à un décalage $b$ près, tandis que l'épaule et le coude dépendent
surtout de la distance. Une petite régression corrige le reste. Cette carte est une *rétro-ingénierie du
bras par les données* : c'est le bras, à travers les démonstrations, qui nous enseigne sa géométrie. Elle
n'a pas besoin d'être précise au millimètre, seulement de séparer des pièces distantes de quelques
centimètres.

### 5.6 Score de ciblage

Notons $q_H(A)$ la posture atteinte à la fin du paquet $A$. Le score de ciblage compare cette posture à
celle qu'il faudrait pour saisir la cible, et à celles des autres pièces :

$$
s^{\text{c}}_k = -\big\lVert W\big(q_H(A_k) - \hat g(p^\star)\big)\big\rVert
+ \lambda \min_{p_j \ne p^\star} \big\lVert W\big(q_H(A_k) - \hat g(p_j)\big)\big\rVert . \tag{11}
$$

La matrice diagonale $W$ donne du poids à la base, à l'épaule et au coude, qui déterminent l'endroit
visé, et peu au poignet et à la pince. Le premier terme pénalise les gestes qui finissent loin de la
cible ; le second, pondéré par $\lambda$, récompense ceux qui s'éloignent des autres pièces, ce qui
tranche entre deux propositions également proches de la cible.

### 5.7 Contraste contrefactuel

Le score (11) évalue *où* va un geste, pas *pourquoi*. Le contraste ajoute cette information. Pour un
même tirage $\varepsilon_k$, la différence entre le geste produit avec et sans la cible mesure
l'influence de la cible sur la décision de la politique :

$$
\Delta_k = q_H(A_k) - q_H(\tilde A_k), \qquad
u^\star = \frac{\hat g(p^\star) - q_t}{\lVert \hat g(p^\star) - q_t \rVert}, \qquad
s_k = s^{\text{c}}_k + \beta\, \langle \Delta_k, u^\star \rangle . \tag{12}
$$

$u^\star$ est la direction, dans l'espace des postures, qui mène de la posture actuelle à celle de
saisie de la cible. Le produit scalaire est grand lorsque la présence de la cible déplace le geste dans
cette direction : la politique va *là parce que la cible y est*, et non par hasard ou attirée par une
autre pièce. Inversement, un geste qui part au même endroit avec ou sans la cible ($\Delta_k \approx 0$)
n'apporte aucune preuve d'avoir « vu » la cible. Le paramètre $\beta$ règle l'importance de ce critère.

Ce contraste repose sur une hypothèse que TAG [4] n'a pas besoin de faire, puisqu'il entraîne la
politique sur des observations effacées : nous supposons que $\pi_\theta$ réagit de manière sensée à
une scène dont la cible a disparu. Elle est plausible chez nous, car la zone d'alimentation devient vide
à la fin de chaque démonstration ; la politique a donc déjà vu des scènes sans pièce.

**Variante : guidage du champ de vitesse.** Plutôt que de comparer des gestes achevés, on peut combiner
les deux champs de vitesse à chaque pas de (7), à la manière du *classifier-free guidance* [6] :

$$
\hat v = v_\theta(\cdot \mid o_t) + w\, \big( v_\theta(\cdot \mid o_t) - v_\theta(\cdot \mid \tilde o_t) \big). \tag{13}
$$

Pour $w = 0$, on retrouve la politique d'origine ; pour $w > 0$, on amplifie l'attraction de la cible.
Cette variante agit plus tôt que la sélection, mais un $w$ trop grand peut faire sortir la politique de
sa distribution, comme l'observent Wang *et al.* [3]. Elle demande de modifier la boucle d'intégration
de SmolVLA et sera évaluée après la sélection.

### 5.8 Décision, exécution et dépose

La proposition retenue est

$$
k^\star = \arg\max_k s_k, \qquad A_t = A_{k^\star}, \tag{14}
$$

ce qui, en développant (11) et (12), redonne la règle complète (3). Le paquet est exécuté et la
procédure recommence sur la nouvelle observation (commande à horizon glissant). Lorsque le bras approche
de la cible, la scène et l'état du robot favorisent naturellement la cible : nous attendons que les
propositions s'y concentrent d'elles-mêmes au fil des paquets.

La saisie est détectée sur le moteur de la pince : lorsque la fermeture commandée dépasse un seuil mais
que la position mesurée reste en deçà de la fermeture complète, un objet est tenu :

$$
\text{saisie} \iff q^{\text{pince}}_{\text{cmd}} < \kappa \;\;\text{et}\;\; q^{\text{pince}}_{\text{mes}} - q^{\text{pince}}_{\text{fermée}} > \eta . \tag{15}
$$

La politique est alors interrompue et un trajet enregistré une fois au bras meneur est rejoué vers la
poubelle ou vers une case de la zone d'échange. La dépose est répétable, et la case est connue
exactement, ce que le Stäubli exige.

### 5.9 Algorithme

**Algorithme 1 — Une décision de 3-Monkeys.**

> **Entrées :** politique gelée $\pi_\theta$, observation $o_t$, image de table vide
> $I_{\text{vide}}$, carte $\hat g$, paramètres $K, \lambda, \beta, W$.
> **Sortie :** paquet d'actions $A_t$.
>
> 1. $\mathcal{P}$, conformité ← perception($o_t$) — éq. (4), (5)
> 2. $p^\star$ ← choix de la cible — éq. (6)
> 3. $\tilde o_t \leftarrow \mathcal{E}(o_t, p^\star)$ — éq. (9)
> 4. tirer $\varepsilon_1, \dots, \varepsilon_K \sim \mathcal{N}(0, I)$
> 5. calculer en **un seul lot** $A_k = \pi_\theta(o_t, \varepsilon_k)$ et
>    $\tilde A_k = \pi_\theta(\tilde o_t, \varepsilon_k)$ pour $k = 1, \dots, K$ — éq. (8)
> 6. pour chaque $k$ : $s_k \leftarrow s^{\text{c}}_k + \beta \langle \Delta_k, u^\star \rangle$ — éq. (11), (12)
> 7. renvoyer $A_{\arg\max_k s_k}$ — éq. (14)
>
> Au paquet suivant, recommencer en 1. Si (15) est vérifiée, interrompre la politique et rejouer la
> dépose.

---

## 6. Analyse

### 6.1 Combien de propositions ?

Soit $f^\star$ la probabilité qu'une proposition prise au hasard se dirige vers la cible. Si les $K$
tirages sont indépendants, la probabilité qu'au moins l'un d'eux le fasse est

$$
\Pr(\text{au moins une proposition vers la cible}) = 1 - (1 - f^\star)^K . \tag{16}
$$

Avec deux pièces et une politique qui hésite de façon équilibrée ($f^\star = 0{,}5$), $K = 8$ donne
99,6 %. Si la politique préfère nettement l'autre pièce ($f^\star = 0{,}2$), $K = 8$ donne encore 83 % et
$K = 16$ donne 97 %. La sélection ne peut en revanche rien si $f^\star = 0$, c'est-à-dire si la politique
ne propose jamais la cible : c'est pourquoi l'hypothèse de multimodalité (section 7) est centrale.
Lorsque le score est parfait, le taux de réussite de 3-Monkeys est donc approximativement (16) multiplié
par le taux de réussite de la saisie elle-même, à comparer à la borne $1/n$ de la proposition 1.

### 6.2 Coût de calcul

Nous avons mesuré le temps d'un appel à la politique pour plusieurs tailles de lot $B$ sur une carte
RTX 4060 portable de 8 Go (tableau 3). Un ajustement par moindres carrés donne

$$
T(B) \approx 800~\text{ms} + 40~\text{ms} \times B . \tag{17}
$$

La partie fixe (environ 800 ms) correspond au traitement des images et de la consigne ; chaque
proposition supplémentaire ne coûte qu'environ 40 ms, car la carte les calcule en parallèle. La
configuration complète ($K = 8$ avec contraste, soit $B = 16$) prend 1,45 s, en deçà des 1,67 s que dure
un paquet. Avec l'exécution asynchrone de [9], le bras n'a donc pas à attendre. La mémoire graphique
maximale est de 1,6 Go. Sur processeur, un seul appel prend environ 47 s, ce qui exclut ce mode.

| $B$ | Usage | Temps mesuré |
|---:|---|---:|
| 1 | politique seule | 828 ms |
| 2 | contraste sur un tirage | 908 ms |
| 8 | sélection, $K = 8$ | 1 090 ms |
| 16 | sélection et contraste, $K = 8$ | 1 446 ms |

*Tableau 3 — Temps d'un appel à SmolVLA selon la taille du lot (RTX 4060 portable, 8 Go). Mesures
réalisées avec des images aléatoires : elles portent sur la vitesse, pas sur la qualité des gestes.*

---

## 7. Protocole expérimental

**Hypothèse 1 (multimodalité).** Face à deux pièces, les $K$ propositions de la politique se répartissent
entre elles plutôt que de converger vers un geste intermédiaire.

Cette hypothèse conditionne toute la méthode. Elle se teste *sans mouvement du bras* : on calcule les
propositions sur des scènes réelles et on regarde où elles finissent. Pour une scène à deux pièces, on
définit la part $f_i$ des propositions qui finissent plus près de $\hat g(p_i)$ que de l'autre pièce, et
l'indice

$$
\mu = \min(f_1, f_2) \in \big[0, \tfrac{1}{2}\big]. \tag{18}
$$

$\mu = 0$ signifie que la politique va toujours vers la même pièce ; $\mu = 1/2$ qu'elle partage
parfaitement. L'hypothèse est retenue si $\mu \ge 1/K$ dans la grande majorité des scènes.

**Expériences.** Le tableau 4 décrit les six expériences. Chaque essai est classé en saisie de la bonne
pièce, saisie d'une autre pièce, ou échec ; distinguer les deux derniers cas est indispensable pour
savoir si la méthode corrige le choix de la cible ou seulement le geste. Les mêmes positions, tirées au
sort et comprenant des bords et des coins, sont utilisées pour toutes les méthodes, dans un ordre
alterné.

| | Condition | Question |
|---|---|---|
| E1 | une pièce seule | la politique saisit-elle une pièce (au moins 7 sur 10 par forme) ? |
| E2 | pièces de formes différentes, consigne seule | la consigne suffit-elle quand les pièces se distinguent ? |
| E3 | deux pièces, bras immobile | l'hypothèse 1 est-elle vérifiée (indice $\mu$) ? |
| E4 | E2 avec sélection, éq. (11) | la sélection augmente-t-elle le taux de bonne pièce ? |
| E5 | E4 avec contraste, éq. (12) | le contraste apporte-t-il un gain supplémentaire ? |
| E6 | mêmes scènes, masquage [7] | 3-Monkeys fait-il au moins aussi bien que la référence ? |

*Tableau 4 — Expériences prévues. E3 ne fait pas bouger le robot.*

**Incertitude.** Avec dix essais par condition, un taux observé $\hat\rho = r/n$ est très incertain.
Nous rapportons l'intervalle de Wilson [11] à 95 % :

$$
\frac{\hat\rho + \frac{z^2}{2n} \pm z \sqrt{\frac{\hat\rho (1 - \hat\rho)}{n} + \frac{z^2}{4 n^2}}}{1 + \frac{z^2}{n}},
\qquad z = 1{,}96, \tag{19}
$$

qui reste informatif aux extrêmes : un résultat de 10 sur 10 correspond à un taux réel compris entre 72 et
100 %, et non à une certitude. Nous ne concluons qu'aux écarts qui dépassent ces intervalles.

---

## 8. Discussion et limites

**Couverture des données.** Les pièces des démonstrations occupent neuf positions resserrées. La
politique comme la carte $\hat g$ sont donc moins sûres entre les cases et dans les coins ; la forme
physique imposée à $\hat g$ limite ce défaut pour la carte, pas pour la politique.

**Montage des caméras.** Le cercle a été filmé avec un montage différent des trois autres formes, et le
montage change à chaque séance. Les résultats seront rapportés par forme, et un réentraînement unique
sur plusieurs montages est prévu ; 3-Monkeys s'appliquera tel quel au modèle obtenu.

**Objets superposés.** L'effacement d'un objet partiellement caché est mal défini ; nous saisissons alors
l'objet du dessus. Ce cas reste ouvert.

**Si l'hypothèse 1 est rejetée.** La sélection n'a alors rien à choisir. Le guidage (13) peut créer une
préférence que la politique n'exprime pas spontanément ; à défaut, le masquage, puis un réentraînement
sur des scènes à plusieurs objets, restent possibles.

---

## 9. Conclusion

Une politique entraînée sur des scènes à un seul objet ne peut pas, par construction, choisir entre
plusieurs objets : sa réussite est bornée par le hasard. 3-Monkeys rétablit ce choix sans réentraîner la
politique, en confiant la décision à la perception et à l'orchestrateur et en n'utilisant la politique
que pour proposer des gestes. Les propositions sont notées par leur cohérence avec la cible, mesurée
grâce à une carte apprise sur les démonstrations du robot, et par l'influence que la cible exerce sur
elles. La méthode tient dans le budget de calcul d'une carte grand public. Sa validité repose sur une
hypothèse de multimodalité que nous testerons en priorité, sans faire bouger le robot.

---

## Annexe A. Le problème raconté simplement : le défi des trois singes

Trois singes trient des étoiles dans une usine. Le premier, au plafond, voit toute la table mais ignore
la mission et n'a pas de bras. Le deuxième, le chef, connaît la mission (« jeter les étoiles ratées »)
mais se trouve dans une autre pièce. Le troisième est le seul à pouvoir attraper les pièces ; il a été
dressé avec une seule étoile sur la table et ne comprend qu'une phrase, « prends l'étoile verte ». Le
jour où deux étoiles vertes presque identiques sont sur la table, il hésite. Comment le chef peut-il
obtenir la bonne étoile sans redresser le singe ni lui apprendre de nouveaux mots ?

On peut cacher l'autre étoile : c'est le masquage. On peut laisser le singe esquisser plusieurs gestes et
approuver celui qui part vers la bonne : c'est la sélection (11). On peut cacher la *bonne* étoile,
regarder où il partirait sans elle, et lui dire « pas là » : c'est le contraste (12). Aucune de ces
solutions ne rend le singe plus intelligent ; toutes consistent à choisir parmi ce qu'il sait déjà faire.
La version complète du défi, destinée au grand public, se trouve dans [defi-3-singes.md](defi-3-singes.md).

## Annexe B. Notations

| Symbole | Signification |
|---|---|
| $o_t$, $\tilde o_t$ | observation réelle ; observation où la cible est effacée |
| $q_t \in \mathbb{R}^6$ | angles des six moteurs à l'instant $t$ |
| $\pi_\theta$ | politique SmolVLA, paramètres $\theta$ gelés |
| $A$, $H = 50$ | paquet d'actions ; nombre de pas par paquet (1,67 s) |
| $q_H(A)$ | posture atteinte à la fin du paquet $A$ |
| $\varepsilon_k$ | $k$-ième tirage aléatoire, utilisé pour $o_t$ et pour $\tilde o_t$ |
| $\mathcal{P}$, $p^\star$ | positions des pièces sur la table (cm) ; position de la cible |
| $\Phi$ | homographie image → table, éq. (4) |
| $S_i$, $h_i$ | surface (cm²) et teinte mesurées de la pièce $i$ |
| $\hat g(p)$ | posture de saisie attendue pour une pièce en $p$, éq. (10) |
| $W$, $\lambda$, $\beta$, $w$ | poids des articulations ; poids de l'éloignement, du contraste, du guidage |
| $\Delta_k$, $u^\star$ | effet de la cible sur le geste $k$ ; direction vers la cible |
| $K$, $B$ | nombre de propositions ; taille du lot de calcul ($B = 2K$ avec contraste) |

---

## Références

1. M. Shukor, R. Cadene *et al.* SmolVLA: A Vision-Language-Action Model for Affordable and Efficient
   Robotics. [arXiv:2506.01844](https://arxiv.org/abs/2506.01844), 2025.
2. M. Nakamoto, O. Mees, A. Kumar, S. Levine. Steering Your Generalists: Improving Robotic Foundation
   Models via Value Guidance. *Conference on Robot Learning (CoRL)*, 2024.
   [arXiv:2410.13816](https://arxiv.org/abs/2410.13816).
3. Y. Wang *et al.* Inference-Time Policy Steering through Human Interactions. *IEEE International
   Conference on Robotics and Automation (ICRA)*, 2025. [arXiv:2411.16627](https://arxiv.org/abs/2411.16627).
4. J. Zhou, Z. Zhan, R. Zhai, Q. Lyu, H. Liu, K. Wang, L. Lin, G. Wang. TAG: Target-Agnostic Guidance for
   Stable Object-Centric Inference in Vision-Language-Action Models.
   [arXiv:2603.24584](https://arxiv.org/abs/2603.24584), 2026.
5. Y. Lipman, R. T. Q. Chen, H. Ben-Hamu, M. Nickel, M. Le. Flow Matching for Generative Modeling.
   *International Conference on Learning Representations (ICLR)*, 2023.
   [arXiv:2210.02747](https://arxiv.org/abs/2210.02747).
6. J. Ho, T. Salimans. Classifier-Free Diffusion Guidance.
   [arXiv:2207.12598](https://arxiv.org/abs/2207.12598), 2022.
7. S. Song, S. Kodagoda, M. Carmichael, K. Thiyagarajan. Overcoming Visual Clutter in Vision Language
   Action Models via Concept-Gated Visual Distillation. [arXiv:2603.10340](https://arxiv.org/abs/2603.10340), 2026.
8. FM-Steer: Enhance Generalist Policies with Value-Guided Cascaded Denoising. *CVPR*, 2026 (référence
   à confirmer).
9. K. Black, M. Y. Galliker, S. Levine. Real-Time Execution of Action Chunking Flow Policies. *NeurIPS*,
   2025. [arXiv:2506.07339](https://arxiv.org/abs/2506.07339).
10. S. Garrido-Jurado, R. Muñoz-Salinas, F. J. Madrid-Cuevas, M. J. Marín-Jiménez. Automatic generation
    and detection of highly reliable fiducial markers under occlusion. *Pattern Recognition*,
    47(6):2280–2292, 2014.
11. E. B. Wilson. Probable Inference, the Law of Succession, and Statistical Inference. *Journal of the
    American Statistical Association*, 22(158):209–212, 1927.
12. R. Cadene *et al.* LeRobot: State-of-the-art Machine Learning for Real-World Robotics in PyTorch.
    <https://github.com/huggingface/lerobot>, 2024.
