# 3-Monkeys : faire communiquer une intelligence perceptive et une politique motrice gelée

**Arnaud, Tim**, Pôle IA, projet « Intégration Robotique & IA », HELMo (Liège). Encadrement : G. Baltus.
Document de travail, 13 octobre 2026.

---

### Résumé

Notre cellule de tri associe deux intelligences qui ne parlent pas la même langue. La première,
*perceptive* (YOLO et OpenCV), sait quelles pièces sont sur la table, où elles se trouvent et
lesquelles sont défectueuses. La seconde, *motrice* (la politique vision-langage-action SmolVLA, affinée
par imitation sur des démonstrations ne comportant qu'une seule pièce), sait saisir une pièce mais n'a
aucun moyen de savoir laquelle est voulue. Nous formalisons ce problème de *désignation de cible* et
rappelons que, sans canal de communication, la réussite est bornée par 1/n pour n pièces. Nous proposons
**3-Monkeys**, une interface qui transmet la décision de la perception à la politique **sans modifier
ses paramètres**, par quatre canaux complémentaires : ce que la politique voit (masquage sélectif), le
choix parmi ses propositions (sélection par la progression vers la cible, regroupement par
destination), un contraste avec la cible effacée, et un contrôle externe qui vérifie, corrige ou refuse.
Le cœur géométrique de l'interface est un **traducteur de coordonnées** qui associe une position sur la
table à la posture de saisie du bras, appris sur nos propres démonstrations, sans modèle cinématique ni
capteur de profondeur. Validé hors ligne sur des positions jamais vues, il prédit la rotation de la base
à 1,7° près sur un jeu homogène, alors que deux positions voisines diffèrent de 7,9°. Le coût de calcul
mesuré, T(B) ≈ 800 + 40·B ms pour un lot de B propositions sur une carte de 8 Go, est compatible avec une
exécution en temps réel. L'hypothèse centrale, la multimodalité des propositions face à plusieurs pièces,
sera testée en priorité, sans faire bouger le robot. Un premier essai hors ligne suggérant que la
politique propose toujours la même destination, la v2 donnera directement la cible à la politique : le
traducteur la convertit en une posture que la politique sait lire, et elle apprend à s'en servir.

*Le nom 3-Monkeys est provisoire : il ne sera conservé que si les expériences de la section 7 confirment
l'hypothèse de multimodalité.*

---

## 1. Introduction

**Contexte.** Notre cellule de conditionnement associe un bras à bas coût SO-101 à un bras industriel
Stäubli. Le SO-101 prend une pièce posée dans une zone d'alimentation et la dépose soit dans une zone
d'échange, où le Stäubli la reprend, soit dans une poubelle lorsqu'elle est non conforme. Une pièce est
non conforme si elle est plus grande, plus petite, ou d'une autre couleur que prévu pour sa forme.
Conformément à l'énoncé du projet, le geste de saisie est appris par *imitation* : un opérateur déplace
un bras « meneur » et le bras de travail le copie, ce qui produit des démonstrations sur lesquelles une
politique est entraînée.

**Le problème : deux intelligences qui ne se comprennent pas.** La question posée est simple : *comment
le bras va-t-il chercher la pièce choisie par le système, lorsque plusieurs pièces sont présentes ?*
Elle recouvre un problème de communication entre deux intelligences de nature différente :

| | Intelligence perceptive | Intelligence motrice |
|---|---|---|
| Composants | caméras, YOLO, OpenCV | SmolVLA, bras SO-101 |
| Ce qu'elle sait | quelles pièces, où (en cm), lesquelles sont défectueuses | saisir une pièce et la déplacer |
| Ce qu'elle ne sait pas | faire bouger le bras | laquelle des pièces est voulue |
| Sa « langue » | coordonnées, classes, mesures | images, angles des moteurs, phrases apprises |

*Tableau 1. Les deux intelligences du système.*

Nous avons affiné la politique SmolVLA [1] sur 315 démonstrations ne comportant *qu'une seule pièce*.
Face à une seule pièce, la politique sait la trouver : elle la voit. Face à plusieurs pièces, rien dans
ce qu'elle reçoit ne lui indique laquelle est voulue, puisqu'elle n'a jamais eu à choisir. Le cas
extrême est celui de pièces identiques : la consigne (« *pick the green star* ») ne départage pas deux
étoiles vertes, l'une conforme et l'autre trop grande. La politique n'a d'ailleurs pas besoin de
comprendre la notion de conformité : pour elle, il s'agit toujours de saisir une étoile verte. Ce qui
manque, c'est le moyen de lui faire savoir *laquelle*.

**L'image des trois singes.** Nous décrivons le système comme trois agents qui ne possèdent chacun
qu'une seule compétence. La *perception* voit toutes les pièces mais ignore la mission et ne peut pas
agir. L'*orchestrateur* connaît la mission et décide, mais ne voit pas les images et ne peut pas agir. La
*politique* agit, mais regarde la scène sans savoir ce qu'elle doit y chercher. 3-Monkeys est
l'interface entre l'orchestrateur et la politique.

**Deux philosophies.** On peut chercher à *faire comprendre* la cible à la politique (modifier ses
entrées pour qu'elle choisisse d'elle-même), ou à la *faire obéir* (l'utiliser comme générateur de
gestes et orienter ses actions par un contrôle externe). Nous adoptons une position intermédiaire et
explicite : **SmolVLA est un outil de manipulation, pas le cerveau de la cellule**. Il produit toujours
ses gestes à partir de la position de repos, comme pendant l'entraînement, et n'est jamais démarré dans
une situation qu'il n'a pas vue. Avec le modèle actuel (v1), qu'on ne réentraîne pas, l'orchestrateur
peut sélectionner ses propositions, les vérifier, les refuser et, dans des limites strictes, les
corriger : c'est *faire obéir*. Pour la v2, réentraînée de toute façon, nous passons à *faire
comprendre* : la cible est donnée à la politique sous la forme d'une posture qu'elle sait lire
(section 8), et les mécanismes précédents restent comme garde-fous.

**Contributions.** Les mécanismes que nous utilisons existent séparément dans la littérature
(section 4). Notre apport est leur assemblage pour un cas précis et peu étudié :
1. une formulation du problème de désignation de cible comme un **problème de communication** entre une
   perception et une politique gelée, avec une borne en l'absence de canal (section 3) ;
2. un **traducteur de coordonnées** position → posture de saisie, appris sur les démonstrations du robot,
   qui permet de raisonner dans l'espace articulaire sans capteur de profondeur ni modèle cinématique,
   validé hors ligne sur des positions jamais vues (sections 5.5 et 6.3) ;
3. une **sélection fondée sur la progression** vers la cible plutôt que sur la posture finale, avec
   regroupement des propositions par destination et une **règle d'abstention** (sections 5.6 à 5.9) ;
4. une architecture qui **sépare ce que la politique voit et ce qui existe réellement**, avec un contrôle
   de sécurité et un contrôle en boucle fermée par stéréovision (section 5.11) ;
5. une mesure du coût sur une carte grand public de 8 Go et un protocole expérimental (sections 6 et 7) ;
6. le plan de la v2 : **apprendre à la politique à lire la cible**, exprimée par le traducteur comme une
   posture de son propre corps, avec des postures cibles d'entraînement obtenues gratuitement et des
   distracteurs ajoutés aux démonstrations existantes (section 8).

---

## 2. Cadre expérimental

**Matériel.** Le bras SO-101 possède six moteurs (base, épaule, coude, flexion et rotation du poignet,
pince), dont les positions sont exprimées en degrés (la pince de 0 à 100). La scène est filmée par trois
caméras de 640 × 480 pixels à 30 images par seconde : une vue globale au-dessus de la table et deux vues
latérales. Le matériel est démonté et remonté à chaque séance ; les caméras ne reviennent donc jamais
exactement à la même position.

**Données.** Nous avons enregistré 390 démonstrations réparties sur quatre formes (hexagone jaune, étoile
verte, triangle rouge, cercle orange), chacune avec une seule pièce. Un épisode sur dix de chaque forme
est réservé au test final (38 épisodes) ; la bibliothèque LeRobot [12] réserve en outre 10 % des 352
épisodes restants pour la validation, soit 315 épisodes d'apprentissage et 100 551 images au total.
Chaque image enregistre, pour la pince, la position *commandée* par le bras meneur et la position
*mesurée* du moteur ; leur écart signale de façon nette l'instant où la pince se referme sur une pièce
(section 5.13). Deux constats limitent la généralisation : les pièces ont été posées sur neuf positions
resserrées, une par case, et le cercle a été filmé avec un montage de caméras différent des trois autres
formes (section 9).

**Politique.** SmolVLA [1] compte environ 450 millions de paramètres. Un modèle vision-langage compact
encode les trois images, la consigne et l'état du robot ; un « expert d'action » produit un paquet de
H = 50 actions (1,67 s de mouvement) par *flow matching* [5]. Nous avons gelé le modèle vision-langage
et entraîné l'expert (environ 100 millions de paramètres) pendant 7 100 étapes par lots de 64. La perte
de validation décroît de 0,271 à un minimum de 0,209, puis plafonne entre 0,21 et 0,23 sans remonter
nettement. L'entraînement a duré environ 2 h 25 sur une carte H100 louée.

---

## 3. Formulation du problème

**Notations.** À l'instant t, l'observation o<sub>t</sub> regroupe les trois images, l'état
q<sub>t</sub> ∈ ℝ<sup>6</sup> (angles des moteurs) et la consigne ℓ. La politique π<sub>θ</sub>, de
paramètres θ *gelés*, produit un paquet A ∈ ℝ<sup>H×6</sup>, c'est-à-dire la suite des 50 postures que
le bras doit atteindre ; on note q<sub>h</sub>(A) la h-ième. La table porte n pièces de positions
𝒫 = {p<sub>1</sub>, …, p<sub>n</sub>}, exprimées en centimètres dans le repère de la table. La perception
fournit 𝒫 et la conformité de chaque pièce ; l'orchestrateur choisit une cible p\* ∈ 𝒫. L'ensemble des
notations est récapitulé en annexe B.

**Définition 1 (désignation de cible).** On cherche une règle de décision 𝒟 qui, sans modifier θ,
produit à chaque instant un paquet

$$
A_t = \mathcal{D}\big(\pi_\theta,\; o_t,\; \mathcal{P},\; p^\star\big) \tag{1}
$$

tel que la séquence des paquets exécutés conduise à la saisie de la pièce située en p\*, sans heurter les
autres. 𝒟 est l'*interface* entre la perception et la politique.

La règle triviale 𝒟 = π<sub>θ</sub>(o<sub>t</sub>) ignore p\*. La proposition suivante, élémentaire,
montre qu'elle ne peut pas faire mieux que le hasard.

**Proposition 1 (borne sans canal de désignation).** Soit G ∈ {1, …, n} l'indice de la pièce saisie par
la politique et J l'indice de la cible. Si la politique ne reçoit pas J, alors G et J sont indépendants
sachant o<sub>t</sub>, et

$$
\Pr(G = J \mid o_t) \;=\; \sum_{i=1}^{n} \Pr(G = i \mid o_t)\,\Pr(J = i \mid o_t) \;\le\; \max_i \Pr(J = i \mid o_t). \tag{2}
$$

En particulier, si toutes les pièces ont la même probabilité d'être la cible, le taux de réussite est au
plus 1/n.

*Démonstration.* La politique calcule G à partir de o<sub>t</sub> seulement ; la cible J n'intervient
pas dans ce calcul. Les deux variables sont donc indépendantes conditionnellement à o<sub>t</sub>, d'où
l'égalité. La somme est une moyenne des Pr(J = i | o<sub>t</sub>) pondérée par des poids positifs de
somme au plus 1 ; elle est donc inférieure à leur maximum. ∎

*Interprétation.* Si l'on ne transmet pas d'une manière ou d'une autre la cible à la politique, celle-ci
« tire à pile ou face » entre les pièces, aussi performante soit-elle. Le problème ne se résout pas par
un meilleur modèle, mais par un meilleur *canal*. 3-Monkeys construit ce canal sans toucher à la
politique : il agit sur ce qu'elle voit, sur le choix parmi ses propositions, et sur le contrôle de ce
qui est finalement exécuté.

---

## 4. Travaux connexes

Nous regroupons les travaux proches en cinq familles. Pour chacune, nous décrivons le mécanisme, puis ce
qu'il devient dans notre cas.

### 4.1 Orienter une politique gelée vers un point

**ITPS.** Wang *et al.* [3] étudient comment un humain peut corriger l'intention d'une politique
générative pré-entraînée sans la réentraîner. L'utilisateur fournit un point cible, un tracé ou une
correction physique ; ces indications servent à biaiser l'échantillonnage pour qu'il produise des
trajectoires proches de l'intention, par exemple en minimisant la distance moyenne entre les états de la
trajectoire et le point désigné. Les auteurs montrent qu'une intervention naïve fait sortir la politique
de sa distribution d'entraînement et provoque des échecs, et que l'échantillonnage stochastique offre le
meilleur compromis entre respect de l'intention et stabilité.

**OmniGuide.** Song *et al.* [13] généralisent cette idée à des politiques VLA à *flow matching*
(π0.5, GR00T) : à chaque pas de génération, un champ de guidage attire la trajectoire vers des points 3D
d'intérêt (un objet localisé par un modèle vision-langage, une trajectoire de main humaine) ou la
repousse des obstacles. Sans réentraînement, le taux de réussite en conditions réelles passe de 24,2 % à
92,4 % sur neuf tâches, pour un temps de calcul environ doublé.

*Dans notre cas.* C'est la famille la plus proche de 3-Monkeys : la cible est un point fourni par la
perception. Mais ITPS et OmniGuide raisonnent dans l'espace cartésien de la pince, ce qui suppose de
connaître sa position 3D (capteur de profondeur, modèle cinématique du bras). Nous n'avons ni l'un ni
l'autre : la bibliothèque de cinématique utilisée par LeRobot n'existe pas sous Windows, et nos caméras
sont de simples webcams. Nous transposons donc le point cible dans l'**espace articulaire**, grâce au
traducteur appris sur nos propres démonstrations (section 5.5).

### 4.2 Proposer plusieurs gestes et garder le meilleur

**V-GPS.** Nakamoto *et al.* [2] améliorent des politiques généralistes en tirant plusieurs actions
candidates et en exécutant celle qu'une fonction de valeur, apprise par apprentissage par renforcement
hors ligne, juge la meilleure. La politique n'est ni modifiée ni même inspectée ; la seule condition est
qu'elle soit stochastique. **TACO** [14] suit le même schéma avec un vérificateur qui favorise les
paquets d'actions ressemblant à des comportements réussis, et **Guided Action Flow** [15] guide
l'échantillonnage d'une politique VLA gelée d'environ 0,45 milliard de paramètres par le gradient d'un
petit critique appris (60,0 % → 82,5 % de réussite sur six tâches réelles). FM-Steer [8] applique la
sélection guidée par valeur aux politiques à *flow matching*.

**Une limite connue.** Les auteurs de DynaGuide [16] soulignent que les méthodes « proposer puis
choisir » demandent de nombreux appels à la politique et peinent à produire un comportement que la
politique propose rarement d'elle-même. Cette remarque vise exactement notre hypothèse centrale.

*Dans notre cas.* Nous reprenons le principe « proposer K, garder le meilleur ». Le critère n'est pas une
valeur générale de réussite apprise sur des essais, mais la *progression vers l'instance désignée*, qui
se calcule à partir des positions données par la perception. La limite relevée par DynaGuide est traitée
de trois façons : l'expérience E3 mesure si la politique propose la cible assez souvent, la section 6.1
quantifie le nombre de propositions nécessaire, et la règle d'abstention (section 5.9) empêche d'exécuter
un geste lorsque aucune proposition n'est crédible.

### 4.3 Contraster avec un objet effacé

**CFG.** Le *classifier-free guidance* [6] combine, dans un modèle génératif, une prédiction conditionnée
et une prédiction non conditionnée, et amplifie leur différence pour renforcer l'effet de la condition.

**PCD.** Wu *et al.* [17] transposent ce principe aux politiques robotiques sans aucun entraînement :
Policy Contrastive Decoding compare la distribution d'actions obtenue sur l'image originale et celle
obtenue sur une image où les objets sont masqués, afin de détourner la politique des indices visuels
parasites appris pendant le pré-entraînement. La méthode fonctionne en boîte noire sur OpenVLA, Octo et
π0, et améliore π0 de 108 % en conditions réelles.

**TAG.** Zhou *et al.* [4] isolent l'influence de l'objet visé par une différence entre la prédiction
normale et la prédiction sur une observation où cet objet est effacé ; contrairement à PCD, ils
entraînent la politique sur des vidéos ainsi modifiées. La méthode réduit les saisies de l'objet voisin.

*Dans notre cas.* Le contraste avec une observation effacée **n'est pas nouveau** : PCD le réalise déjà
sans entraînement. Notre usage diffère par son but et sa cible : nous effaçons **une seule instance,
choisie par la perception**, pour savoir si une proposition progresse vers *elle* plutôt que vers sa
voisine, et le contraste entre comme un terme du score de sélection (section 5.8).

### 4.4 Supprimer les distracteurs

**CGVD.** Song *et al.* [7] séparent dans la consigne l'objet visé des objets distracteurs, puis effacent
ces derniers de l'image par inpainting avant de la donner à la politique ; le taux de réussite en scène
encombrée passe de 43,0 % à 77,5 %. C'est l'approche dite de masquage.

*Dans notre cas.* Ce résultat est trop net pour être ignoré : nous **intégrons le masquage** à 3-Monkeys
(section 5.10). Il a toutefois trois limites qui justifient les autres mécanismes. CGVD distingue la cible
des distracteurs par la consigne, alors que deux étoiles vertes répondent à la même consigne. Effacer une
pièce collée à la cible altère la cible elle-même. Enfin, le masquage réussit *visuellement* mais pas
*physiquement* : les pièces effacées de l'image restent sur la table, et le bras peut les heurter.

### 4.5 Asservissement visuel et exécution en temps réel

**Asservissement visuel.** La commande référencée vision [18] mesure, image après image, l'écart entre
la position de l'outil et la position voulue, et commande le robot pour le réduire. Elle n'exige pas de
modèle cinématique exact lorsque la relation entre mouvements articulaires et mouvements dans l'image
est estimée expérimentalement. *Dans notre cas*, elle fournit le contrôle en boucle fermée de la
section 5.11 : vérifier après chaque paquet que la pince s'est rapprochée de la cible.

**Exécution en temps réel.** Black *et al.* [9] calculent le paquet suivant pendant l'exécution du
paquet courant (RTC), ce qui supprime les pauses aux frontières entre paquets. Cette technique absorbe le
surcoût de calcul de notre méthode (section 6.2).

### 4.6 Positionnement

| Travail | Mécanisme | Composant appris | Politique réentraînée | Repère de la cible | Usage dans 3-Monkeys |
|---|---|---|:---:|---|---|
| ITPS [3] | biais de l'échantillonnage vers un point | aucun | non | cartésien | accord entre trajectoire et point |
| OmniGuide [13] | champ de guidage vers des points 3D | aucun | non | cartésien 3D | point issu de la perception |
| V-GPS [2], TACO [14] | re-classement de K candidats | valeur, vérificateur | non | aucun | proposer K, garder le meilleur |
| Guided Action Flow [15] | gradient d'un critique | critique | non | aucun | même famille de politique |
| PCD [17] | contraste avec objets masqués | aucun | non | aucun | contraste, appliqué à une instance |
| TAG [4] | contraste avec la cible effacée | la politique | oui | aucun | idée de l'effacement de la cible |
| CGVD [7] | effacement des distracteurs | aucun | non | consigne | masquage sélectif intégré |
| Asservissement visuel [18] | réduction d'un écart mesuré dans l'image | relation estimée | sans objet | image | contrôle en boucle fermée |
| RTC [9] | calcul pendant l'exécution | aucun | non | sans objet | absorbe le surcoût |

*Tableau 2. Positionnement de 3-Monkeys.*

Chacun des mécanismes de 3-Monkeys existe déjà. À notre connaissance, aucun travail ne les combine pour
**désigner une instance parmi plusieurs pièces, y compris identiques**, à une politique gelée, **sans
repère cartésien de la pince** (le point cible étant transposé dans l'espace articulaire par un
traducteur appris sur les démonstrations du robot), sur du matériel à bas coût. Cette affirmation reste
à confirmer par une recherche bibliographique plus systématique ; la littérature du domaine évolue chaque
mois.

---

## 5. La méthode 3-Monkeys

### 5.1 Vue d'ensemble : quatre canaux de communication

L'interface transmet la décision de l'orchestrateur à la politique par quatre canaux, du plus léger au
plus intrusif :

| Canal | Ce qu'on modifie | Mécanisme | Section |
|---|---|---|---|
| Ce que la politique **voit** | l'image d'entrée | masquage sélectif des autres pièces | 5.10 |
| Ce qu'on **choisit** | rien dans la politique | sélection par progression, regroupement par destination, contraste | 5.6 à 5.8 |
| Ce qu'on **accepte** | rien dans la politique | abstention, contrôle de sécurité, boucle fermée | 5.9, 5.11 |
| Ce qu'on **corrige** | le paquet exécuté | correction articulaire bornée | 5.12 |

*Tableau 3. Les canaux de communication de 3-Monkeys.*

La figure 1 résume le flux d'une décision. La perception transforme les images en une liste de pièces
localisées et contrôlées (section 5.2). L'orchestrateur choisit la cible (section 5.3). L'observation
est simplifiée par masquage lorsque c'est possible (section 5.10). La politique, inchangée, produit K
propositions sur l'observation et K propositions sur une observation où la cible a été effacée, avec les
mêmes tirages aléatoires (section 5.4). Le traducteur (section 5.5) permet de mesurer la progression de
chaque proposition vers chaque pièce (section 5.6), de les regrouper par destination (section 5.7) et de
mesurer l'influence de la cible (section 5.8). La règle d'abstention décide d'exécuter, de tirer
davantage de propositions ou de ne rien faire (section 5.9). Les contrôles de sécurité et de boucle
fermée vérifient le geste (section 5.11). Lorsque la pince s'est refermée sur une pièce, un trajet
enregistré prend le relais pour la dépose (section 5.13).

![Figure 1](figures/3-monkeys-flux.svg)

*Figure 1. Flux d'une décision de 3-Monkeys. Les blocs grisés sont les trois agents ; les numéros
renvoient aux équations.*

La règle de décision, que les sections suivantes construisent pas à pas, s'écrit :

$$
\begin{aligned}
k^\star = \arg\max_{k \in \mathcal{C}^\star} \Big[\;
& \rho_k(p^\star) \;-\; \lambda \max_{p_j \ne p^\star} \rho_k(p_j) \;+\; \beta\, \Delta_k \;\Big],
\qquad A_t = A_{k^\star} \;\text{ si la confiance suffit (16), sinon abstention.}
\end{aligned} \tag{3}
$$

Elle se lit ainsi : parmi les gestes que la politique propose d'elle-même et qui se dirigent vers la
cible (l'ensemble 𝒞\*), on exécute celui qui progresse le plus vers la cible (ρ<sub>k</sub>(p\*)), le
moins vers les autres pièces, et dont la progression est le plus clairement due à la présence de la
cible (Δ<sub>k</sub>) ; si aucun n'est assez crédible, on n'exécute rien.

### 5.2 Perception : des pixels aux centimètres

Quatre marqueurs fiduciaires ArUco [10], collés aux coins du tapis à des positions mesurées, sont
détectés dans l'image globale à chaque démarrage. Ils déterminent une homographie Φ (matrice 3 × 3) qui
convertit un point de l'image (u, v) en un point de la table (x, y) :

$$
\begin{pmatrix} x \\ y \\ 1 \end{pmatrix} \sim \Phi \begin{pmatrix} u \\ v \\ 1 \end{pmatrix}, \tag{4}
$$

où le signe ∼ signifie « égal à un facteur près » : on divise par la troisième coordonnée. Comme les
marqueurs sont solidaires du tapis, cette conversion reste juste lorsque la caméra a été déplacée entre
deux séances. Un détecteur YOLO localise chaque pièce et reconnaît sa forme c ; son centre, converti par
(4), donne p<sub>i</sub>. Les coordonnées sont continues : deux pièces posées dans la même case du
quadrillage ont des positions distinctes.

La conformité se décide par deux mesures, qui correspondent exactement aux défauts définis par
l'encadrant :

$$
\text{conforme}(i) \iff \big| S_i - \bar S_c \big| \le \delta_S \;\;\text{et}\;\; d_h\big(h_i, \bar h_c\big) \le \delta_h . \tag{5}
$$

S<sub>i</sub> est la surface de la pièce en cm², obtenue en convertissant son contour par (4) ;
S̄<sub>c</sub> est la surface habituelle d'une pièce de forme c et δ<sub>S</sub> l'écart toléré, tous
deux mesurés sur nos démonstrations. h<sub>i</sub> est la teinte mesurée, h̄<sub>c</sub> la teinte
attendue et d<sub>h</sub> l'écart angulaire sur le cercle des teintes.

### 5.3 Choix de la cible

L'orchestrateur applique la mission : traiter d'abord les pièces non conformes (vers la poubelle), puis
les pièces conformes (vers la zone d'échange), en commençant par la pièce la plus accessible, mesurée par
la distance au pied du bras b<sub>0</sub> :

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
un champ de vitesse appris v<sub>θ</sub>, en N = 10 pas d'Euler :

$$
A^{(0)} = \varepsilon \sim \mathcal{N}(0, I), \qquad
A^{(i+1)} = A^{(i)} + \tfrac{1}{N}\, v_\theta\big(A^{(i)}, \tau_i \,\big|\, o_t\big), \qquad
A = A^{(N)} =: \pi_\theta(o_t, \varepsilon). \tag{7}
$$

Le geste final dépend donc du tirage ε. Nous avons vérifié dans l'implémentation de LeRobot 0.6.1 que ce
tirage est refait à chaque appel et qu'il peut être imposé. Nous exploitons ces deux propriétés en
tirant K bruits et en les utilisant deux fois :

$$
A_k = \pi_\theta(o_t, \varepsilon_k), \qquad \tilde A_k = \pi_\theta(\tilde o_t, \varepsilon_k), \qquad k = 1, \dots, K, \tag{8}
$$

où õ<sub>t</sub> est l'observation dans laquelle la cible a été effacée :

$$
\tilde o_t = \mathcal{E}(o_t, p^\star), \qquad
\mathcal{E}(o, p^\star)[u, v] =
\begin{cases}
I_{\text{vide}}[u, v] & \text{si } (u, v) \in \Omega(p^\star), \\
o[u, v] & \text{sinon,}
\end{cases} \tag{9}
$$

avec Ω(p\*) l'ensemble des pixels de la cible dans chaque vue et I<sub>vide</sub> une photo de la table
sans pièce, prise au début de la séance. Utiliser *les mêmes* tirages pour o<sub>t</sub> et
õ<sub>t</sub> est essentiel : la seule différence entre A<sub>k</sub> et Ã<sub>k</sub> est alors la
présence de la cible. Les 2K calculs sont regroupés en un seul lot (section 6.2). La politique part
toujours de la position de repos ou de l'état atteint par ses propres paquets précédents, jamais d'une
posture imposée de l'extérieur.

### 5.5 Traducteur de coordonnées

Pour juger si une proposition se dirige vers une pièce, il faut savoir quelle posture le bras adopte pour
saisir une pièce posée en p. Plutôt que d'utiliser un modèle géométrique du bras, nous apprenons cette
correspondance, le *traducteur* ĝ, sur des paires (position, posture de saisie) :

$$
\hat g = \arg\min_{g \in \mathcal{G}} \sum_{j=1}^{M} \big\lVert W\big(g(p_j) - q^{\text{s}}_j\big) \big\rVert^2 . \tag{10}
$$

Les paires proviennent de deux sources. (i) **Les démonstrations existantes** : la position de la pièce
est mesurée sur la première image, et la posture de saisie q<sup>s</sup><sub>j</sub> est relevée à
l'instant où la pince se ferme sur la pièce, détecté automatiquement (éq. 20). (ii) **Une calibration
complémentaire** : la pince est posée à la main sur 15 à 20 croisements du quadrillage répartis sur toute
la zone, coins compris, **toujours à la même hauteur et avec la même orientation**. Cette contrainte est
nécessaire, car une même position peut être atteinte par plusieurs postures du bras ; sans elle, la
correspondance n'est pas une fonction.

La famille 𝒢 est un polynôme de degré 2 ou 3 en (x, y), choix validé expérimentalement (section 6.3).
La matrice diagonale W donne du poids à la base, à l'épaule et au coude, qui déterminent l'endroit visé ;
la rotation du poignet est exclue (W = 0 sur cet axe), car elle dépend de l'orientation de la pièce et non
de sa position. Le traducteur est une *rétro-ingénierie du bras par les données* : c'est le bras, à
travers les démonstrations, qui nous enseigne sa géométrie. Il remplace le repère cartésien de la pince
dont disposent ITPS et OmniGuide.

### 5.6 Progression vers une pièce

Juger un paquet sur sa seule posture finale le pénalise injustement au début du mouvement : un geste
correct peut encore être loin de sa destination après 1,67 s. Nous mesurons donc la **progression** d'un
paquet vers une pièce p, c'est-à-dire le rapprochement maximal atteint au cours du paquet :

$$
\rho_k(p) = d_W\big(q_t, \hat g(p)\big) - \min_{1 \le h \le H} d_W\big(q_h(A_k), \hat g(p)\big),
\qquad d_W(a, b) = \lVert W(a - b) \rVert . \tag{11}
$$

ρ<sub>k</sub>(p) est positif lorsque le paquet rapproche le bras de la posture de saisie de p, et
d'autant plus grand que le rapprochement est fort. Le score de ciblage compare la progression vers la
cible à la plus forte progression vers une autre pièce :

$$
s^{\text{c}}_k = \rho_k(p^\star) - \lambda \max_{p_j \ne p^\star} \rho_k(p_j). \tag{12}
$$

La distance d<sub>W</sub> est mesurée dans l'espace articulaire, pas sur la table : deux postures proches
en angle sont proches dans l'espace, mais l'inverse n'est pas toujours vrai. C'est suffisant pour
distinguer des pièces distantes de quelques centimètres (section 6.3), pas pour garantir l'absence de
collision, qui relève du contrôle de la section 5.11.

### 5.7 Regroupement par destination

Plutôt que de comparer directement toutes les propositions, on sépare deux questions : *quelle pièce
est visée ?* puis *quel est le meilleur geste vers cette pièce ?* Chaque proposition est attribuée à la
pièce vers laquelle elle progresse le plus, et le choix se fait parmi les propositions attribuées à la
cible :

$$
\delta_k = \arg\max_{p \in \mathcal{P}} \rho_k(p), \qquad
\mathcal{C}^\star = \{\, k : \delta_k = p^\star \text{ et } \rho_k(p^\star) > 0 \,\}. \tag{13}
$$

Cette séparation rend la sélection moins sensible aux imprécisions du traducteur : une erreur de
quelques degrés sur ĝ peut changer le score d'un geste, mais rarement la pièce vers laquelle il se
dirige.

### 5.8 Contraste contrefactuel spécifique à l'instance

Le score (12) évalue *où* va un geste, pas *pourquoi*. Le contraste ajoute cette information, dans
l'esprit de PCD [17]. Pour un même tirage ε<sub>k</sub>, on compare la progression vers la cible avec et
sans la cible dans l'image :

$$
\Delta_k = \rho_k(p^\star) - \tilde\rho_k(p^\star), \tag{14}
$$

où ρ̃<sub>k</sub> est la progression (11) calculée sur Ã<sub>k</sub>. Δ<sub>k</sub> est grand lorsque la
présence de la cible attire le geste vers elle : la politique va *là parce que la cible y est*, et non
par hasard ou attirée par une pièce voisine. Un geste qui progresse autant avec ou sans la cible
(Δ<sub>k</sub> ≈ 0) n'apporte aucune preuve d'avoir « vu » la cible. Nous supposons, comme PCD, que la
politique réagit de manière sensée à une scène modifiée ; c'est plausible, car la zone d'alimentation
devient vide à la fin de chaque démonstration.

**Variante : guidage du champ de vitesse.** Plutôt que de comparer des gestes achevés, on peut combiner
les deux champs de vitesse à chaque pas de (7), à la manière du *classifier-free guidance* [6] :

$$
\hat v = v_\theta(\cdot \mid o_t) + w\, \big( v_\theta(\cdot \mid o_t) - v_\theta(\cdot \mid \tilde o_t) \big). \tag{15}
$$

Pour w = 0, on retrouve la politique d'origine ; pour w > 0, on amplifie l'attraction de la cible. Cette
variante peut créer une préférence que la politique n'exprime pas spontanément (la limite relevée par
DynaGuide [16]), mais un w trop grand peut la faire sortir de sa distribution [3]. Elle demande de
modifier la boucle d'intégration de SmolVLA et sera évaluée après la sélection.

### 5.9 Décider ou s'abstenir

Un arg max choisit toujours une proposition, même si toutes sont mauvaises. En robotique, refuser un
mauvais mouvement compte autant que produire un bon mouvement. Nous ajoutons donc une règle explicite,
fondée sur la part des propositions qui visent la cible et sur la marge du meilleur score :

$$
\kappa = \frac{|\mathcal{C}^\star|}{K}, \qquad
m = s_{(1)} - s_{(2)}, \qquad
\text{décision} =
\begin{cases}
\text{exécuter } A_{k^\star} & \text{si } |\mathcal{C}^\star| \ge 1 \text{ et } m \ge \tau, \\
\text{tirer } 2K \text{ propositions} & \text{si } |\mathcal{C}^\star| \ge 1 \text{ et } m < \tau, \\
\text{s'abstenir} & \text{si } \mathcal{C}^\star = \varnothing \text{ après } K_{\max} \text{ tirages.}
\end{cases} \tag{16}
$$

s<sub>(1)</sub> et s<sub>(2)</sub> sont les deux meilleurs scores de 𝒞\*, τ un seuil de marge et
K<sub>max</sub> le nombre maximal de propositions (par exemple 32). En cas d'abstention, l'orchestrateur
renforce le masquage, passe à une autre pièce, ou demande l'intervention de l'opérateur. Le taux
d'abstention κ mesure aussi la difficulté d'une scène : il permet d'adapter K plutôt que d'utiliser
toujours la même valeur.

### 5.10 Masquage sélectif et variantes

Le masquage [7] remet la politique dans ses conditions d'entraînement. 3-Monkeys l'applique en premier,
de manière **sélective** : on efface les pièces éloignées de la cible et on conserve celles qui en sont
trop proches, dont l'effacement altérerait la cible elle-même :

$$
o^{\text{m}}_t = \mathcal{E}\Big(o_t,\; \{ p_j \in \mathcal{P} : p_j \ne p^\star,\; d(p_j, p^\star) > r \}\Big), \tag{17}
$$

où d est la distance entre les contours des deux pièces et r une marge de quelques millimètres. Toute la
suite de la méthode s'applique en remplaçant o<sub>t</sub> par o<sup>m</sup><sub>t</sub>.

| Situation | Mécanisme | Raison |
|---|---|---|
| Pièces séparées | masquage seul | la politique ne voit plus que la cible |
| Une pièce collée à la cible | masquage des autres, puis sélection et contraste | il reste deux instances visibles |
| Pièces superposées | sélection et contraste, cible = pièce du dessus | l'effacement de la pièce du dessous est mal défini |

*Tableau 4. Rôle de chaque mécanisme selon la scène.*

**Masquage progressif.** Pour les pièces collées, au lieu d'effacer ou de conserver une pièce voisine,
on peut l'atténuer en mélangeant ses pixels avec ceux de la table vide :

$$
o^{\alpha}_t[u, v] = (1 - \alpha)\, o_t[u, v] + \alpha\, I_{\text{vide}}[u, v], \qquad (u, v) \in \Omega(p_j),\; \alpha \in [0, 1]. \tag{18}
$$

Avec α = 0 la pièce reste intacte, avec α = 1 elle disparaît ; une valeur intermédiaire conserve le
contexte visuel tout en réduisant son attrait.

**Cohérence entre plusieurs versions de l'image.** Les propositions peuvent aussi être générées sur
plusieurs variantes de l'observation (scène réelle, cible isolée, cible accentuée) ; une proposition qui
vise la cible dans plusieurs variantes est plus crédible qu'une proposition qui n'apparaît que dans
l'une. Cette cohérence peut servir de critère supplémentaire dans (16).

### 5.11 Sécurité et contrôle en boucle fermée

**Ce que la politique voit et ce qui existe.** Le masquage simplifie l'image donnée à la politique, mais
les pièces effacées restent sur la table. L'orchestrateur conserve donc la **scène réelle** et rejette
toute proposition dont le trajet passe trop près d'une pièce non ciblée. Pour cela, il faut savoir où se
trouve la pince pour une posture donnée : une correspondance inverse f̂ (posture → position sur la
table), apprise sur les mêmes données que ĝ, en donne une estimation, que le contrôle stéréo ci-dessous
remplace par une mesure.

**Contrôle en boucle fermée par stéréovision.** La vue globale ne donne pas la hauteur de la pince ; les
deux caméras latérales, qui la voient sous deux angles, la donnent. Chaque caméra est calibrée une fois
(paramètres internes, avec un damier imprimé), et sa position par rapport au tapis est recalculée à chaque
séance grâce aux marqueurs ArUco qu'elle voit. La position 3D de la pince est alors obtenue par
triangulation. Après chaque paquet exécuté, l'orchestrateur vérifie que la distance entre la pince et la
cible a diminué ; sinon, il rejette la suite du paquet et relance une sélection. La même mesure
surveille la hauteur de la pince pour éviter les collisions. La relation entre petits mouvements
articulaires et déplacement de la pince peut être estimée expérimentalement, sans modèle cinématique,
comme en asservissement visuel [18].

### 5.12 Correction bornée (optionnelle)

Lorsque la meilleure proposition vise la cible mais avec un léger décalage, l'orchestrateur peut la
corriger dans des limites strictes, sans réentraîner la politique :

$$
A'_{k^\star}[h] = A_{k^\star}[h] + \frac{h}{H}\, \operatorname{clip}\big( W(\hat g(p^\star) - q_H(A_{k^\star})),\, -c,\, c \big), \qquad h = 1, \dots, H. \tag{19}
$$

La correction est répartie progressivement le long du paquet et plafonnée à c degrés par articulation,
pour ne pas sortir la politique de ce qu'elle a l'habitude de produire. C'est la philosophie « faire
obéir », utilisée avec parcimonie ; elle n'est évaluée qu'après les mécanismes précédents.

### 5.13 Exécution et dépose

La proposition retenue (3), éventuellement corrigée (19), est exécutée, puis la procédure recommence sur
la nouvelle observation (commande à horizon glissant). La saisie est détectée sur le moteur de la pince :
lorsque la fermeture commandée dépasse un seuil mais que la position mesurée reste en deçà de la
fermeture complète, un objet est tenu :

$$
\text{saisie} \iff q^{\text{pince}}_{\text{cmd}} < \kappa_p \;\;\text{et}\;\; q^{\text{pince}}_{\text{mes}} - q^{\text{pince}}_{\text{cmd}} > \eta . \tag{20}
$$

Sur nos démonstrations, ce signal est net (κ<sub>p</sub> = 8, η = 3) : la pièce tenue maintient un écart
de 12 à 16 unités pendant toute la saisie (mesuré sur six épisodes). La politique est alors interrompue
et un trajet enregistré une fois au bras meneur est rejoué vers la poubelle ou vers une case de la zone
d'échange. La dépose est répétable, et la case est connue exactement, ce que le Stäubli exige.

### 5.14 Algorithme

**Algorithme 1. Une décision de 3-Monkeys.**

> **Entrées :** politique gelée π<sub>θ</sub>, observation o<sub>t</sub>, image de table vide
> I<sub>vide</sub>, traducteur ĝ, paramètres K, K<sub>max</sub>, λ, β, τ, W, r.
> **Sortie :** paquet d'actions A<sub>t</sub>, ou abstention.
>
> 1. 𝒫, conformité ← perception(o<sub>t</sub>), éq. (4) et (5)
> 2. p\* ← choix de la cible, éq. (6)
> 3. o<sub>t</sub> ← masquage sélectif, éq. (17)
> 4. si aucune autre pièce n'est encore visible : A ← π<sub>θ</sub>(o<sub>t</sub>), aller en 10
> 5. õ<sub>t</sub> ← effacement de la cible, éq. (9)
> 6. tirer ε<sub>1</sub>, …, ε<sub>K</sub> selon 𝒩(0, I) ; calculer en **un seul lot**
>    A<sub>k</sub> et Ã<sub>k</sub>, éq. (8)
> 7. progressions ρ<sub>k</sub>, scores et groupe 𝒞\*, éq. (11) à (14)
> 8. décision (16) : exécuter, doubler K (retour en 6 tant que K ≤ K<sub>max</sub>), ou s'abstenir
> 9. correction bornée éventuelle, éq. (19)
> 10. contrôle de sécurité sur la scène réelle ; exécution ; vérification en boucle fermée (5.11)
>
> Au paquet suivant, recommencer en 1. Si (20) est vérifiée, interrompre la politique et rejouer la
> dépose.

---

## 6. Analyse

### 6.1 Combien de propositions ?

Soit f\* la probabilité qu'une proposition prise au hasard se dirige vers la cible. Si les K tirages sont
indépendants, la probabilité qu'au moins l'un d'eux le fasse est

$$
\Pr(\text{au moins une proposition vers la cible}) = 1 - (1 - f^\star)^K . \tag{21}
$$

Avec deux pièces et une politique qui hésite de façon équilibrée (f\* = 0,5), K = 8 donne 99,6 %. Si la
politique préfère nettement l'autre pièce (f\* = 0,2), K = 8 donne encore 83 % et K = 16 donne 97 %. La
sélection ne peut en revanche rien si f\* = 0, c'est-à-dire si la politique ne propose jamais la cible :
c'est la limite relevée par DynaGuide [16], et le cas où la règle (16) conduit à s'abstenir plutôt qu'à
exécuter un mauvais geste.

### 6.2 Coût de calcul

Nous avons mesuré le temps d'un appel à la politique pour plusieurs tailles de lot B sur une carte
RTX 4060 portable de 8 Go (tableau 5). Un ajustement par moindres carrés donne

$$
T(B) \approx 800~\text{ms} + 40~\text{ms} \times B . \tag{22}
$$

La partie fixe (environ 800 ms) correspond au traitement des images et de la consigne ; chaque
proposition supplémentaire ne coûte qu'environ 40 ms, car la carte les calcule en parallèle. La
configuration complète (K = 8 avec contraste, soit B = 16) prend 1,45 s, en deçà des 1,67 s que dure un
paquet. Avec l'exécution asynchrone de [9], le bras n'a donc pas à attendre. La mémoire graphique
maximale est de 1,6 Go. Sur processeur, un seul appel prend environ 47 s, ce qui exclut ce mode.

| B | Usage | Temps mesuré |
|---:|---|---:|
| 1 | politique seule, ou masquage seul | 828 ms |
| 2 | contraste sur un tirage | 908 ms |
| 8 | sélection, K = 8 | 1 090 ms |
| 16 | sélection et contraste, K = 8 | 1 446 ms |

*Tableau 5. Temps d'un appel à SmolVLA selon la taille du lot (RTX 4060 portable, 8 Go). Mesures
réalisées avec des images aléatoires : elles portent sur la vitesse, pas sur la qualité des gestes.*

### 6.3 Validation hors ligne du traducteur

Avant toute expérience sur le robot, nous avons vérifié que le traducteur ĝ peut être appris à partir
des démonstrations existantes et qu'il distingue des positions voisines. Pour chaque épisode, la position
de la pièce est mesurée en pixels sur la première image de la vue globale (par différence avec la
dernière image, où la zone d'alimentation est vide, ou par sa couleur), et la posture de saisie est
relevée par le critère (20). Les épisodes du cercle, filmés avec un autre montage, sont analysés à part.
La validation la plus exigeante cache à chaque fois **toutes** les démonstrations d'une des neuf
positions et prédit leur posture à partir des huit autres : elle mesure la capacité à traiter une
position jamais vue.

| Jeu | Épisodes utilisables | Erreur base | Erreur épaule | Erreur coude | Écart base entre positions voisines | Dispersion base à position fixe |
|---|---:|---:|---:|---:|---:|---:|
| Cercle (montage homogène) | 73 / 92 | **1,7°** | 6,2° | 9,0° | 7,9° | 1,5° |
| Hexagone, étoile, triangle | 279 / 298 | 4,1° | 10,7° | 15,3° | 6,4° | 6,0° |

*Tableau 6. Erreur moyenne absolue du traducteur (polynôme de degré 3) sur des positions jamais vues,
comparée à l'écart réel entre les postures de deux positions voisines et à la variabilité des
démonstrations pour une même position. Rotation du poignet exclue.*

Trois enseignements. **(i)** Sur un jeu homogène (le cercle), l'erreur sur la base (1,7°) est près de
cinq fois plus petite que l'écart entre deux positions voisines (7,9°) : le traducteur distingue sans
ambiguïté des pièces voisines, même sur une position qu'il n'a jamais vue. **(ii)** Sur les trois autres
formes, l'erreur (4,1°) reste inférieure à l'écart entre voisines (6,4°), mais de peu. Elle est limitée
par la variabilité des démonstrations elles-mêmes : pour une même position, la base varie déjà de 6,0°
d'un épisode à l'autre, contre 1,5° pour le cercle. La calibration complémentaire à hauteur et
orientation fixes (section 5.5) vise précisément cette variabilité. **(iii)** Un polynôme de degré 2 ou
3 généralise mieux qu'une moyenne des plus proches voisins sur les positions jamais vues (1,7° contre
5,9° sur la base pour le cercle), ce qui confirme l'intérêt d'une forme régulière. L'épaule et le coude
sont plus incertains que la base, ce qui rend la distinction plus difficile pour deux pièces situées dans
la même direction depuis le pied du bras.

---

## 7. Protocole expérimental

**Hypothèse 1 (multimodalité).** Face à deux pièces, les K propositions de la politique se répartissent
entre elles plutôt que de converger vers un geste intermédiaire.

Cette hypothèse conditionne la sélection et le contraste ; le fait que SmolVLA tire ses gestes d'un bruit
aléatoire ne la garantit pas. Elle se teste *sans mouvement du bras* : on place deux pièces, on calcule
32 propositions à partir du même état et on regarde où elles se dirigent. Avec la part f<sub>i</sub> des
propositions attribuées à la pièce i par (13), on définit

$$
\mu = \min(f_1, f_2) \in \big[0, \tfrac{1}{2}\big]. \tag{23}
$$

μ = 0 signifie que la politique va toujours vers la même pièce ; μ = 1/2 qu'elle partage parfaitement.
L'hypothèse est retenue si μ ≥ 1/K dans la grande majorité des scènes. La même expérience, répétée avec
le masquage d'une des deux pièces, mesure la sensibilité de la politique au masquage : si elle est forte,
la solution principale peut être plus simple que prévu.

**Premier essai hors ligne (13 octobre).** En attendant la séance au laboratoire, nous avons fabriqué
trois scènes à deux cercles en collant, sur les trois vues, la pièce d'une démonstration dans la scène
d'une autre (même montage), puis tiré 32 propositions depuis la posture de repos
(`scripts/t8_propositions.py --test-deux`). Dans les trois scènes, **les 32 propositions sont attribuées
à la même pièce** (μ = 0), et effacer une pièce de la seule vue globale ne change rien. Deux réserves
empêchent d'en conclure que l'hypothèse 1 est fausse. D'une part, le premier paquet (1,67 s) est surtout
un mouvement commun de levée et de rotation : depuis la posture de repos (base à −11°), les deux pièces
(base attendue entre 23° et 59°) sont dans la même direction, et le paquet n'atteint encore aucune des
deux (base finale de 24° à 50° selon les scènes, écart-type de 3° à 5° entre propositions). La
destination n'est donc pas encore décidée, et le critère (13) la mesure mal à ce stade. D'autre part,
les vues latérales montraient toujours les deux pièces : le masquage doit porter sur les trois vues. Ces
observations renforcent la limite relevée par DynaGuide [16] et justifient de juger la destination sur
plusieurs paquets successifs, ce qui demande le robot en mouvement ; c'est l'objet de la séance du
19 octobre.

**Cartes de diagnostic.** Deux cartes sur la zone d'alimentation accompagnent les expériences : une
*carte des préférences* (où la politique dirige spontanément ses propositions : centre, pièce la plus
proche, positions fréquentes à l'entraînement) et une *carte de compétences* (taux de réussite de saisie
par position, comparé à la couverture des démonstrations). Elles distinguent deux échecs différents : la
politique a-t-elle visé la mauvaise pièce, ou ne sait-elle pas atteindre cette position ?

**Expériences.** Chaque essai est classé en saisie de la bonne pièce, saisie d'une autre pièce,
abstention, ou échec ; distinguer ces cas est indispensable pour savoir si la méthode corrige le choix de
la cible, le geste, ou les deux. Les mêmes positions, tirées au sort et comprenant des bords et des coins,
sont utilisées pour toutes les méthodes, dans un ordre alterné, sur trois types de scènes : pièces
séparées, collées, superposées.

| | Condition | Question | Bras |
|---|---|---|---|
| E0 | traducteur hors ligne | ĝ distingue-t-il des positions voisines ? | ✅ fait (section 6.3) |
| E1 | une pièce seule | la politique saisit-elle une pièce (au moins 7 sur 10 par forme) ? | oui |
| E2 | plusieurs pièces, consigne seule | la consigne suffit-elle quand les pièces se distinguent ? | oui |
| E3 | deux pièces, 32 propositions | l'hypothèse 1 est-elle vérifiée (μ) ? le masquage change-t-il la répartition ? | **non** |
| E4 | masquage sélectif seul | quel gain apporte le masquage, scène par scène ? | oui |
| E5 | sélection par progression et regroupement | la sélection désigne-t-elle la bonne instance ? | oui |
| E6 | E5 avec contraste et abstention | le contraste et l'abstention réduisent-ils les mauvaises saisies ? | oui |
| E7 | 3-Monkeys complet, avec contrôle de sécurité | la combinaison dépasse-t-elle chaque mécanisme seul, notamment pour les pièces collées ? | oui |

*Tableau 7. Expériences prévues.*

**Incertitude.** Avec dix essais par condition, un taux observé ρ̂ = r/n est très incertain. Nous
rapportons l'intervalle de Wilson [11] à 95 % :

$$
\frac{\hat\rho + \frac{z^2}{2n} \pm z \sqrt{\frac{\hat\rho (1 - \hat\rho)}{n} + \frac{z^2}{4 n^2}}}{1 + \frac{z^2}{n}},
\qquad z = 1{,}96, \tag{24}
$$

qui reste informatif aux extrêmes : un résultat de 10 sur 10 correspond à un taux réel compris entre 72 et
100 %, et non à une certitude. Nous ne concluons qu'aux écarts qui dépassent ces intervalles.

---

## 8. Plan de la v2 : apprendre à la politique à lire la cible

Les sections précédentes contournent l'ignorance de la politique sans la réentraîner : elle ne reçoit
jamais la cible, et l'interface trie ce qu'elle propose. Le premier essai hors ligne (section 7) montre
la fragilité de ce contournement : si toutes les propositions partent vers la même pièce, il n'y a rien
à trier. Puisqu'un réentraînement est de toute façon prévu (nouveau montage, positions extrêmes), nous
en faisons le **plan principal de la v2** : donner la cible à la politique, dans une langue qu'elle
comprend déjà.

**Traduire la cible dans la langue du bras.** La politique ne connaît pas les centimètres de la table,
mais elle lit à chaque instant les angles de ses propres moteurs. Le traducteur ĝ convertit donc la
position de la cible en **posture de saisie cible** q\* = ĝ(p\*), exprimée en degrés comme l'état du
robot, et cette posture est ajoutée à l'état donné à la politique :

$$
\bar q_t = \big[\, q_t \;;\; q^\star \,\big] \in \mathbb{R}^{6+4}, \qquad q^\star = \hat g(p^\star). \tag{25}
$$

La politique reçoit ainsi, en plus de « où je suis », « où je dois aller pour saisir ». SmolVLA accepte
jusqu'à 32 valeurs d'état, complétées par des zéros, et la couche qui projette l'état
(`state_proj`) est entraînée dans notre recette même lorsque la vision est gelée (vérifié dans
LeRobot 0.6.1) : l'ajout ne demande aucune modification de l'architecture.

**Les postures cibles d'entraînement sont gratuites.** Pour chaque démonstration j, la posture de saisie
réelle q<sup>s</sup><sub>j</sub> est connue grâce au signal de la pince (éq. 20) ; elle est ajoutée à
toutes les images de l'épisode. Pour que la politique tolère les erreurs du traducteur au moment de
l'utilisation, une fraction η des épisodes reçoit plutôt la posture prédite :

$$
q^\star_j =
\begin{cases}
q^{\text{s}}_j & \text{avec une probabilité } 1 - \eta, \\
\hat g(p_j) & \text{avec une probabilité } \eta .
\end{cases} \tag{26}
$$

**Rendre la cible indispensable.** Avec une seule pièce dans la scène, l'image suffit à trouver la
cible, et rien n'oblige la politique à lire q\* : elle pourrait l'ignorer. Il faut donc des scènes où
*seule* la posture cible désigne la pièce à prendre. Deux sources : (i) les démonstrations à plusieurs
pièces (pièces collées et empilées, prévues à la séance du 19 octobre) ; (ii) des **distracteurs
ajoutés** aux 390 démonstrations existantes, en collant sur les trois vues des pièces prises dans
d'autres épisodes, comme pour le premier essai hors ligne. Une pièce collée ne doit pas apparaître
par-dessus le bras : on ne la colle que sur les images où la région du bras Ω<sub>bras</sub>(t) ne
recouvre pas la région collée Ω<sub>colle</sub>,

$$
\Omega_{\text{colle}} \cap \Omega_{\text{bras}}(t) = \varnothing , \tag{27}
$$

ce que l'on vérifie par différence avec l'image de la zone vide.

**Ce qui reste de 3-Monkeys.** La v2 change la philosophie : on passe de *faire obéir* (choisir parmi
des gestes aveugles) à *faire comprendre* (la politique sait où aller). Les autres mécanismes restent
utiles comme garde-fous : le masquage réduit les distracteurs, la sélection et le contraste vérifient que
les propositions vont bien vers q\*, l'abstention empêche un geste douteux, et le contrôle stéréo vérifie
le résultat.

**Expérience E8.** Deux modèles v2 sont entraînés sur les mêmes données, l'un avec la posture cible
(25), l'autre sans. On compare, sur les mêmes scènes à plusieurs pièces, le taux de saisie de la bonne
pièce. Si le modèle avec cible ne fait pas mieux, c'est qu'il ignore q\* : il faut alors davantage de
scènes où la cible est indispensable.

---

## 9. Discussion et limites

**Nouveauté.** Les mécanismes de 3-Monkeys sont empruntés : le point cible à ITPS et OmniGuide, la
sélection à V-GPS, le contraste à PCD et TAG, le masquage à CGVD, la boucle fermée à l'asservissement
visuel. Notre contribution est leur assemblage pour un cas précis et le traducteur appris sur les
démonstrations, qui rend cet assemblage possible sur notre matériel. Si les expériences montrent que le
masquage seul suffit dans les scènes de la démonstration finale, nous le dirons : c'est un résultat
aussi.

**Faire comprendre ou faire obéir.** Plus l'interface corrige les gestes (section 5.12), moins le
résultat doit à la politique apprise. Nous privilégions les canaux qui ne modifient pas les gestes
(voir, choisir, accepter) et n'utilisons la correction qu'en dernier recours, pour que la manipulation
reste celle apprise par imitation.

**Couverture des données.** Les pièces des démonstrations occupent neuf positions resserrées. La
politique est donc moins sûre entre les cases et dans les coins. Le traducteur, de forme régulière,
généralise mieux (section 6.3), et la calibration complémentaire couvre les coins.

**Montage des caméras.** Le cercle a été filmé avec un montage différent des trois autres formes, et le
montage change à chaque séance. Les résultats seront rapportés par forme, et un réentraînement unique sur
plusieurs montages est prévu ; 3-Monkeys s'appliquera tel quel au modèle obtenu.

**Distance articulaire.** La progression (11) est mesurée en angles. Deux pièces situées dans la même
direction depuis le pied du bras se distinguent par l'épaule et le coude, moins bien prédits que la base
(tableau 6). Le contrôle stéréo, qui mesure la position réelle de la pince, compense cette faiblesse.

**Objets superposés.** L'effacement d'un objet partiellement caché est mal défini ; nous saisissons alors
l'objet du dessus. Ce cas reste ouvert.

---

## 10. Conclusion

Une politique entraînée sur des scènes à un seul objet ne peut pas, par construction, choisir entre
plusieurs objets : sa réussite est bornée par le hasard. Le problème n'est pas l'intelligence de la
politique mais la communication entre elle et la perception. Sans réentraîner la politique, 3-Monkeys
établit cette communication en agissant sur ce qu'elle voit, en choisissant parmi ce qu'elle propose,
en refusant ce qui n'est pas crédible ou pas sûr, et en ne corrigeant qu'en dernier recours. Le premier
essai hors ligne montre la limite de ce contournement quand la politique propose toujours la même
destination. La v2 attaque donc le problème à la source : le traducteur, appris sur les démonstrations
du robot et déjà capable de distinguer des positions voisines, convertit la position de la cible en une
posture que la politique sait lire, et la politique apprend à s'en servir. Les mécanismes de 3-Monkeys
restent en place comme garde-fous.

---

## Annexe A. Le problème raconté simplement : le défi des trois singes

Trois singes trient des étoiles dans une usine. Le premier, au plafond, voit toute la table mais ignore
la mission et n'a pas de bras. Le deuxième, le chef, connaît la mission (« jeter les étoiles ratées »)
mais se trouve dans une autre pièce. Le troisième est le seul à pouvoir attraper les pièces ; il a été
dressé avec une seule étoile sur la table et ne comprend qu'une phrase, « prends l'étoile verte ». Le jour
où plusieurs étoiles sont sur la table, rien ne lui dit laquelle prendre. Comment le chef peut-il obtenir
la bonne étoile sans redresser le singe ni lui apprendre de nouveaux mots ?

On peut cacher les autres étoiles : c'est le masquage (17). On peut laisser le singe esquisser plusieurs
gestes et approuver celui qui part vers la bonne : c'est la sélection (12). On peut cacher la *bonne*
étoile, regarder où il partirait sans elle, et lui dire « pas là » : c'est le contraste (14). On peut lui
dire « stop » quand aucun geste ne convient : c'est l'abstention (16). Aucune de ces solutions ne rend le
singe plus intelligent ; toutes consistent à mieux communiquer avec lui. La version complète du défi,
destinée au grand public, se trouve dans [defi-3-singes.md](defi-3-singes.md).

## Annexe B. Notations

| Symbole | Signification |
|---|---|
| o<sub>t</sub>, õ<sub>t</sub>, o<sup>m</sup><sub>t</sub> | observation réelle ; cible effacée ; autres pièces effacées |
| q<sub>t</sub> ∈ ℝ<sup>6</sup> | angles des six moteurs à l'instant t (degrés ; pince de 0 à 100) |
| π<sub>θ</sub> | politique SmolVLA, paramètres θ gelés |
| A, H = 50, q<sub>h</sub>(A) | paquet d'actions ; nombre de pas par paquet (1,67 s) ; h-ième posture du paquet |
| ε<sub>k</sub> | k-ième tirage aléatoire, utilisé pour o<sub>t</sub> et pour õ<sub>t</sub> |
| 𝒫, p\* | positions des pièces sur la table (cm) ; position de la cible |
| Φ | homographie image → table, éq. (4) |
| S<sub>i</sub>, h<sub>i</sub> | surface (cm²) et teinte mesurées de la pièce i |
| ĝ(p), f̂(q) | traducteur position → posture de saisie, éq. (10) ; correspondance inverse |
| q\*, q̄<sub>t</sub>, η | posture de saisie cible (v2) ; état augmenté, éq. (25) ; part des postures prédites à l'entraînement, éq. (26) |
| ρ<sub>k</sub>(p), Δ<sub>k</sub> | progression du paquet k vers p, éq. (11) ; effet de la cible, éq. (14) |
| 𝒞\*, κ, m | propositions qui visent la cible ; leur part ; marge du meilleur score, éq. (13) et (16) |
| W, λ, β, w, τ | poids des articulations ; poids de l'éloignement, du contraste, du guidage ; seuil de marge |
| r, α, c | marge du masquage sélectif ; intensité du masquage progressif ; plafond de correction |
| K, K<sub>max</sub>, B | nombre de propositions ; maximum avant abstention ; taille du lot de calcul |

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
    47(6):2280-2292, 2014.
11. E. B. Wilson. Probable Inference, the Law of Succession, and Statistical Inference. *Journal of the
    American Statistical Association*, 22(158):209-212, 1927.
12. R. Cadene *et al.* LeRobot: State-of-the-art Machine Learning for Real-World Robotics in PyTorch.
    <https://github.com/huggingface/lerobot>, 2024.
13. Y. Song, L. Le, Y.-H. Park, J. Wang, J. Shi, L. Liu, J. Gu, E. Eaton, D. Jayaraman, K. Daniilidis.
    OmniGuide: Universal Guidance Fields for Enhancing Generalist Robot Policies.
    [arXiv:2603.10052](https://arxiv.org/abs/2603.10052), 2026.
14. Steering Vision-Language-Action Models as Anti-Exploration: A Test-Time Scaling Approach (TACO).
    [arXiv:2512.02834](https://arxiv.org/abs/2512.02834), 2025.
15. L. Yang *et al.* Guided Action Flow: Value-Guided Sampling for Frozen Vision-Language-Action Policies.
    [arXiv:2607.02092](https://arxiv.org/abs/2607.02092), 2026.
16. DynaGuide: Steering Diffusion Policies with Active Dynamic Guidance.
    [arXiv:2506.13922](https://arxiv.org/abs/2506.13922), 2025.
17. S. Wu, X. Luo, J. Zhang, J. Xie, J. Song, H. T. Shen, L. Gao. Policy Contrastive Decoding for Robotic
    Foundation Models. *International Conference on Learning Representations (ICLR)*, 2026.
    [arXiv:2505.13255](https://arxiv.org/abs/2505.13255).
18. F. Chaumette, S. Hutchinson. Visual Servo Control, Part I: Basic Approaches. *IEEE Robotics &
    Automation Magazine*, 13(4):82-90, 2006.
