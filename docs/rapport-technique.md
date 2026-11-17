# 3-Monkeys : apprendre à une politique vision-langage-action à lire la cible désignée par la perception

**Arnaud, Tim**, Pôle IA, projet « Intégration Robotique & IA », HELMo (Liège). Encadrement : G. Baltus.
Document de travail, complété le 20 octobre 2026, mis à jour le 17 novembre 2026 (voir « Mise à jour du 17 novembre » après le résumé).

---

### Résumé

Notre cellule de tri associe deux intelligences qui ne parlent pas la même langue. La première,
*perceptive* (YOLO et OpenCV), sait quelles pièces sont sur la table, où elles se trouvent et
lesquelles sont défectueuses. La seconde, *motrice* (la politique vision-langage-action SmolVLA, affinée
par imitation sur des démonstrations ne comportant qu'une seule pièce), sait saisir une pièce mais n'a
aucun moyen de savoir laquelle est voulue. Nous formalisons ce problème de *désignation de cible* et
rappelons que, sans canal de communication, la réussite est bornée par 1/n pour n pièces. Nous proposons
**3-Monkeys**, qui établit ce canal dans la langue de la politique : un **traducteur**, appris sur les
démonstrations du robot sans modèle cinématique ni capteur de profondeur, convertit la position de la
cible sur la table en **posture de saisie cible**, exprimée en angles de moteurs comme l'état du robot ;
la politique, réentraînée une fois avec cette posture en entrée, apprend à aller là où on la lui
indique. Les postures cibles d'entraînement sont obtenues gratuitement à partir du signal de la pince,
et des pièces ajoutées aux images rendent la cible indispensable. À l'exécution, une couche de
vérification contrôle que les gestes proposés vont bien vers la cible, s'abstient sinon, et s'appuie sur
le masquage, un contrôle de sécurité et une mesure stéréo de la pince. Validé hors ligne sur des
positions jamais vues, le traducteur prédit la rotation de la base à 1,7° près sur un jeu homogène, alors
que deux positions voisines diffèrent de 7,9°. Un premier essai montre que la politique actuelle, sans
cible en entrée, propose toujours la même destination face à deux pièces, ce qui motive le
conditionnement. Le coût de calcul mesuré, T(B) ≈ 800 + 40·B ms pour un lot de B propositions sur une
carte de 8 Go, est compatible avec une exécution en temps réel.

*Le nom 3-Monkeys est provisoire : il ne sera conservé que si l'expérience E4 (section 7) montre que la
politique se sert de la cible.*

### Mise à jour du 17 novembre 2026 : ce qui tourne vraiment

Ce texte a été écrit le 20 octobre autour d'une méthode cible. Le système qui fonctionne en séance est plus simple sur certains points et plus
riche sur d'autres. Cette section dit ce qui est vrai aujourd'hui ; les sections 5 à 8 décrivent la méthode et restent valables comme
conception, pas comme description de la séance.

**La chaîne réelle (`so101 auto`, un seul processus)** : les trois caméras (dessus, PC, paysage) alimentent la boucle de contrôle de LeRobot à
30 Hz. Pour chaque essai, la détection OpenCV de la caméra du dessus (section « Détection des pièces : la chaîne de filtres », en fin de
document) trouve les pièces, la file d'attente choisit la cible, le **traducteur** (5.4) en fait une posture cible et le **masquage** (5.8)
efface les autres pièces des trois vues. Le modèle **SmolVLA v2 « cible »** (`smolvla_formes_v2_cible_reg_step2000`), chargé une seule fois,
calcule des paquets de 50 ordres dans un fil à part (inférence **asynchrone**, 10 étapes de calcul, bruit initial de **0,55**, nouveau paquet
quand il reste 70 % des ordres). Quand la pince tient la pièce (règle de la pince, 5.11), un **trajet enregistré** la porte à la case de sa forme
ou à la poubelle, plus haut de 3 cm que l'enregistrement (`carry lift`). La page locale affiche les trois caméras, la file d'attente et le
journal, et règle en direct vitesses, essais, tolérance, cases, bruit, effacement, contrôle par la caméra paysage, force et vitesse de la pince.

| Élément du texte du 20 octobre | État au 17 novembre | Où |
|---|---|---|
| Perception (5.2) | utilisée en séance, avec des filtres OpenCV classiques ; **pas de YOLO en séance** (YOLO n'a servi qu'à écrire des étiquettes dans l'outil d'annotation) | `target/conformity.py` |
| File d'attente (5.3) | utilisée ; pièce abandonnée après N essais, remise en jeu en effaçant le journal | `auto/queue.py`, `controller.py` |
| Traducteur (5.4) et politique conditionnée (5.5) | utilisés par le modèle « cible » | `target/translator.py`, `live_scene.py` |
| Propositions multiples (5.6) et vérification, abstention (5.7) | **non utilisées en séance** : un seul paquet par appel ; elles existent comme scripts hors ligne | `scripts/t8_propositions.py` |
| Masquage sélectif (5.8) | utilisé ; **désactivable depuis la page** pour comparer ; calcul limité à la boîte englobante de la zone effacée | `target/masking.py`, `live_scene.py` |
| Sécurité et boucle fermée stéréo (5.9) | garde-fou `so101 check` avant mouvement ; la **mesure stéréo n'est pas utilisée en séance** | `modes/` |
| Correction bornée (5.10) | **non implémentée** | |
| Exécution et dépose (5.11) | utilisée ; trajets enregistrés par case, vitesses et hauteur réglables | `target/drops.py`, `trial.py` |

**Choix et observations depuis le 16 novembre.** (1) Une session unique charge le modèle une seule fois (avant, chaque pièce relançait
tout). (2) Mode asynchrone avec bruit 1 : l'hexagone a été livré une fois (14:40) ; l'opérateur juge bruit **0,55** « beaucoup mieux » ; il est
maintenant la valeur par défaut, à ajuster autour de 0,50-0,60. L'ancien réglage « léger 0,8 » de la section 9.4 est remplacé. (3) Le triangle est
la pièce la plus difficile à saisir. La pointe principale ne peut pas être reconnue de façon fiable par la caméra seule (2,4 pixels de
différence entre la base et les côtés) ; une visée vers la pointe est réglable (`Triangle aim`) et reste expérimentale. (4) La détection a été durcie
contre les fausses étoiles et contre les changements d'éclairage (étapes 0 et 4 de la chaîne de filtres). (5) Deux caméras pour la détection : le
contrôle par la caméra paysage écarte les fausses pièces vues seulement du dessus ; l'étoile verte n'est pas jugeable ainsi. (6) Le jumeau
numérique n'est pas un bon juge de la prise (images différentes, détection court-circuitée, contacts approchés) ; il sert à vérifier des
trajets, pas à noter des saisies. (7) L'apprentissage par renforcement n'est pas prévu : la piste retenue est de garder les bonnes prises et de
réentraîner dessus (enregistrement depuis la page, « garder / supprimer »).

**Limites actuelles.** Rien de ce qui concerne le bras n'a été validé hors des essais du 16 et du 17 novembre. Les réglages de force et de vitesse de
pince, le contrôle par la caméra paysage, le mode ON/OFF et le transport surélevé n'ont pas encore été essayés avec le bras. La livraison
orientée et l'échange TCP avec l'autre robot sont décrits (`docs/depose-orientee-et-tcp-ip.md`) mais pas implémentés.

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
*politique* agit, mais regarde la scène sans savoir ce qu'elle doit y chercher. 3-Monkeys est l'interface
qui permet à l'orchestrateur de dire à la politique où aller.

**Faire comprendre plutôt que faire obéir.** On peut chercher à *faire obéir* la politique : l'utiliser
comme un générateur de gestes aveugles et trier ce qu'elle propose. Notre premier essai (section 6.4)
montre la fragilité de cette voie : sans indication de la cible, la politique propose toujours la même
destination, et il n'y a rien à trier. Nous choisissons donc de *faire comprendre* : donner la cible à la
politique, dans une langue qu'elle sait déjà lire, et l'entraîner une fois à s'en servir. Le tri, le
masquage et les contrôles restent, mais comme garde-fous. **SmolVLA reste un outil de manipulation, pas
le cerveau de la cellule** : il produit ses gestes à partir de la position de repos, comme pendant
l'entraînement, et ne décide jamais de la pièce à prendre.

**Contributions.** Plusieurs mécanismes que nous utilisons existent séparément dans la littérature
(section 4). Notre apport est leur adaptation à un cas précis et peu étudié :
1. une formulation du problème de désignation de cible comme un **problème de communication** entre une
   perception et une politique, avec une borne en l'absence de canal (section 3) ;
2. un **traducteur de coordonnées** position → posture de saisie, appris sur les démonstrations du robot,
   qui exprime la cible dans l'espace articulaire sans capteur de profondeur ni modèle cinématique,
   validé hors ligne sur des positions jamais vues (sections 5.4 et 6.3) ;
3. un **conditionnement de la politique sur la posture cible**, avec des postures d'entraînement obtenues
   gratuitement à partir du signal de la pince et des distracteurs ajoutés aux démonstrations existantes
   pour rendre la cible indispensable (section 5.5) ;
4. une **couche de vérification** qui contrôle la progression des gestes vers la cible, l'influence de
   l'image sur la décision, et s'abstient en cas de doute, complétée par le masquage, un contrôle de
   sécurité sur la scène réelle et une mesure stéréo de la pince (sections 5.7 à 5.9) ;
5. une mesure du coût sur une carte grand public de 8 Go et un protocole expérimental (sections 6 et 7).

---

## 2. Cadre expérimental

**Matériel.** Le bras SO-101 possède six moteurs (base, épaule, coude, flexion et rotation du poignet,
pince), dont les positions sont exprimées en degrés (la pince de 0 à 100). La scène est filmée par trois
webcams à 30 images par seconde. La v1 utilisait des images de 640 × 480 pixels (une vue globale au-dessus
de la table et deux vues latérales) ; à cette taille, nos caméras recadrent le centre du capteur. Le
montage v2 passe en 640 × 360 (16:9, tout le champ) avec une vue de dessus qui couvre tout le tapis, une
vue de côté tournée vers la zone d'alimentation et une troisième vue, au poignet ou vers la zone
d'échange. Quatre marqueurs ArUco de 50 mm, entourés d'une marge blanche de 8 mm, sont collés aux coins
du tapis. Le matériel est démonté et remonté à chaque séance ; les caméras ne reviennent donc jamais
exactement à la même position.

**Données.** Nous avons enregistré 390 démonstrations réparties sur quatre formes (hexagone jaune, étoile
verte, triangle rouge, cercle orange), chacune avec une seule pièce. Un épisode sur dix de chaque forme
est réservé au test final (38 épisodes) ; la bibliothèque LeRobot [12] réserve en outre 10 % des 352
épisodes restants pour la validation, soit 315 épisodes d'apprentissage et 100 551 images au total.
Chaque image enregistre, pour la pince, la position *commandée* par le bras meneur et la position
*mesurée* du moteur ; leur écart signale de façon nette l'instant où la pince se referme sur une pièce
(section 5.11). Deux constats limitent la généralisation : les pièces ont été posées sur neuf positions
resserrées, une par case, et le cercle a été filmé avec un montage de caméras différent des trois autres
formes. Ces données ne sont pas réutilisées pour la v2, enregistrée entièrement dans un nouveau montage
(section 8).

**Politique.** SmolVLA [1] compte environ 450 millions de paramètres. Un modèle vision-langage compact
encode les trois images, la consigne et l'état du robot ; un « expert d'action » produit un paquet de
H = 50 actions (1,67 s de mouvement) par *flow matching* [5]. La version actuelle (v1) a été entraînée en
gelant le modèle vision-langage, pendant 7 100 étapes par lots de 64 ; la perte de validation décroît de
0,271 à un minimum de 0,209, puis plafonne entre 0,21 et 0,23. La méthode décrite ici repose sur un
réentraînement (v2) avec la posture cible en entrée.

---

## 3. Formulation du problème

**Notations.** À l'instant t, l'observation o<sub>t</sub> regroupe les trois images, l'état
q<sub>t</sub> ∈ ℝ<sup>6</sup> (angles des moteurs) et la consigne ℓ. La politique π<sub>θ</sub> produit
un paquet A ∈ ℝ<sup>H×6</sup>, c'est-à-dire la suite des 50 postures que le bras doit atteindre ; on note
q<sub>h</sub>(A) la h-ième. La table porte n pièces de positions 𝒫 = {p<sub>1</sub>, …, p<sub>n</sub>},
exprimées en centimètres dans le repère de la table. La perception fournit 𝒫 et la conformité de chaque
pièce ; l'orchestrateur choisit une cible p\* ∈ 𝒫. L'ensemble des notations est récapitulé en annexe B.

**Définition 1 (désignation de cible).** On cherche une règle de décision 𝒟 qui produit à chaque instant
un paquet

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

*Interprétation.* Si l'on ne transmet pas la cible à la politique, celle-ci « tire à pile ou face » entre
les pièces, aussi performante soit-elle. Le problème ne se résout pas par un meilleur modèle, mais par un
*canal* qui lui transmet J. 3-Monkeys crée ce canal en ajoutant la cible à l'entrée de la politique, sous
une forme qu'elle sait lire.

---

## 4. Travaux connexes

Nous regroupons les travaux proches en six familles. Pour chacune, nous décrivons le mécanisme, puis ce
qu'il devient dans notre cas.

### 4.1 Politiques conditionnées par un but

Les politiques conditionnées par un but reçoivent, en plus de l'observation, une description de l'état à
atteindre, et apprennent par imitation à l'atteindre [19]. Le *relabelling a posteriori* (HER [20])
montre qu'il n'est pas nécessaire de connaître le but à l'avance : on peut le déduire de ce qui a été
effectivement atteint dans chaque trajectoire et l'utiliser comme but d'entraînement. Les auteurs de
DynaGuide [16] rappellent la limite de ces approches : la politique ne connaît que les buts vus à
l'entraînement et se trompe sur des buts nouveaux.

*Dans notre cas.* C'est le cœur de la méthode. Le but est la **posture de saisie** de la pièce visée, et
il est obtenu a posteriori, comme dans HER : dans chaque démonstration, la posture au moment où la pince
se ferme est le but réellement atteint. La limite relevée par DynaGuide justifie de couvrir toute la
zone d'alimentation pendant les enregistrements (positions extrêmes) et de mesurer la généralisation sur
des positions jamais vues.

### 4.2 Orienter une politique gelée vers un point

**ITPS.** Wang *et al.* [3] étudient comment un humain peut corriger l'intention d'une politique
générative pré-entraînée sans la réentraîner. L'utilisateur fournit un point cible, un tracé ou une
correction physique ; ces indications servent à biaiser l'échantillonnage pour qu'il produise des
trajectoires proches de l'intention. Les auteurs montrent qu'une intervention naïve fait sortir la
politique de sa distribution d'entraînement, et que l'échantillonnage stochastique offre le meilleur
compromis entre respect de l'intention et stabilité.

**OmniGuide.** Song *et al.* [13] généralisent cette idée à des politiques VLA à *flow matching*
(π0.5, GR00T) : à chaque pas de génération, un champ de guidage attire la trajectoire vers des points 3D
d'intérêt ou la repousse des obstacles. Sans réentraînement, le taux de réussite en conditions réelles
passe de 24,2 % à 92,4 % sur neuf tâches, pour un temps de calcul environ doublé.

*Dans notre cas.* Comme eux, nous désignons la cible par un point issu de la perception. Mais ITPS et
OmniGuide raisonnent dans l'espace cartésien de la pince, ce qui suppose de connaître sa position 3D
(capteur de profondeur, modèle cinématique). Nous n'avons ni l'un ni l'autre : la bibliothèque de
cinématique utilisée par LeRobot n'existe pas sous Windows, et nos caméras sont de simples webcams. Le
traducteur exprime donc la cible dans l'**espace articulaire** (section 5.4). Et plutôt que de guider une
politique qui ignore la cible, nous lui apprenons à la lire ; l'orientation à l'inférence ne sert plus
qu'à vérifier.

### 4.3 Proposer plusieurs gestes et garder le meilleur

**V-GPS.** Nakamoto *et al.* [2] améliorent des politiques généralistes en tirant plusieurs actions
candidates et en exécutant celle qu'une fonction de valeur, apprise hors ligne, juge la meilleure.
**TACO** [14] suit le même schéma avec un vérificateur, **Guided Action Flow** [15] guide
l'échantillonnage d'une politique VLA gelée d'environ 0,45 milliard de paramètres par le gradient d'un
petit critique appris (60,0 % → 82,5 % de réussite sur six tâches réelles), et FM-Steer [8] applique la
sélection guidée par valeur aux politiques à *flow matching*. Les auteurs de DynaGuide [16] soulignent
que ces méthodes peinent à produire un comportement que la politique propose rarement d'elle-même.

*Dans notre cas.* Notre premier essai confirme cette limite (section 6.4) : c'est la raison pour
laquelle la sélection n'est plus le mécanisme principal. Nous en gardons le principe pour la
**vérification** : quelques propositions de la politique conditionnée sont comparées entre elles, et on
s'abstient si aucune ne va vers la cible (section 5.7).

### 4.4 Contraster avec un objet effacé

**CFG.** Le *classifier-free guidance* [6] combine, dans un modèle génératif, une prédiction conditionnée
et une prédiction non conditionnée, et amplifie leur différence pour renforcer l'effet de la condition.
**PCD.** Wu *et al.* [17] transposent ce principe aux politiques robotiques sans entraînement : Policy
Contrastive Decoding compare la distribution d'actions obtenue sur l'image originale et sur une image où
les objets sont masqués, afin de détourner la politique des indices visuels parasites ; π0 est amélioré
de 108 % en conditions réelles. **TAG.** Zhou *et al.* [4] isolent l'influence de l'objet visé par une
différence entre la prédiction normale et la prédiction sur une observation où cet objet est effacé, en
entraînant la politique sur des vidéos ainsi modifiées.

*Dans notre cas.* Le contraste n'est pas nouveau. Nous l'utilisons pour un contrôle précis : une
politique conditionnée pourrait apprendre à suivre la posture cible *sans regarder l'image*, ce qui la
rendrait aveugle à la position réelle de la pièce. En effaçant la cible de l'image et en comparant les
gestes, on vérifie que la politique utilise bien ce qu'elle voit (section 5.7).

### 4.5 Supprimer les distracteurs

**CGVD.** Song *et al.* [7] séparent dans la consigne l'objet visé des objets distracteurs, puis effacent
ces derniers de l'image par inpainting avant de la donner à la politique ; le taux de réussite en scène
encombrée passe de 43,0 % à 77,5 %.

*Dans notre cas.* Nous gardons ce masquage, de manière sélective, pour réduire les distracteurs que la
politique voit (section 5.8). Il a deux limites : effacer une pièce collée à la cible altère la cible
elle-même, et les pièces effacées de l'image restent physiquement sur la table, d'où le contrôle de
sécurité de la section 5.9.

### 4.6 Asservissement visuel et exécution en temps réel

**Asservissement visuel.** La commande référencée vision [18] mesure, image après image, l'écart entre
la position de l'outil et la position voulue, et commande le robot pour le réduire, sans modèle
cinématique exact lorsque la relation entre mouvements articulaires et mouvements dans l'image est
estimée expérimentalement. *Dans notre cas*, elle fournit le contrôle en boucle fermée de la section 5.9.
**Exécution en temps réel.** Black *et al.* [9] calculent le paquet suivant pendant l'exécution du paquet
courant (RTC), ce qui supprime les pauses aux frontières entre paquets et absorbe le surcoût de la
vérification (section 6.2). *Dans notre cas*, l'essai sur le bras (16 octobre) l'a écarté pour l'instant :
avec un délai de calcul d'environ 20 pas (0,7 s à 30 Hz), le bras saccadait à chaque changement de paquet,
avec un horizon d'exécution de 10 comme de 30. Nous exécutons chaque paquet de 50 actions en entier, avec
une pause de calcul d'environ 1 s entre deux paquets.

### 4.7 Positionnement

| Travail | Mécanisme | Composant appris | Politique entraînée | Repère de la cible | Usage dans 3-Monkeys |
|---|---|---|:---:|---|---|
| Imitation conditionnée par un but [19], HER [20] | but en entrée, but déduit a posteriori | la politique | oui | état à atteindre | **posture cible en entrée, déduite du signal de la pince** |
| ITPS [3], OmniGuide [13] | guidage à l'inférence vers un point | aucun | non | cartésien | point issu de la perception |
| V-GPS [2], TACO [14], Guided Action Flow [15] | re-classement ou guidage par un critère | valeur, critique | non | aucun | vérification des propositions |
| PCD [17], TAG [4] | contraste avec objet effacé | aucun ou la politique | non ou oui | aucun | vérifier que l'image est utilisée |
| CGVD [7] | effacement des distracteurs | aucun | non | consigne | masquage sélectif |
| Asservissement visuel [18] | réduction d'un écart mesuré | relation estimée | sans objet | image | contrôle en boucle fermée |
| RTC [9] | calcul pendant l'exécution | aucun | non | sans objet | absorbe le surcoût |

*Tableau 2. Positionnement de 3-Monkeys.*

Les mécanismes de 3-Monkeys existent séparément. À notre connaissance, aucun travail ne les combine pour
**désigner une instance parmi plusieurs pièces, y compris identiques**, à une politique VLA, en exprimant
la cible comme **une posture de son propre corps**, apprise sur les démonstrations du robot à partir
d'une perception 2D et sans modèle cinématique, sur du matériel à bas coût. Cette affirmation reste à
confirmer par une recherche bibliographique plus systématique.

---

## 5. La méthode 3-Monkeys

### 5.1 Vue d'ensemble

La perception transforme les images en une liste de pièces localisées et contrôlées (section 5.2).
L'orchestrateur choisit la cible (section 5.3). Le traducteur convertit sa position en posture de saisie
cible (section 5.4). La politique, réentraînée avec cette posture en entrée (section 5.5), propose
quelques gestes (section 5.6). La couche de vérification contrôle qu'ils vont bien vers la cible et que
la politique utilise l'image, puis exécute le meilleur ou s'abstient (section 5.7). Le masquage sélectif
réduit les distracteurs (section 5.8), et les contrôles de sécurité et de boucle fermée encadrent
l'exécution (section 5.9). Lorsque la pince s'est refermée sur une pièce, un trajet enregistré prend le
relais pour la dépose (section 5.11).

![Figure 1](figures/3-monkeys-flux.svg)

*Figure 1. Flux d'une décision de 3-Monkeys. Les blocs grisés sont les trois agents ; les numéros
renvoient aux équations.*

| Rôle | Mécanisme | Section |
|---|---|---|
| **Dire où aller** (principal) | traducteur → posture cible → politique conditionnée | 5.4 à 5.6 |
| Vérifier | progression vers la cible, influence de l'image, abstention | 5.7 |
| Simplifier ce que la politique voit | masquage sélectif | 5.8 |
| Encadrer l'exécution | sécurité sur la scène réelle, boucle fermée stéréo | 5.9 |
| Corriger (dernier recours) | correction articulaire bornée | 5.10 |

*Tableau 3. Les rôles des mécanismes de 3-Monkeys.*

La règle de décision complète, que les sections suivantes construisent pas à pas, s'écrit :

$$
\begin{aligned}
& q^\star = \hat g(p^\star), \qquad A_k = \pi_\theta\big(o_t,\, [\,q_t \,;\, q^\star\,],\, \varepsilon_k\big), \quad k = 1, \dots, K, \\
& k^\star = \arg\max_{k \in \mathcal{C}^\star} \Big[\, \rho_k(p^\star) \;-\; \lambda \max_{p_j \ne p^\star} \rho_k(p_j) \;+\; \beta\, \Delta_k \,\Big],
\qquad A_t = A_{k^\star} \;\text{ si la confiance suffit (19), sinon abstention.}
\end{aligned} \tag{3}
$$

La première ligne dit à la politique où aller : la position de la cible est traduite en posture q\*, et
la politique propose K gestes en tenant compte de q\*. La seconde ligne vérifie : parmi les gestes qui se
dirigent effectivement vers la cible (𝒞\*), on exécute celui qui s'en rapproche le plus, le moins des
autres pièces, et dont la direction est le plus clairement due à la présence de la cible dans l'image
(Δ<sub>k</sub>) ; si aucun n'est assez crédible, on n'exécute rien.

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

### 5.3 Choix de la cible : une file d'attente

Le système est entièrement automatique : l'orchestrateur tient une **file d'attente** 𝒬 des pièces à
traiter et prend toujours la première. Au démarrage, les pièces présentes sont rangées selon la mission,
d'abord les non conformes (vers la poubelle), puis les conformes (vers la zone d'échange), et dans
chaque groupe de la plus proche à la plus éloignée du pied du bras b<sub>0</sub> :

$$
\mathcal{Q}_0 = \operatorname{tri}\big(\mathcal{P};\; \text{conforme}(i),\; \lVert p_i - b_0 \rVert\big),
\qquad p^\star = \text{tête}(\mathcal{Q}). \tag{6}
$$

À chaque nouvelle image de la vue globale, la file est mise à jour par appariement avec les pièces
détectées : une pièce retrouvée à moins de r<sub>a</sub> (1 à 2 cm) d'une pièce connue, de même forme et
de même couleur, est la même pièce, dont on met la position à jour (le bras peut l'avoir légèrement
déplacée) ; une pièce nouvelle est **ajoutée en fin de file** ; une pièce disparue (saisie, ou retirée à
la main) est retirée. Lorsque la vérification conduit à s'abstenir sur une pièce (section 5.7), celle-ci
est remise en fin de file plutôt que de bloquer le tri ; après trois abstentions, elle est signalée à
l'opérateur.

La consigne est écrite à partir d'un gabarit fixe (« *Trash the defective star* ») : elle n'est jamais rédigée librement. Le choix manuel de la cible ne sert qu'aux phases de
test, pour contrôler chaque situation une par une.

**Réalisation.** La file est tenue par la caméra du dessus, seule source de vérité : à chaque tour, les pièces sont
segmentées (écart à la photo de la cellule vide, séparées par teinte quand elles se touchent, contour affiné par la couleur
de la pièce), puis jugées. Une pièce est conforme si sa famille de couleur (orange, jaune, vert, rouge), son contour (rond,
triangle ou étoile ; un cercle et un hexagone ne se distinguent pas à 25 pixels de large, la couleur les départage) et son aire
en mm² (contour posé sur le plan du dessus de la pièce, caméra calibrée) concordent avec la forme annoncée, à ±20 % près.
Les aires de référence sont mesurées sur 326 épisodes et dispersées de ±8 % seulement : cercle 527, hexagone 458,
étoile 332, triangle 322 mm². Sur les épisodes à une pièce, 59/60, 55/60, 62/63 et 59/64 pièces sont reconnues conformes, les
autres tombant à tort en « non conforme », soit environ 5 % de pièces conformes envoyées à la poubelle. Les pièces défectueuses
seront réglées avec les photos prévues. L'ordre est celui de la distance au pied du bras ; une pièce échouée deux fois (à
3 cm près) est abandonnée.

### 5.4 Traducteur de coordonnées

La politique ne connaît pas les centimètres de la table, mais elle lit à chaque instant les angles de ses
propres moteurs. Le traducteur ĝ convertit une position sur la table en **posture de saisie** : la
posture que le bras adopte lorsqu'il saisit une pièce posée à cet endroit. Il est appris sur des paires
(position, posture de saisie) :

$$
\hat g = \arg\min_{g \in \mathcal{G}} \sum_{j=1}^{M} \big\lVert W\big(g(p_j) - q^{\text{s}}_j\big) \big\rVert^2 . \tag{7}
$$

Les paires proviennent de deux sources. (i) **Les démonstrations** : la position de la pièce est mesurée
sur la première image, et la posture de saisie q<sup>s</sup><sub>j</sub> est relevée à l'instant où la
pince se ferme sur la pièce, détecté automatiquement (éq. 23). (ii) **Une calibration complémentaire** :
la pince est posée à la main sur 15 à 20 croisements du quadrillage répartis sur toute la zone, coins
compris, **toujours à la même hauteur et avec la même orientation** ; sans cette contrainte, une même
position peut être atteinte par plusieurs postures et la correspondance n'est pas une fonction.

La famille 𝒢 est un polynôme de degré 2 ou 3 en (x, y), choix validé expérimentalement (section 6.3).
La matrice diagonale W donne du poids à la base, à l'épaule, au coude et à la flexion du poignet ; la
rotation du poignet est exclue, car elle dépend de l'orientation de la pièce et non de sa position. La
**posture cible** transmise à la politique est alors

$$
q^\star = \hat g(p^\star) \in \mathbb{R}^4 . \tag{8}
$$

Le traducteur est une *rétro-ingénierie du bras par les données* : c'est le bras, à travers les
démonstrations, qui nous enseigne sa géométrie. Il remplace le repère cartésien de la pince dont
disposent ITPS et OmniGuide. Construit sur des angles de moteurs déjà enregistrés, il reste valable aussi
longtemps que la calibration du bras (versionnée) et la position du pied du bras sur le tapis ne changent
pas ; les caméras peuvent bouger, puisque la position des pièces est recalculée à chaque séance par les
marqueurs. Pour les enregistrements antérieurs aux marqueurs, la conversion en centimètres se fait une
fois par montage, à partir de quatre points connus du tapis repérés à la main.

### 5.5 Conditionner la politique sur la posture cible

**L'entrée.** La posture cible est ajoutée à l'état du robot donné à la politique :

$$
\bar q_t = \big[\, q_t \;;\; q^\star \,\big] \in \mathbb{R}^{6+4} . \tag{9}
$$

La politique reçoit ainsi, en plus de « où je suis », « où je dois aller pour saisir ». SmolVLA accepte
jusqu'à 32 valeurs d'état, complétées par des zéros, et la couche qui projette l'état (`state_proj`) est
entraînée dans notre recette même lorsque la vision est gelée (vérifié dans LeRobot 0.6.1) : l'ajout ne
demande aucune modification de l'architecture, seulement un réentraînement.

**Les postures cibles d'entraînement.** Pour chaque démonstration j, la posture de saisie réelle
q<sup>s</sup><sub>j</sub> est connue grâce au signal de la pince ; c'est un but déduit a posteriori, comme
dans HER [20]. Elle est ajoutée à toutes les images de l'épisode. Pour que la politique tolère les
erreurs du traducteur à l'exécution, une fraction η des épisodes reçoit plutôt la posture prédite :

$$
q^\star_j =
\begin{cases}
q^{\text{s}}_j & \text{avec une probabilité } 1 - \eta, \\
\hat g(p_j) & \text{avec une probabilité } \eta .
\end{cases} \tag{10}
$$

**Rendre la cible indispensable.** Avec une seule pièce dans la scène, l'image suffit à trouver la
cible, et rien n'oblige la politique à lire q\* : elle pourrait l'ignorer. Il faut des scènes où *seule*
la posture cible désigne la pièce à prendre : (i) des démonstrations à plusieurs pièces (pièces collées,
empilées ou séparées) ; (ii) des **distracteurs ajoutés** aux démonstrations existantes, en collant sur
les trois vues des pièces prises dans d'autres épisodes. Une pièce collée ne doit pas apparaître
par-dessus le bras : on ne la colle que sur les images où la région du bras Ω<sub>bras</sub>(t) ne
recouvre pas la région collée Ω<sub>colle</sub>,

$$
\Omega_{\text{colle}} \cap \Omega_{\text{bras}}(t) = \varnothing , \tag{11}
$$

ce que l'on vérifie par différence avec l'image de la zone vide.

### 5.6 Propositions de la politique

SmolVLA construit un paquet en partant d'un bruit gaussien qu'il transforme progressivement, en suivant
un champ de vitesse appris v<sub>θ</sub>, en N = 10 pas d'Euler :

$$
A^{(0)} = \varepsilon \sim \mathcal{N}(0, I), \qquad
A^{(i+1)} = A^{(i)} + \tfrac{1}{N}\, v_\theta\big(A^{(i)}, \tau_i \,\big|\, o_t, \bar q_t\big), \qquad
A = A^{(N)} =: \pi_\theta(o_t, \bar q_t, \varepsilon). \tag{12}
$$

Le geste dépend du tirage ε ; nous avons vérifié dans LeRobot 0.6.1 que ce tirage peut être imposé. On
tire K bruits (4 à 8 suffisent, puisqu'il ne s'agit plus de chercher la cible mais de vérifier) et on les
utilise deux fois :

$$
A_k = \pi_\theta(o_t, \bar q_t, \varepsilon_k), \qquad \tilde A_k = \pi_\theta(\tilde o_t, \bar q_t, \varepsilon_k), \qquad k = 1, \dots, K, \tag{13}
$$

où õ<sub>t</sub> est l'observation dans laquelle la cible a été effacée de l'image, la posture cible
restant la même :

$$
\tilde o_t = \mathcal{E}(o_t, p^\star), \qquad
\mathcal{E}(o, p^\star)[u, v] =
\begin{cases}
I_{\text{vide}}[u, v] & \text{si } (u, v) \in \Omega(p^\star), \\
o[u, v] & \text{sinon,}
\end{cases} \tag{14}
$$

avec Ω(p\*) l'ensemble des pixels de la cible dans chaque vue et I<sub>vide</sub> l'image de la zone vide,
prise par les caméras au début de la séance. Les 2K calculs sont regroupés en un seul lot. La politique
part toujours de la position de repos ou de l'état atteint par ses propres paquets précédents.

### 5.7 Vérification

**Progression vers une pièce.** Juger un paquet sur sa seule posture finale le pénaliserait injustement
au début du mouvement. Nous mesurons le rapprochement maximal atteint au cours du paquet :

$$
\rho_k(p) = d_W\big(q_t, \hat g(p)\big) - \min_{1 \le h \le H} d_W\big(q_h(A_k), \hat g(p)\big),
\qquad d_W(a, b) = \lVert W(a - b) \rVert , \tag{15}
$$

et nous comparons la progression vers la cible à la plus forte progression vers une autre pièce :

$$
s^{\text{c}}_k = \rho_k(p^\star) - \lambda \max_{p_j \ne p^\star} \rho_k(p_j). \tag{16}
$$

**Destination.** Chaque proposition est attribuée à la pièce vers laquelle elle progresse le plus ;
seules celles qui visent la cible sont retenues :

$$
\delta_k = \arg\max_{p \in \mathcal{P}} \rho_k(p), \qquad
\mathcal{C}^\star = \{\, k : \delta_k = p^\star \text{ et } \rho_k(p^\star) > 0 \,\}. \tag{17}
$$

Avec une politique conditionnée, toutes les propositions devraient appartenir à 𝒞\* ; une proposition qui
n'y appartient pas signale que la politique n'a pas suivi la posture cible.

**Utilise-t-elle l'image ?** Une politique conditionnée pourrait apprendre à suivre q\* sans regarder
l'image. On compare donc la progression avec et sans la cible dans l'image, pour un même tirage :

$$
\Delta_k = \rho_k(p^\star) - \tilde\rho_k(p^\star), \tag{18}
$$

où ρ̃<sub>k</sub> est calculée sur Ã<sub>k</sub>. Un Δ<sub>k</sub> positif indique que la vue de la pièce
contribue au geste, ce qui est nécessaire pour ajuster la saisie à sa position exacte. Le score final est
s<sub>k</sub> = s<sup>c</sup><sub>k</sub> + β Δ<sub>k</sub>.

**Décider ou s'abstenir.** En robotique, refuser un mauvais mouvement compte autant que produire un bon
mouvement :

$$
\kappa = \frac{|\mathcal{C}^\star|}{K}, \qquad
\text{décision} =
\begin{cases}
\text{exécuter } A_{k^\star} & \text{si } \kappa \ge \kappa_{\min}, \\
\text{tirer } K \text{ nouvelles propositions} & \text{si } 0 < \kappa < \kappa_{\min}, \\
\text{s'abstenir} & \text{si } \mathcal{C}^\star = \varnothing \text{ après } K_{\max} \text{ tirages.}
\end{cases} \tag{19}
$$

κ est la part des propositions qui visent la cible, κ<sub>min</sub> un seuil (par exemple 0,75) et
K<sub>max</sub> le nombre maximal de propositions. En cas d'abstention, l'orchestrateur renforce le
masquage, passe à une autre pièce, ou demande l'intervention de l'opérateur.

### 5.8 Masquage sélectif

Le masquage [7] réduit les distracteurs que la politique voit. On efface les pièces éloignées de la cible
et on conserve celles qui en sont trop proches, dont l'effacement altérerait la cible :

$$
o^{\text{m}}_t = \mathcal{E}\Big(o_t,\; \{ p_j \in \mathcal{P} : p_j \ne p^\star,\; d(p_j, p^\star) > r \}\Big), \tag{20}
$$

où d est la distance entre les contours des deux pièces et r une marge de quelques millimètres. Toute la
suite s'applique en remplaçant o<sub>t</sub> par o<sup>m</sup><sub>t</sub>. Pour les pièces collées, une
variante atténue la voisine au lieu de l'effacer :

$$
o^{\alpha}_t[u, v] = (1 - \alpha)\, o_t[u, v] + \alpha\, I_{\text{vide}}[u, v], \qquad (u, v) \in \Omega(p_j),\; \alpha \in [0, 1]. \tag{21}
$$

Pour les pièces superposées, la cible est la pièce du dessus, et la posture cible suffit à la désigner.

**Quand le masquage suffit.** Lorsque toutes les autres pièces sont assez éloignées pour être effacées,
l'observation masquée ne contient plus qu'une pièce, comme pendant l'entraînement : la désignation est
alors résolue **sans posture cible**, et même avec le modèle v1, à condition que l'effacement porte sur
**les trois vues**. Le premier essai (section 6.4) montre en effet qu'effacer une pièce de la seule vue
globale ne modifie pas les propositions, les vues latérales la montrant toujours ; il faut donc localiser
chaque pièce dans chaque vue. La posture cible devient indispensable dans les cas où l'effacement n'est
pas possible : pièces collées ou empilées, et pièces identiques proches l'une de l'autre.

| Situation | Mécanisme qui désigne la cible | Réentraînement nécessaire pour la désignation |
|---|---|---|
| Pièces séparées, même identiques | masquage sur les trois vues | non |
| Pièces collées, empilées, identiques et proches | posture cible (9) | oui |

*Tableau 4. Le masquage et la posture cible se partagent les scènes.*

Le réentraînement de la v2 est par ailleurs nécessaire pour une autre raison (nouveau montage de
caméras, positions extrêmes, section 8) ; y ajouter la posture cible n'en augmente pas le coût.

### 5.9 Sécurité et contrôle en boucle fermée

**Ce que la politique voit et ce qui existe.** Les pièces effacées de l'image restent sur la table.
L'orchestrateur conserve la **scène réelle** et rejette toute proposition dont le trajet passe trop près
d'une pièce non ciblée, à l'aide d'une correspondance inverse f̂ (posture → position sur la table)
apprise sur les mêmes données que ĝ, puis remplacée par une mesure dès que le contrôle stéréo est en
place.

**Contrôle en boucle fermée par stéréovision.** La vue globale ne donne pas la hauteur de la pince ; les
deux caméras latérales, qui la voient sous deux angles, la donnent. Chaque caméra est calibrée une fois
(paramètres internes, à partir de photos des marqueurs ArUco ou d'un damier), et sa position par rapport
au tapis est recalculée à chaque séance grâce aux marqueurs. La position 3D de la pince est obtenue par
triangulation. Après chaque paquet, l'orchestrateur vérifie que la pince s'est rapprochée de la cible ;
sinon, il interrompt le paquet et relance une décision. La même mesure surveille la hauteur de la pince,
comme en asservissement visuel [18].

### 5.10 Correction bornée (dernier recours)

Lorsque la meilleure proposition vise la cible avec un léger décalage, l'orchestrateur peut la corriger
dans des limites strictes :

$$
A'_{k^\star}[h] = A_{k^\star}[h] + \frac{h}{H}\, \operatorname{clip}\big( W(q^\star - q_H(A_{k^\star})),\, -c,\, c \big), \qquad h = 1, \dots, H. \tag{22}
$$

La correction est répartie le long du paquet et plafonnée à c degrés par articulation, pour ne pas sortir
la politique de ce qu'elle a l'habitude de produire. Elle n'est évaluée qu'en dernier.

### 5.11 Exécution et dépose

La proposition retenue (3) est exécutée, puis la procédure recommence sur la nouvelle observation
(commande à horizon glissant). La saisie est détectée sur le moteur de la pince : lorsque la fermeture
commandée dépasse un seuil mais que la position mesurée reste en deçà de la fermeture complète, un objet
est tenu :

$$
\text{saisie} \iff q^{\text{pince}}_{\text{cmd}} < \kappa_p \;\;\text{et}\;\; q^{\text{pince}}_{\text{mes}} - q^{\text{pince}}_{\text{cmd}} > \eta_p . \tag{23}
$$

Sur nos démonstrations, ce signal est net (κ<sub>p</sub> = 8, η<sub>p</sub> = 3) : la pièce tenue maintient
un écart de 12 à 16 unités pendant toute la saisie. La politique est alors interrompue et un trajet
enregistré une fois au bras meneur est rejoué vers la poubelle ou vers une case de la zone d'échange :
dépose répétable, case connue exactement, ce que le Stäubli exige.

Une première version de ces trajets est tirée des démonstrations elles-mêmes, qui en contiennent un chacune. Pour
chaque case d'une grille posée sur la zone d'échange, on garde le trajet qui lâche la pièce le plus près du centre de
la case (bout de pince par cinématique directe), sans saut de plus de 8° entre deux ordres. Le trajet commence à la
posture de saisie de sa propre démonstration. Au départ, l'écart avec la posture réelle du bras, Δ = q<sub>t₀</sub> − a<sub>0</sub>,
est donc ajouté aux ordres puis s'efface linéairement en 15 pas (0,5 s) : a'<sub>k</sub> = a<sub>k</sub> + max(0, 1 − k/15) Δ.
Avec une grille 2 × 2 et les 246 démonstrations v2, les quatre cases sont atteintes à 2 à 5 mm près.

### 5.12 Algorithme

**Algorithme 1. Une décision de 3-Monkeys.**

> **Entrées :** politique π<sub>θ</sub> entraînée avec la posture cible, observation o<sub>t</sub>,
> image de la zone vide I<sub>vide</sub>, traducteur ĝ, paramètres K, K<sub>max</sub>, κ<sub>min</sub>,
> λ, β, W, r.
> **Sortie :** paquet d'actions A<sub>t</sub>, ou abstention.
>
> 1. 𝒫, conformité ← perception(o<sub>t</sub>), éq. (4) et (5)
> 2. p\* ← choix de la cible, éq. (6)
> 3. q\* ← ĝ(p\*), éq. (8) ; état augmenté q̄<sub>t</sub> = [q<sub>t</sub> ; q\*], éq. (9)
> 4. o<sub>t</sub> ← masquage sélectif, éq. (20)
> 5. õ<sub>t</sub> ← effacement de la cible, éq. (14)
> 6. tirer ε<sub>1</sub>, …, ε<sub>K</sub> ; calculer en **un seul lot** A<sub>k</sub> et Ã<sub>k</sub>,
>    éq. (13)
> 7. progressions, destinations et influence de l'image, éq. (15) à (18)
> 8. décision (19) : exécuter, tirer de nouvelles propositions, ou s'abstenir
> 9. correction bornée éventuelle, éq. (22)
> 10. contrôle de sécurité sur la scène réelle ; exécution ; vérification en boucle fermée (5.9)
>
> Au paquet suivant, recommencer en 1. Si (23) est vérifiée, interrompre la politique et rejouer la
> dépose.

---

## 6. Analyse

### 6.1 Combien de propositions ?

Soit f\* la probabilité qu'une proposition prise au hasard se dirige vers la cible. Si les K tirages sont
indépendants, la probabilité qu'au moins l'un d'eux le fasse est

$$
\Pr(\text{au moins une proposition vers la cible}) = 1 - (1 - f^\star)^K . \tag{24}
$$

Une politique qui suit la posture cible doit avoir f\* proche de 1 : quelques propositions suffisent, et
leur rôle est de vérifier. Si l'entraînement échoue à lui apprendre la cible, f\* retombe à la valeur d'une
politique non conditionnée, que notre premier essai suggère très faible (section 6.4) ; la règle (19)
conduit alors à s'abstenir plutôt qu'à exécuter un mauvais geste.

### 6.2 Coût de calcul

Nous avons mesuré le temps d'un appel à la politique pour plusieurs tailles de lot B sur une carte
RTX 4060 portable de 8 Go (tableau 5). Un ajustement par moindres carrés donne

$$
T(B) \approx 800~\text{ms} + 40~\text{ms} \times B . \tag{25}
$$

La partie fixe (environ 800 ms) correspond au traitement des images et de la consigne ; chaque
proposition supplémentaire ne coûte qu'environ 40 ms, car la carte les calcule en parallèle. Avec K = 4
et le contraste, soit B = 8, une décision prend environ 1,1 s, en deçà des 1,67 s que dure un paquet ; avec
l'exécution asynchrone de [9], le bras n'a pas à attendre. Ajouter 4 valeurs à l'état ne change pas ce
coût. La mémoire graphique maximale est de 1,6 Go. Sur processeur, un seul appel prend environ 47 s.

| B | Usage | Temps mesuré |
|---:|---|---:|
| 1 | politique seule | 828 ms |
| 2 | contraste sur un tirage | 908 ms |
| 8 | K = 4 avec contraste | 1 090 ms |
| 16 | K = 8 avec contraste | 1 446 ms |

*Tableau 5. Temps d'un appel à SmolVLA selon la taille du lot (RTX 4060 portable, 8 Go). Mesures
réalisées avec des images aléatoires : elles portent sur la vitesse, pas sur la qualité des gestes.*

### 6.3 Validation hors ligne du traducteur

Nous avons vérifié que le traducteur ĝ peut être appris à partir des démonstrations existantes et qu'il
distingue des positions voisines. Pour chaque épisode, la position de la pièce est mesurée en pixels sur
la première image de la vue globale (par différence avec la dernière image, où la zone d'alimentation est
vide, ou par sa couleur), et la posture de saisie est relevée par le critère (23). Les épisodes du
cercle, filmés avec un autre montage, sont analysés à part. La validation la plus exigeante cache à chaque
fois **toutes** les démonstrations d'une des neuf positions et prédit leur posture à partir des huit
autres : elle mesure la capacité à traiter une position jamais vue.

| Jeu | Épisodes utilisables | Erreur base | Erreur épaule | Erreur coude | Écart base entre positions voisines | Dispersion base à position fixe |
|---|---:|---:|---:|---:|---:|---:|
| Cercle (montage homogène) | 73 / 92 | **1,7°** | 6,2° | 9,0° | 7,9° | 1,5° |
| Hexagone, étoile, triangle | 279 / 298 | 4,1° | 10,7° | 15,3° | 6,4° | 6,0° |

*Tableau 6. Erreur moyenne absolue du traducteur (polynôme de degré 3) sur des positions jamais vues,
comparée à l'écart réel entre les postures de deux positions voisines et à la variabilité des
démonstrations pour une même position. Rotation du poignet exclue.*

**Montage v2, repère des marqueurs.** Sur les enregistrements v2 (hexagone, étoile, triangle : 182 saisies), la
position de la pièce est mesurée en mètres dans le repère de l'ArUco 0, par la caméra du dessus calibrée. Elle est
contrôlée par le bout de la pince à l'instant de la saisie (cinématique directe, section 7), et remplacée par lui en cas
de désaccord de plus de 3 cm. Les 182 saisies sont regroupées en neuf zones du tapis, et chaque zone est prédite à
partir des huit autres :

| Degré | Base | Épaule | Coude | Flexion du poignet |
|---|---:|---:|---:|---:|
| 2 | **2,0°** | **4,4°** | **6,7°** | 7,8° |
| 3 | 2,5° | 8,8° | 10,7° | 10,4° |
| Écart entre deux positions à 3 cm | 6,5° | 10 à 11° | 15° | 5 à 7° |

*Tableau 6 bis. Erreur moyenne absolue du traducteur v2 sur des zones jamais vues.*

Le degré 2 l'emporte : les pièces n'occupent que la zone d'alimentation (20 × 13 cm), et le degré 3 y extrapole
mal. La base, l'épaule et le coude distinguent deux pièces voisines ; la flexion du poignet, non : elle dépend surtout
de l'opérateur. Le traducteur retenu (`calibration/traducteur_v2.json`) est ajusté sur les seuls épisodes
d'entraînement.

Trois enseignements. **(i)** Sur un jeu homogène (le cercle), l'erreur sur la base (1,7°) est près de
cinq fois plus petite que l'écart entre deux positions voisines (7,9°) : la posture cible désigne sans
ambiguïté une pièce parmi ses voisines, même sur une position jamais vue. **(ii)** Sur les trois autres
formes, l'erreur (4,1°) reste inférieure à l'écart entre voisines (6,4°), mais de peu ; elle est limitée
par la variabilité des démonstrations elles-mêmes (6,0° pour une même position, contre 1,5° pour le
cercle), que la calibration à hauteur et orientation fixes et les nouveaux enregistrements visent à
réduire. **(iii)** Un polynôme de degré 2 ou 3 généralise mieux qu'une moyenne des plus proches voisins
sur les positions jamais vues (1,7° contre 5,9° sur la base pour le cercle). L'épaule et le coude sont
plus incertains que la base, ce qui rend la désignation plus difficile pour deux pièces situées dans la
même direction depuis le pied du bras.

### 6.4 Premier essai : une politique sans cible propose-t-elle plusieurs destinations ?

Avec le modèle v1, qui ne reçoit pas de posture cible, nous avons fabriqué trois scènes à deux cercles en
collant, sur les trois vues, la pièce d'une démonstration dans la scène d'une autre (même montage), puis
tiré 32 propositions depuis la posture de repos (`scripts/t8_propositions.py --test-deux`). Dans les trois
scènes, **les 32 propositions sont attribuées à la même pièce**, et effacer une pièce de la seule vue
globale ne change rien. Deux réserves limitent la portée de cet essai : le premier paquet (1,67 s) est
surtout un mouvement commun de levée et de rotation, qui n'atteint encore aucune des deux pièces (base
finale de 24° à 50° selon les scènes, écart-type de 3° à 5° entre propositions, pour des bases attendues
entre 23° et 59°), et les vues latérales montraient toujours les deux pièces. L'essai indique néanmoins que
trier les gestes d'une politique sans cible ne suffit pas, ce qui motive le conditionnement de la
section 5.5.

---

## 7. Protocole expérimental

**Hypothèse principale.** Une politique entraînée avec la posture cible (9) saisit la pièce désignée
nettement plus souvent qu'une politique entraînée sur les mêmes données sans posture cible, y compris
pour des pièces identiques.

**Expériences.** Chaque essai est classé en saisie de la bonne pièce, saisie d'une autre pièce,
abstention, ou échec. Les mêmes positions, tirées au sort et comprenant des bords et des coins, sont
utilisées pour toutes les conditions, dans un ordre alterné, sur trois types de scènes : pièces séparées,
collées, superposées.

| | Condition | Question | Statut |
|---|---|---|---|
| E0 | traducteur hors ligne | ĝ distingue-t-il des positions voisines ? | fait (section 6.3) |
| E1 | v1, une pièce seule | le geste de base fonctionne-t-il, forme par forme ? | fait, qualitatif (section 8) |
| E2 | v1, plusieurs pièces, 32 propositions | une politique sans cible propose-t-elle plusieurs destinations ? | premier essai fait (section 6.4) |
| E3 | v2 avec posture cible, une pièce seule | le conditionnement dégrade-t-il le geste de base ? | après la v2 |
| E4 | v2 avec et sans posture cible, plusieurs pièces | **la politique se sert-elle de la cible ?** (expérience décisive) | après la v2 |
| E5 | E4 avec posture prédite par ĝ au lieu de la vraie | la politique tolère-t-elle les erreurs du traducteur ? | après la v2 |
| E6 | v2 avec vérification et abstention | la vérification évite-t-elle des mauvaises saisies ? | après la v2 |
| E7 | 3-Monkeys complet, avec masquage et contrôle de sécurité | pièces collées et empilées | après la v2 |

*Tableau 7. Expériences prévues.*

**Carte de compétences.** Le taux de réussite par position, comparé à la couverture des démonstrations,
distingue deux échecs : la politique a-t-elle visé la mauvaise pièce, ou ne sait-elle pas atteindre cette
position ?

**Incertitude.** Avec dix essais par condition, un taux observé ρ̂ = r/n est très incertain. Nous
rapportons l'intervalle de Wilson [11] à 95 % :

$$
\frac{\hat\rho + \frac{z^2}{2n} \pm z \sqrt{\frac{\hat\rho (1 - \hat\rho)}{n} + \frac{z^2}{4 n^2}}}{1 + \frac{z^2}{n}},
\qquad z = 1{,}96, \tag{26}
$$

qui reste informatif aux extrêmes : un résultat de 10 sur 10 correspond à un taux réel compris entre 72 et
100 %. Nous ne concluons qu'aux écarts qui dépassent ces intervalles.

**Instrumentation des essais.** Chaque essai sur le bras est enregistré dans un fichier Rerun [21] :
à chaque pas de contrôle, la posture mesurée, l'ordre envoyé, la durée du pas et, un pas sur trois, les
images ; à chaque bloc calculé par la politique, les 50 ordres prévus, sous deux formes : la valeur prévue
de chaque articulation aux pas où elle sera jouée, et le trajet prévu du bout de la pince en 3D, par la
cinématique directe du URDF dans le repère des marqueurs. Le bras est placé dans ce repère par la pose du pied
et les décalages de zéro des articulations ajustés sur 181 saisies (`calibration/twin/arm_base.json`). Sur
trois postures, le bout de pince calculé coïncide à moins de 1 mm avec celui du jumeau MuJoCo. Un essai raté
se relit donc ainsi : la politique a-t-elle prévu un trajet vers la pièce que le bras n'a pas suivi
(exécution), ou un trajet à côté (perception) ? Le temps de calcul de chaque bloc et le saut entre deux blocs
s'y lisent directement. Le fichier porte le résultat de l'essai dans son nom.

---

## 8. Données de la v2

**Constat sur la v1 (E1, 16 octobre).** Testée sur le bras avec une seule pièce, la v1 dépose
correctement dans la zone d'échange mais localise mal la pièce : la pince part souvent à côté et il faut
de l'ordre de dix tentatives avant la prise. Le recalage des caméras mesurait au même moment un décalage
de 25 à 40 pixels et une rotation de 3 à 4° de la vue globale par rapport aux images d'entraînement. Les
caméras ne pouvant pas être fixées durablement (salle de classe), la v2 est enregistrée entièrement dans
un nouveau montage, avec des variations de position des caméras entre blocs d'épisodes pour que la
politique tolère un montage qui n'est jamais exactement le même d'une séance à l'autre.

| Enregistrement | Épisodes | Rôle |
|---|---:|---|
| Hexagone, étoile, triangle, cercle | 60 chacun | pièce seule, posée partout, coins compris |
| Pièces non conformes (un seul jeu, consigne « defective piece ») | 40 | saisir une pièce plus grande ou plus petite |
| Plusieurs pièces | 4 × 5 | pièce posée sur une autre : la cible doit être lue ; les pièces côte à côte sont collées dans les images, éq. (11) |
| Distracteurs ajoutés | à volonté | pièces collées dans les images des démonstrations, éq. (11) |

*Tableau 8. Données de la v2. Les postures cibles de tous les épisodes sont déduites du signal de la
pince, éq. (10).*

**Mise en forme pour l'entraînement.** Chaque épisode est coupé dix images après la saisie : au-delà, le bras suit
un trajet rejoué (section 5.11) et non la politique. Les épisodes sans saisie sont écartés. Deux jeux sont écrits à
partir des mêmes épisodes et de la même coupe : l'un avec l'état augmenté (9), l'autre avec l'état seul. Ils servent à
entraîner les deux politiques de l'expérience E4. Dans le premier, η = 25 % des épisodes d'entraînement, tirés une
fois pour toutes, reçoivent la posture prédite par ĝ au lieu de la vraie, éq. (10). Le jeu de test reçoit toujours la
vraie posture. Sur l'hexagone, la coupe ramène 19 792 images à 10 530.
SmolVLA complète l'état par des zéros jusqu'à 32 valeurs, quelle que soit la forme annoncée par sa configuration (6 valeurs pour
`smolvla_base`). L'entraînement sur l'état augmenté est vérifié (la couche `state_proj` reçoit les 10 valeurs). À
l'exécution, en revanche, l'état augmenté doit être construit par notre boucle : la boucle standard de LeRobot ne
transmettrait que les 6 valeurs du bras, et la cible deviendrait silencieusement un vecteur nul.

**Contrôle des démonstrations avant l'entraînement.** Chaque épisode est vérifié à partir de ses seules
valeurs articulaires et horodatages : images perdues (trous dans les horodatages), absence de saisie
(signal de la pince, éq. (10)), saut de plus de 25° d'une articulation du leader entre deux images (une main
ne va pas aussi vite : défaut de lecture du bras ou du bus), attente de plus de 3 s avant le premier
mouvement, durée hors de [0,5 ; 1,6] fois la médiane du jeu. Ces mesures sont écrites comme propriétés des
fichiers Rerun des épisodes. Un serveur de catalogue local [21] les indexe, et la liste des épisodes à revoir
est obtenue par une requête sur ce catalogue, sur tous les jeux à la fois. Le même catalogue ouvre n'importe
quel épisode dans le visualiseur, et le jumeau peut en rejouer les ordres à côté du vrai bras pour mesurer
l'écart entre simulation et réalité.

---

## 9. Discussion et limites

**Nouveauté.** Le conditionnement par un but, sa déduction a posteriori, le guidage vers un point, la
sélection, le contraste, le masquage et la boucle fermée sont empruntés. Notre contribution est leur
assemblage pour désigner une instance parmi des pièces identiques, et le traducteur appris sur les
démonstrations, qui exprime la cible dans la langue de la politique sans capteur de profondeur.

**La politique peut ignorer la cible.** C'est le risque principal : si les scènes où la cible est
indispensable sont trop rares, la politique peut continuer à se fier à l'image seule. L'expérience E4 le
mesure directement ; la réponse est d'augmenter la part de scènes à plusieurs pièces, réelles ou
fabriquées.

**La politique peut ignorer l'image.** Le risque inverse : suivre q\* sans regarder où est réellement la
pièce, et la manquer de quelques centimètres. Le contraste (18) le détecte, et la variante (10), qui
entraîne avec des postures prédites et donc imparfaites, oblige la politique à corriger avec l'image.

**Positions jamais vues.** Une politique conditionnée ne connaît que les buts vus à l'entraînement [16].
Les nouveaux enregistrements couvrent les positions extrêmes, et le traducteur, de forme régulière,
généralise mieux que la politique (section 6.3).

**Distracteurs fabriqués.** Une pièce collée dans une image peut présenter des ombres ou des bords
incohérents ; la condition (11) évite le défaut le plus grave (une pièce par-dessus le bras), mais pas
tous. La part de scènes réelles à plusieurs pièces reste nécessaire.

**Objets superposés.** L'effacement d'un objet partiellement caché est mal défini ; nous visons la pièce
du dessus, désignée par sa posture cible.

---

### 9.1 Banc d'essai virtuel et diagnostic des commandes (20 octobre)

Un banc local, `so101 sim`, utilise MuJoCo 3.16.0 et le modèle SO-101 de The Robot Studio, révision
`a758567c3978dfeefe282ede0500085a48fe8f78` ([source et conventions](https://github.com/TheRobotStudio/SO-ARM100/tree/a758567c3978dfeefe282ede0500085a48fe8f78/Simulation/SO101),
[API Python MuJoCo](https://mujoco.readthedocs.io/en/stable/python.html)). Le modèle et les maillages sont
téléchargés explicitement et contrôlés par empreinte, conservés hors Git. L'interface HTTP écoute
seulement sur `127.0.0.1` ; aucun objet matériel LeRobot n'est créé.

**Conversion.** Les cinq angles du bras sont convertis de degrés en radians, avec la convention de
zéro au milieu de la plage, commune au modèle `new_calib` et au calcul de normalisation de LeRobot
0.6.1 installé (`motors/motors_bus.py`, `_normalize`). Les limites angulaires de simulation sont tirées
des plages de la calibration versionnée : demi-amplitude = (range_max − range_min) × π / 4095. La
pince 0–100 est convertie linéairement vers la plage de sa charnière MJCF, séparément des autres
articulations. La documentation du modèle prévient que cette conversion n'est pas déjà faite dans
le fichier fourni. La convention ne garantit pas l'identité géométrique avec notre unité : les zéros
effectifs, les signes physiques et les extrémités de course de la pince nécessitent une validation.

**Deux niveaux d'évaluation.** Le banc compare d'abord des prédictions sur des observations réelles
conservées dans une banque : images, état, consigne et 50 actions démontrées. L'état cible d'un futur
modèle à dix valeurs peut être ajouté à partir de la posture de fermeture de pince. Les noms de
caméras doivent correspondre au prétraitement sauvegardé ; la banque v1 est refusée pour un modèle
dont le montage nommé est v2. Une commande complète (`--benchmark MODELE`) traite toute la banque ;
le bouton de l'interface compare un épisode entier. La référence par défaut est l'état effectivement
enregistré sur les 312 images de l'épisode 0 du cercle (10,4 s). Les prédictions utilisent ses dix
observations aux images 0, 30, …, 270 : on conserve 30 commandes jusqu'à la suivante, puis les 42
dernières commandes. Il s'agit d'un retour réel enregistré, pas de l'état résultant des commandes
précédentes. Une lacune supérieure à l'horizon du modèle est refusée. La banque dérivée actuelle
contient aussi sept observations de contrôle de l'épisode 5, soit 17 observations au total ; les
16 observations du diagnostic initial ci-dessous restent inchangées. Les métriques comptent
notamment les changements de signe de deux incréments consécutifs dépassant tous deux 0,5° (ou 0,5
point pour la pince). Les résultats et les mouvements affichables sont sauvegardés dans `outputs/simulation/`.

Une seconde possibilité donne à SmolVLA les images MuJoCo et l'état simulé, puis exécute ses paquets
sur le bras virtuel avec contacts et actionneurs de position. La scène, les trois caméras et les pièces
sont approximatives, sans ajustement photométrique, géométrique ou dynamique à la cellule ; ce mode
ne fournit donc pas une estimation validée du taux de réussite réel. Il accepte actuellement les
politiques à six valeurs d'état ; les modèles conditionnés utilisent la banque d'observations réelles.
En lecture de trajectoire, la réponse mécanique est activée par défaut mais facultative : sans elle, les angles sont imposés
directement pour ne pas masquer leur irrégularité par la dynamique du robot.

**Correction de la cellule virtuelle.** Le repère de base CAD est tourné de −90° autour de z, sans
changer les valeurs enregistrées ni la calibration réelle. L'alimentation est centrée en (−0,09 ; 0),
l'échange en (0,24 ; 0,06), la poubelle en (0,10 ; −0,18), en mètres. Le cercle est placé près du
milieu des doigts pendant la fermeture de l'épisode de référence, pas sur le repère de bout de pince
qui appartient au doigt fixe. Ces positions sont ajustées à cette référence, pas mesurées sur table.
Les enveloppes convexes des deux maillages de doigts sont désactivées au profit de boîtes distales
ajustées aux sommets CAD ; le moteur de poignet conserve sa collision. Solveur : cône elliptique,
`impratio=10`, `noslip_iterations=5`, pas de 2 ms, doigts `friction="2 .01 .001"`, `condim=4`.
Ce modèle simplifié produit une prise, un transport et un dépôt physiques de la référence : aucun
objet n'est attaché à la pince par code. Un test d'intégration local exige un levage au-delà de 6 cm
et un dépôt à moins de 4 cm du centre de l'échange. Il est ignoré si les données ou les maillages
optionnels manquent. Ce réglage sur une démonstration ne valide ni les frottements réels ni un taux
de réussite général. Les autres formes et les autres épisodes restent à valider.
Vérification locale du cycle complet : hauteur maximale de référence 9,54 cm, position finale
(0,2446 ; 0,0669 ; 0,0109) m. En lecture des commandes du modèle avec retour réel enregistré, un
tirage par réglage donne un dépôt avec bruit initial réduit de moitié, aucun dépôt avec bruit
habituel ou nul. Ces quatre essais figurent dans `outputs/simulation/cycle-complet-verifie/` ;
ils ne constituent ni une mesure statistique de réussite ni un test autonome sur images synthétiques.

**Diagnostic effectué.** Les statistiques de normalisation des sauvegardes correspondent au jeu
préparé ; les 100 551 états/actions sont finis et continus en indices d'image. Le follower enregistré
suit le mieux les commandes avec un décalage d'environ quatre images, sans pouvoir séparer acquisition,
communication et mécanique. Sur 16 observations de deux épisodes du cercle, dont un réservé au test,
trois propositions par observation donnent environ 16 inversions de l'épaule par paquet avec
`step7100`, et autant avec `step5680`. À images, état, poids et bruit identiques, passer de 10 à 30 ou
50 étapes d'intégration ne résout pas le phénomène sur les deux observations comparées.

Une ablation sur les mêmes 16 observations, un tirage par observation, multiplie le bruit initial
gaussien par 1, 0,5 ou 0 : l'épaule passe de 16,50 à 2,31 puis 0,00 inversions comptées par paquet.
L'écart absolu moyen aux cinq angles démontrés passe de 7,30° à 6,59° puis 6,48°, mais certaines
articulations de certaines observations deviennent moins précises. Cette ablation met en évidence
l'influence du bruit initial sur les oscillations finales ; elle n'établit ni une cause unique dans
l'entraînement, ni une réussite de prise. Le bruit nul est un réglage expérimental, pas un correctif
déployé sur le bras. Les scripts et résultats détaillés restent dans `outputs/diagnostic-smolvla-v1/`.

### 9.2 Diagnostic du modèle v2 régularisé — 16 novembre 2026

Modèle : Wall-E-Romo/smolvla_formes_v2_cible_reg, révision a9f33b3f065c93e8b3747d4923b8198fe6998fc6.
Poids récupérés intégralement, SHA-256 vérifié : 3c026d1a0be73704b87b9e26777a41cb52b3296945f55662cf22c33087d1490b.
Code distant analysé : 94f61d2. Aucun mouvement physique, aucun entraînement, aucun envoi.

#### Ce qui a été mesuré

17 observations réelles du jeu de test so101_formes_v2_cible_test, épisodes 0, 6, 12, 18, 24, 28 : départ et approche de la prise, cinq consignes représentées.
Deux tirages identiques entre réglages, quatre intensités du bruit de départ (1 ; 0,5 ; 0,3 ; 0), soit 136 paquets calculés avec les mêmes poids.
Les 10 valeurs d'état réellement utilisées par l'entraînement sont fournies : six articulations et quatre angles cibles. config.json annonce 6, mais les statistiques sauvegardées et le jeu de données en ont 10 ; le code v2 détecte déjà cette dimension depuis les statistiques.
Les trois caméras sont les vraies images préparées du test v2, renommées comme à l'entraînement. Aucun recours aux images de synthèse du vieux simulateur.

| Bruit | Irrégularité (seconde différence absolue moyenne, cinq angles, °) | Erreur sur les 15 premières commandes (°) | Erreur sur le paquet disponible (°) |
|---|---:|---:|---:|
| 1.0 | 2.087 | 3.41 | 8.31 |
| 0.5 | 0.626 | 2.55 | 7.53 |
| 0.3 | 0.337 | 2.44 | 7.37 |
| 0.0 | 0.087 | 2.45 | 7.24 |

À bruit 0,3, l'irrégularité baisse de 83,8 %, avec un écart au geste démontré lui aussi plus faible sur cet échantillon. Un EMA causal à 0,5 sur les cinq angles (pince inchangée), appliqué au bruit normal, donne une irrégularité de 0,804 : moins bon ici que réduire le bruit. Le retard induit par ce lissage n'a pas été testé en boucle fermée.

Ces valeurs décrivent les commandes, pas le tremblement mécanique ni un taux de réussite. Les observations suivantes restent celles de l'opérateur, pas le résultat des commandes du modèle. Le cas bruit nul n'est pas recommandé comme réglage initial : une moindre erreur moyenne ne garantit pas le bon choix de trajectoire ni la prise.

#### Dernier code d'Arnaud

Le commit 94f61d2 met le mode automatique en asynchrone avec fondu progressif. L'essai v2 isolé reste synchrone. chunk_predictor appelle predict_action_chunk sans bruit explicite : bruit standard. Le réglage 0,3 de l'ancien mode asynchrone n'est pas transmis à cette nouvelle session.

Bug reproduit dans LiveChunker : si le calcul arrive après épuisement de la file, la branche « not self.queue » reprend tout le paquet, y compris ses actions déjà dépassées. Reproduction sans bras : executed=50, paquet demandé à 15 et reçu tard ; le code joue l'action 15 puis remet executed à 16. Le filtrage des commandes périmées dans ramp_merge n'est alors pas appelé. Correction : en asynchrone, toujours passer par ramp_merge, même si la file est vide. Le patch préparé dans les résultats hors Git est vérifié par reproduction de ce cas, du premier paquet et d'un paquet entièrement périmé.

Avec 50 commandes à 30 Hz et une demande à 35 commandes restantes, le tampon est d'environ 1,17 s. Inférence mesurée après échauffement sur ce PC : médiane 0,536 s, 95e centile 0,890 s, hors acquisition/effacement réels et charge du poste. Le bug est donc conditionnel ; il n'est pas établi qu'il se produise dans les essais de l'équipe.

#### Proposition sans réentraînement

1. Vérifier le nom réellement chargé : le défaut de so101 auto est encore la sauvegarde reg_step2000, alors que le modèle indiqué par l'utilisateur est reg final.
2. Garder l'asynchrone et le fondu du dernier commit ; filtrer les actions périmées dans tous les cas.
3. Exposer le facteur de bruit dans le nouveau mode, comparer 0,5 puis 0,3 au réglage normal, sans changer les poids ni la détection de prise/dépose.
4. Mesurer avec les mêmes pièces et positions la réussite, le temps, les commandes et positions mesurées. Pas de lancement matériel sans accord et so101 check.
5. N'ajouter un faible lissage ou une limite de vitesse/accélération que si des secousses subsistent : lissage = retard, donc vérifier qu'il ne dégrade pas la prise. Ne pas lisser arbitrairement la pince ni toucher aux gains/calibrations moteur à l'aveugle.


**Correctifs intégrés le 16 novembre.** `LiveChunker` filtre maintenant les commandes périmées même
lorsque la file est vide. `so101 auto --noise-scale FACTEUR` transmet le facteur au calcul des paquets
sur le bras et au jumeau : **0,3 au premier correctif**, puis **1 par défaut après le retour opérateur** (section 9.3), valeurs finies
de 0 à 1 seulement. Le facteur multiplie le bruit initial du modèle, jamais les commandes finales.
L'asynchrone et le fondu sont conservés ; pas de lissage ajouté, de changement de poids, de gains,
de calibration, de détection de prise ou de trajet de dépose. L'essai v2 isolé (`test-model`, mode 4)
conserve son comportement ; cette option concerne le mode automatique.

Le défaut du modèle reste `reg_step2000`, choisi précédemment par l'équipe. Pour tester le modèle
final analysé, le nommer explicitement :

```powershell
so101 auto --model Wall-E-Romo/smolvla_formes_v2_cible_reg --noise-scale 0.3
```

Cette commande pilote du matériel et conserve les garde-fous et la confirmation de mouvement.
Pour revenir au bruit habituel, remplacer `0.3` par `1`. Pour le jumeau, ajouter `--jumeau`.
La validation logicielle comprend les résultats retardés/entièrement périmés, le premier paquet,
la validation du facteur, sa transmission à la session et au prédicteur. Aucun essai physique
n'a été lancé : l'effet sur la réussite de prise doit encore être mesuré avec l'accord de l'opérateur.
Validation finale sur ce PC : **519 tests réussis, 17 ignorés** (ressources optionnelles absentes).
Le vrai prédicteur de session a également produit un paquet de 50 commandes à six valeurs avec
le modèle régularisé, bruit 0,3 : résultat identique au diagnostic à graine identique (écart maximal
0), sans connexion au matériel.

**Sources et reproduction.** Modèle et configurations :
[Hugging Face, révision analysée](https://huggingface.co/Wall-E-Romo/smolvla_formes_v2_cible_reg/tree/a9f33b3f065c93e8b3747d4923b8198fe6998fc6).
Jeu de test :
[révision analysée](https://huggingface.co/datasets/Wall-E-Romo/so101_formes_v2_cible_test/tree/0d8c1add8fe5517871bbcaf4d155cf46d5712117).
Code distant : commit `94f61d2`, `scripts/rollout_v2.py` (`chunk_predictor`) et
`robot_control/auto/chunker.py` (`LiveChunker.act`). La gestion du bruit et des paquets a également
été vérifiée dans LeRobot 0.6.1 installé (`policies/smolvla/modeling_smolvla.py`). Les scripts,
mesures JSON, prédictions et patch préparé restent dans
`outputs/diagnostic-smolvla-v2-2026-11-16/`, hors Git ; aucun poids ni image ajouté à Git.


### 9.3 Retour opérateur : séparer précision, bruit et raccordement (16 novembre)

**Retour reçu après le premier correctif :** le bras semble plus fluide, mais saisit à côté de la
pièce et réussit moins bien qu'avant. Ce constat ne prouve pas que les secousses sont nécessaires
au calcul de la trajectoire. La réduction du bruit change les commandes prédites ; l'asynchrone
change aussi le moment où de nouvelles observations sont utilisées. Le gain d'irrégularité hors
ligne de la section 9.2 ne suffit donc pas pour sélectionner un réglage de production.

**Décision initiale (commit `2a53636`) :** retour à un bruit 1 par défaut. La proposition de
référence synchrone de cette section était une hypothèse, pas un essai réussi ; elle est corrigée
par le compte rendu d’Arnaud : la session qui saisissait utilisait **step2000, asynchrone, bruit 1**.
Le synchrone est seulement un contrôle éventuel, pas la référence de réussite. Le filtrage des
commandes périmées reste actif. Le réglage courant choisi ensuite est 0,8 (section 9.4).
Le mode asynchrone séparé du menu `test-model` (mode 3) garde son ancien réglage : cette modification
ne change que le mode automatique et ses options.

**Profil progressif expérimental, optionnel :** `--near-noise-scale` active une interpolation entre
`--noise-scale` loin de la posture cible et ce facteur proche. Les données brutes non normalisées
sont six articulations suivies des quatre angles cibles. Si l'état ne comporte pas dix valeurs
finies, ce mode refuse le calcul ; aucun objectif n'est inventé pour un modèle sans cible.

Soit e = max(|état[0:4] − cible[0:4]|), en degrés LeRobot. Le facteur vaut
`proche + clamp((e − 5) / 15, 0, 1) × (loin − proche)`. À e ≥ 20°, le bruit reste habituel ; à e ≤ 5°,
il vaut le facteur proche. Ces bornes sont des **choix expérimentaux non calibrés**, pas des distances
en centimètres. La rotation du poignet et la pince ne définissent pas cet écart. Il est recalculé
à chaque demande de paquet, y compris après changement de pièce ou éloignement de la cible.
Le facteur proche doit être inférieur ou égal au facteur de départ, tous deux finis entre 0 et 1.

Ce profil ne certifie pas que le bras est au-dessus de la pièce : le traducteur, la calibration et
la détection peuvent avoir une erreur. Il modifie la génération des nouveaux paquets, pas les ordres
qui sont déjà en file ; le fondu existant s'applique au recouvrement. Le rendu d'une posture cible
plus calme n'est pas une garantie de saisie. Pas de filtre des ordres, de limite de vitesse, de
changement des gains moteurs, de pince ou de trajet de dépose ajouté.

**Protocole matériel à réaliser par l'équipe, après garde-fou et accord.** Nommer le même modèle
explicitement et garder les mêmes caméras, éclairage, pièce et position. Pour chaque paire de
conditions, alterner l'ordre A/B puis B/A, sur trois positions et plusieurs répétitions. Confirmer
visuellement la prise et le dépôt : le seul verdict automatique de la pince n'est pas une vérité
terrain. Noter : condition, modèle, position, prise du premier coup, décalage visible, temps et
secousses. Le fichier `robot_control_data/auto/state.json` conserve les réglages de la session réelle
en cours (`settings`) ; il est remplacé aux sessions suivantes, ce n'est pas un historique d'essais.

```powershell
# Référence observée qui saisissait : même step2000, asynchrone, bruit habituel.
so101 auto --model Wall-E-Romo/smolvla_formes_v2_cible_reg_step2000 --inference async --noise-scale 1

# Seule différence : réduction légère du bruit à 0,8, demandée par l'équipe.
so101 auto --model Wall-E-Romo/smolvla_formes_v2_cible_reg_step2000 --inference async --noise-scale 0.8

# Contrôle éventuel uniquement, sans réussite synchrone établie.
so101 auto --model Wall-E-Romo/smolvla_formes_v2_cible_reg_step2000 --inference sync --noise-scale 1
```

Ces commandes utilisent le vrai bras, sans contourner les confirmations. Ajouter `--jumeau` les
applique au jumeau, dont les images synthétiques et le modèle de prise ne valident pas le succès réel.
Une régression de précision impose de revenir à la référence, pas d'augmenter automatiquement le
lissage. La documentation des modes reste séparée du futur protocole TCP/IP et de la validation
visuelle des pièces : aucun changement de ces fonctions dans cette étape.

**Validation hors matériel :** régressions du facteur constant, interpolation, cible absente,
valeurs invalides, changement de cible, valeurs de poignet/pince ignorées pour la proximité, passage
des options à la session et au jumeau, et facteur effectif transmis au prédicteur. Les poids et
calibrations ne sont pas modifiés. Les résultats sur les observations enregistrées restent des
comparaisons de commandes avec retour humain enregistré ; pas une preuve de réussite en boucle fermée.

**Comparaison hors ligne du profil progressif.** Même modèle final régularisé, mêmes 17 observations
et deux mêmes graines par observation que dans le diagnostic précédent ; 34 paquets supplémentaires.
Les cibles sont celles enregistrées du jeu de test, pas celles du traducteur réel. Le profil laisse
10 observations à bruit 1, en place 4 à bruit 0,3 et interpole les 3 autres.

| Condition | Irrégularité des cinq angles (°) | Erreur sur les 15 premières commandes (°) |
|---|---:|---:|
| Bruit habituel 1 | 2,087 | 3,41 |
| Bruit constant 0,5 | 0,626 | 2,55 |
| Bruit constant 0,3 | 0,337 | 2,44 |
| Profil progressif 1 → 0,3 | 1,562 | 3,25 |

Cette comparaison ne contredit pas le retour opérateur : une erreur moyenne sur les gestes humains
peut baisser sans que les prises du modèle en boucle fermée s'améliorent. Le profil progressif est
préparé pour un essai contrôlé, pas sélectionné comme solution validée. Résultats et prédictions :
`outputs/diagnostic-smolvla-v2-2026-11-16/progressive-analysis.json` et `progressive-predictions.npz`,
hors Git. Suite de tests : **525 réussis, 17 ignorés**, avec les fonctions de calcul et de propagation
des réglages vérifiées sans bras. Le profil continu est recalculé selon la posture ; il ne dépend
pas d'un nombre de secondes écoulées.

### 9.4 Référence corrigée et réduction légère à 0,8 (16 novembre)

Le compte rendu transmis par Claude sur le PC d'Arnaud précise les fichiers de session : la
session de 14:36–14:46, commit `94f61d2`, utilisait **`reg_step2000`, asynchrone, bruit natif 1**,
avec un état indiquant une pièce déposée et deux jetées. Les essais synchrones précédents ont été
arrêtés ou ont planté. La session de 15:43 utilise encore step2000/asynchrone/1, sans profil progressif.
Ces observations viennent du compte rendu fourni par l'équipe ; les fichiers de ce PC ne sont pas
présents sur celui de Tim. Elles corrigent la référence synchrone proposée précédemment dans 9.3.

À la demande de l'équipe, le mode automatique adopte **0,8 par défaut**, sur le bras et dans le
jumeau : même modèle step2000, même asynchrone, même fondu, même filtrage des commandes périmées.
Le bruit initial est multiplié par 0,8 ; les ordres, vitesses et poids ne sont pas multipliés par 0,8.
Le profil progressif reste **désactivé**, et les facteurs 0,3 ou 0,5 ne sont pas imposés. `--noise-scale 1`
retrouve la référence observée. **0,8 est un compromis demandé à essayer, pas une amélioration de
prise démontrée.** Comparer 1 contre 0,8 sur la même pièce aux mêmes positions avant de le retenir.

Les correctifs d'Arnaud (`6849c0b` à `495cb41`) sont conservés : les contours de trop faible solidité
(câbles) sont exclus, les étoiles sont ignorées par défaut durant les tests et réactivables avec
`--etoiles`. Ce contournement exclut aussi de vraies étoiles ; ce n'est pas une solution générale
à la reconnaissance des étoiles vertes. Leurs tests de régression sont relancés.

Le déplacement de la caméra PC reste une **action physique à effectuer par l'équipe** : remettre
sa vue comme la référence existante (`calibration/cameras/pc.jpg`), puis menu 1 pour le recalage.
Ne pas remplacer cette référence pour masquer l'écart. Refaire ensuite la cellule vide (menu 3 → 1),
tapis sans câble. Cette photo sert au masquage des pièces ; elle ne remet pas la vue du modèle dans
la géométrie d'entraînement. Aucun réglage de bruit ne corrige cette différence de caméra.

Le menu 3 → 2 lance donc désormais step2000/asynchrone/0,8 sans profil progressif. Les réglages effectifs
restent affichés au démarrage et dans `robot_control_data/auto/state.json` (`settings`). Aucun bras
ni caméra physique n'a été lancé par l'agent ; la validation matérielle reste à faire sur place.

Validation logicielle de cette révision : **529 tests réussis, 17 ignorés** (ressources optionnelles).
Tests ciblés : défaut 0,8, retour explicite à 1, conservation de step2000/asynchrone et absence de
profil progressif par défaut ; tests des filtres anti-câbles et du menu d’Arnaud. Aucun essai matériel.

### 9.5 Réglages de session depuis la page (16 novembre)

`robot_control/auto/runtime.py` valide un instantané complet : `noise_scale` fini dans [0,1],
`near_noise_scale` optionnel inférieur ou égal au premier et réservé aux modèles à dix états,
`num_steps` parmi 5/10/20/30, `inference` sync/async. Le panneau ne permet pas de changer les poids,
le modèle, les caméras, la calibration ou les gains. Le modèle se charge une fois. Les curseurs
préparent une demande ; **Appliquer** l'envoie, sans écrire la commande Marche.

Les demandes atomiques sont dans `tuning.json`, avec identifiant unique de session et révision.
Une demande d'un ancien onglet, incomplète ou invalide est refusée sans changement partiel. Le service
reste sur 127.0.0.1, contrôle Host/Origin, borne les corps de requête et échappe les textes de la file.
`settings-history.jsonl` conserve les demandes horodatées (dont l'initialisation) entre les sessions.
Ce journal n'est pas une mesure de réussite des prises et ne contient pas les images.

Le prédicteur prélève un instantané au début de son calcul, choisit le facteur selon la posture
brute, met à jour le nombre d'étapes et acquitte seulement un calcul terminé sans erreur. Un verrou
sérialise les prédicteurs qui pourraient se chevaucher lors d'un changement de pièce ; les processeurs
et le GPU ne sont pas modifiés au milieu d'un calcul. Le changement de mode s'applique au démarrage
de la prochaine pièce, après réinitialisation de la file. Aucun paquet déjà en cours n'est effacé par
un changement de hasard. La page affiche séparément demande, dernier calcul et mode actif.

`state.json.runtime` expose ces acquittements ; `state.json.settings` reprend les valeurs actives
avec le nom du modèle. La boucle publie au plus deux fois par seconde pour ne pas écrire à 30 Hz.
`LiveChunker` mesure le temps de prédiction, la préparation des observations, les ordres en réserve,
les calculs terminés et les ticks sans nouvel ordre. Le rythme affiché mesure les intervalles
entre appels à la boucle et inclut les attentes ; il ne mesure pas la fréquence électrique des servos.
Les compteurs concernent la pièce courante. Le jumeau affiche son calcul mais pas une fréquence réelle
ni des attentes matérielles ; sa latence de planification demeure simulée.

Les écritures d'état sont protégées entre les threads. Sous Windows, un remplacement de fichier peut
être brièvement refusé pendant une lecture de la page : temporaires uniques et reprises courtes bornées
couvrent ce cas réellement rencontré dans l'aperçu. Le modèle ne passe pas sur CPU par le panneau ; le
calculateur affiché provient du moteur chargé. Plus d'étapes peut coûter du temps sans améliorer la prise.

Validation : régressions des requêtes, conflits de révision/session, cibles absentes, acquittements,
mode appliqué à la prochaine pièce, absence de commande Marche, accès HTTP local, verrous Windows et
prédicteurs concurrents. Panneau essayé dans un navigateur sur une session simulée sans matériel :
changement de hasard, étapes, mode différé et retour à 0,8. Vérification mobile à 390 px sans débordement.
La capture et la session d'aperçu sont dans `outputs/live-panel-preview/`, hors Git ; le code de
production ne crée pas de faux résultats ni de connexion physique pendant ces vérifications.

## 10. Conclusion

Une politique entraînée sur des scènes à un seul objet ne peut pas, par construction, choisir entre
plusieurs objets : sa réussite est bornée par le hasard. Le problème n'est pas son intelligence mais la
communication entre elle et la perception. 3-Monkeys établit cette communication dans la langue de la
politique : un traducteur, appris sur les démonstrations du robot et déjà capable de distinguer des
positions voisines, convertit la position de la cible en une posture de son propre corps, et la politique
apprend à s'en servir, avec des postures d'entraînement obtenues gratuitement. Une couche de vérification
contrôle que les gestes vont vers la cible et que l'image est utilisée, et s'abstient en cas de doute ; le
masquage, la sécurité sur la scène réelle et la boucle fermée stéréo encadrent l'exécution. La méthode
tient dans le budget de calcul d'une carte grand public. Sa validité se jouera sur l'expérience E4 :
la politique se sert-elle de la cible ?

---

## Annexe A. Le problème raconté simplement : le défi des trois singes

Trois singes trient des étoiles dans une usine. Le premier, au plafond, voit toute la table mais ignore
la mission et n'a pas de bras. Le deuxième, le chef, connaît la mission (« jeter les étoiles ratées »)
mais se trouve dans une autre pièce. Le troisième est le seul à pouvoir attraper les pièces ; il a été
dressé avec une seule étoile sur la table et ne comprend qu'une phrase, « prends l'étoile verte ». Le jour
où plusieurs étoiles sont sur la table, rien ne lui dit laquelle prendre.

On pourrait lui faire esquisser plusieurs gestes et approuver celui qui part vers la bonne étoile, mais
s'il part toujours vers la même, il n'y a rien à approuver. Notre solution est de lui parler dans une
langue qu'il comprend déjà : le chef ne lui dit pas « l'étoile du fond », il lui montre **la position de
bras** qu'il aurait en la saisissant. Après un court dressage, le singe va là où on lui montre. Le chef
continue de vérifier, cache les étoiles qui gênent, et dit « stop » quand le geste ne lui plaît pas. La
version complète du défi, destinée au grand public, se trouve dans [defi-3-singes.md](defi-3-singes.md).

## Annexe B. Notations

| Symbole | Signification |
|---|---|
| o<sub>t</sub>, õ<sub>t</sub>, o<sup>m</sup><sub>t</sub> | observation réelle ; cible effacée de l'image ; autres pièces effacées |
| q<sub>t</sub> ∈ ℝ<sup>6</sup> | angles des six moteurs à l'instant t (degrés ; pince de 0 à 100) |
| q\* ∈ ℝ<sup>4</sup>, q̄<sub>t</sub> | posture de saisie cible, éq. (8) ; état augmenté [q<sub>t</sub> ; q\*], éq. (9) |
| q<sup>s</sup><sub>j</sub>, η | posture de saisie réelle de la démonstration j ; part des postures prédites à l'entraînement, éq. (10) |
| π<sub>θ</sub> | politique SmolVLA, entraînée avec la posture cible |
| A, H = 50, q<sub>h</sub>(A) | paquet d'actions ; nombre de pas par paquet (1,67 s) ; h-ième posture du paquet |
| ε<sub>k</sub> | k-ième tirage aléatoire, utilisé pour o<sub>t</sub> et pour õ<sub>t</sub> |
| 𝒫, p\* | positions des pièces sur la table (cm) ; position de la cible |
| Φ | homographie image → table, éq. (4) |
| S<sub>i</sub>, h<sub>i</sub> | surface (cm²) et teinte mesurées de la pièce i |
| ĝ(p), f̂(q) | traducteur position → posture de saisie, éq. (7) ; correspondance inverse |
| ρ<sub>k</sub>(p), Δ<sub>k</sub> | progression du paquet k vers p, éq. (15) ; influence de l'image de la cible, éq. (18) |
| 𝒞\*, κ, κ<sub>min</sub> | propositions qui visent la cible ; leur part ; seuil, éq. (17) et (19) |
| W, λ, β | poids des articulations ; poids de l'éloignement des autres pièces et de l'influence de l'image |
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
19. Y. Ding, C. Florensa, M. Phielipp, P. Abbeel. Goal-conditioned Imitation Learning. *NeurIPS*, 2019.
    [arXiv:1906.05838](https://arxiv.org/abs/1906.05838).
20. M. Andrychowicz *et al.* Hindsight Experience Replay. *NeurIPS*, 2017.
    [arXiv:1707.01495](https://arxiv.org/abs/1707.01495).
21. Rerun. *The Data Layer for Physical AI* (SDK 0.33 : enregistrement, visualiseur, catalogue).
    [rerun.io/docs](https://rerun.io/docs/overview/what-is-rerun).
## Reprise après prise vide — 16 novembre 2026

Sources : `robot_control/target/trial.py`, `robot_control/auto/session.py`,
`robot_control/auto/controller.py` et leurs tests. La cible articulaire et les masques étaient
figés pendant toute la tentative : un nouveau paquet de commandes ne recalculait pas cette cible.

La surveillance détecte maintenant une ouverture mesurée supérieure à 20 %, suivie de
12 pas consécutifs avec ouverture et consigne inférieures à 3 %. Cela signale une fermeture
à vide, pas une preuve visuelle d'échec. La détection de pièce tenue reste prioritaire.
En automatique, chaque approche est aussi limitée à 900 pas (30 s à 30 Hz).

L'échec emprunte le retour articulaire existant sur 90 pas ; aucun trajet cartésien avec
évitement de collision n'est ajouté. Les prédictions en attente sont invalidées au changement
de phase et au démarrage suivant. Avant d'autoriser la nouvelle observation, les cinq axes
doivent rester à moins de 5° du repos pendant au moins 15 pas (et au moins la taille du
tampon d'images). Sans stabilisation après 90 pas supplémentaires, arrêt et maintien de
la position mesurée : aucune reprise automatique.

Le contrôleur reprend une image médiane récente et exige exactement une pièce de même
forme, couleur et conformité à 6 cm maximum de l'ancienne position. Ce rapprochement
est une heuristique, pas une identification certaine. Absence ou ambiguïté : arrêt.
La position fraîche est transmise au constructeur de scène qui recalcule cible et masques.
Le compteur de la reprise suit la pièce même déplacée : deux échecs au total arrêtent
le mode automatique. Les seuils de fermeture, de repos et de rapprochement sont à valider
sur la cellule ; aucun mouvement réel n'a été effectué pour cette correction.

## Conception de la livraison et du protocole TCP — 17 novembre 2026

Le [document de conception](depose-orientee-et-tcp-ip.md) définit le centre de la pièce,
le repère commun, l'orientation dirigée de la pointe, la compensation pièce/pince et
les limites cinématiques du SO-101. Il sépare trajectoire théorique, mesure après
retrait et tolérance de livraison. Le protocole proposé associe réservation de zone,
états de transaction et identifiants contre les doubles commandes ; réception TCP
hors du tick moteur, délimitation du flux, invalidation des poses et récupération
après panne. Les exemples sont fictifs et doivent être acceptés avec les roboticiens.
Sources et vérifications à faire sont regroupées dans ce document. Cette rédaction
n'implémente ni mouvement orienté ni serveur TCP et ne valide aucune précision matérielle.

## Détection des pièces : la chaîne de filtres — 17 novembre 2026

Cette section décrit, dans l'ordre, ce que le programme applique à l'image du dessus (`robot_control/target/conformity.py`, fonction
`analyse`, et `masking.py`) puis ce qu'il ajoute avant de prendre une pièce. Les valeurs sont celles du code ; les mesures viennent des
images locales (premières images des 4 jeux `MULTI_*` et des 9 photos guidées de l'étoile), lues sans modifier les enregistrements.
Principe : **la forme décide si c'est une pièce, la couleur dit laquelle.** Cercle et hexagone se ressemblent trop (remplissage 0,87 contre
0,83) pour se passer de la couleur.

### Noms usuels des filtres (vision par ordinateur) et fonctions OpenCV

| Étape du programme | Nom usuel | Fonction OpenCV ou principe |
|---|---|---|
| Éclairage (étape 0) | correction d'éclairage (flat-field), normalisation multiplicative, correction diagonale de von Kries pour chaque canal | rapport image / fond, `resize` (INTER_AREA), `medianBlur` (filtre médian), `GaussianBlur` (filtre gaussien) |
| Ce qui diffère de la cellule vide (1) | soustraction de fond (background subtraction), seuillage binaire | `absdiff` / différence absolue, seuil de 25 niveaux |
| Points isolés, trous | morphologie mathématique : ouverture puis fermeture (érosion, dilatation) | `morphologyEx` (MORPH_OPEN 3 × 3, MORPH_CLOSE 5 × 5) |
| Contours | suivi de contour (algorithme de Suzuki et Abe) ; aire par la formule de Green | `findContours`, `contourArea` |
| Couleur (2) | segmentation chromatique dans l'espace TSV (HSV), seuillage de teinte et de saturation | `cvtColor` (RGB vers HSV), distance de teinte circulaire |
| Une pièce par couleur | étiquetage en composantes connexes | `connectedComponentsWithStats` |
| Contour fin d'une pièce | croissance de région par distance couleur en CIELAB (écart Euclidien ΔE) | `cvtColor` (RGB vers Lab), `connectedComponents` |
| Largeur et allongement (3) | rectangle englobant, rapport d'aspect (élongation) | `boundingRect` |
| Solidité (3, 4) | solidité = aire / aire de l'enveloppe convexe (algorithme de Sklansky) | `convexHull`, `contourArea` |
| Remplissage (4) | rapport à l'aire du cercle minimal englobant (algorithme de Welzl) | `minEnclosingCircle` |
| Coins du triangle (4) | approximation polygonale (algorithme de Douglas et Peucker) | `approxPolyDP` |
| Pointe du triangle | plus petit triangle englobant (algorithme de O'Rourke) | `minEnclosingTriangle` |
| Étoile (4) | signature radiale (fonction distance au centroïde) puis descripteur de Fourier : amplitude de l'harmonique 5, qui mesure une symétrie d'ordre 5 | `moments` (centroïde), transformée de Fourier discrète (`numpy.fft.rfft`) |
| Contraste du vert sur le tapis (4) | contraste de Weber : rapport objet / fond local, dans un anneau autour de la pièce | médiane dans un anneau (`dilate` de 29 et 9 pixels) |
| Contrôle par la caméra paysage (5) | cohérence multi-vues : projection d'un point 3D par le modèle sténopé avec distorsion radiale (k1) dans une seconde caméra calibrée, puis comptage de pixels | `Camera.project`, masque de teinte, différence au fond |
| Calage de la caméra | marqueurs fiduciaux ArUco, estimation de pose | `cv2.aruco` |
| File d'attente (5) | ordre glouton du plus proche voisin | tri par distance au pied du bras |

### Étape 0. Éclairage (`match_brightness`)

Avant toute comparaison, l'image est ramenée à l'éclairage de la photo de la cellule vide, canal par canal et endroit par endroit : le
rapport image / photo vide est estimé sur une image 8 fois plus petite, avec une médiane de 9 pixels (plus large qu'une pièce, donc une
pièce n'est pas prise pour de la lumière), lissé (sigma 2), puis l'image est divisée par cette carte. Mesuré sur les 25 pièces conformes
locales avec 8 éclairages simulés : 25/25 reconnues pour la même lumière, ×0,6, ×0,75, un dégradé 0,6 → 1,1 et un éclairage froid et faible ;
24/25 avec une lampe chaude ; 19/25 à ×1,3 et 20/25 avec un spot (pixels saturés). Un gain global unique (médiane de l'image) donnait 15/25
avec une fenêtre d'un côté et 0/25 avec un spot. Sans correction, presque aucune pièce n'était vue dès que la lumière changeait : le seuil
absolu de 25 niveaux est proche de l'écart de l'étoile verte avec le tapis (environ 30).

### Étape 1. Ce qui diffère de la cellule vide (`pieces_in_top_view`)

Un pixel est « changé » si l'un de ses canaux diffère de la photo vide de plus de **25 niveaux**. Ouverture 3 × 3 (retire les points isolés),
fermeture 5 × 5 (comble les trous), contours extérieurs, surface de 60 à 12 000 pixels. Les pièces qui se touchent forment une seule tache.

### Étape 2. Couper une tache en pièces (`split_by_hue`)

Dans une tache, on isole les pixels de chaque famille de teinte (orange 14, jaune 28, vert 82, rouge 0 en teinte OpenCV 0-179, écart
admis ±9) saturés à au moins **60** ; une famille doit couvrir au moins **70 pixels** pour compter comme une pièce. Puis `refine_outline`
reprend le contour d'après la couleur propre de la pièce (distance Lab de 22 à la couleur médiane, jamais plus de 4 pixels au-delà de la tache).

### Étape 3. Filtres communs à toute pièce, dans cet ordre

| Filtre | Seuil | Ce qu'il écarte |
|---|---|---|
| Saturation de la pièce | au moins 60 | le bras blanc, le câble noir, la boîte |
| Zone de prise | x 0 à 0,26 m, y -0,26 à -0,06 m | tout ce qui est hors de la zone d'alimentation |
| Dégagement du bras | plus de 5 cm de l'axe pied du bras - pince au repos | morceaux de pince, câbles du bras |
| Surface | 120 à 1500 mm² | poussière, grandes taches |
| Largeur et allongement | côté court au moins 8 pixels, long au plus 3,5 fois le court | un ruban adhésif, un fil |
| Solidité (surface / enveloppe convexe) | au moins 0,5 | un câble qui serpente (moins de 0,4) |

### Étape 4. Identité et verdict de la pièce

La couleur donne la forme annoncée (orange : cercle, jaune : hexagone, vert : étoile, rouge : triangle). Le contour doit ensuite la confirmer :

| Forme | Contrôle de forme | Valeurs mesurées sur les pièces locales |
|---|---|---|
| Cercle et hexagone | « ronds » : solidité au moins 0,88 et remplissage au moins 0,65 (surface / cercle englobant) | solidité 0,94-0,98 |
| Cercle | remplissage au moins 0,83 (sinon refusé : « forme ») | 0,87-0,91 |
| Hexagone | remplissage au plus 0,86 (sinon refusé) | 0,82-0,84 |
| Triangle | pas rond (remplissage sous 0,65) et solidité au moins 0,80, au plus 4 coins à 4 % du périmètre | solidité 0,90-0,96, remplissage 0,49-0,53, 3 coins |
| Étoile | **5e harmonique du rayon** au moins 0,06 (voir ci-dessous) | 0,094-0,141 ; triangle, hexagone, cercle au plus 0,03 |

Entre 0,83 et 0,86 de remplissage, un rond est accepté comme cercle ou comme hexagone : on ne refuse que les cas nets. La **taille** compare la
surface à la référence de la forme (cercle 527, hexagone 458, étoile 332, triangle 322 mm²) avec la tolérance réglée sur la page (17 % en
séance le 17 novembre ; 2 mm de plus sur chaque dimension font environ +16 % de surface).

**L'étoile verte** est le cas difficile : le tapis est vert aussi, une ombre ou une frange de couleur peut ressembler à une étoile. Une pièce
verte doit donc (1) avoir une forme d'étoile : la distance du centre au contour en fonction de l'angle (90 secteurs) a une 5e harmonique
d'au moins 0,06 de son rayon moyen, et (2) se détacher du tapis alentour, en **rapport** et non en valeur absolue : luminosité au moins
1,10 fois et saturation au moins 1,35 fois celles d'un anneau de tapis autour de la pièce (réel : 1,21 à 1,36 et 1,62 à 2,69). Sinon la tache
est écartée sans passer par la poubelle. Les 13 vraies étoiles locales passent ; la fausse étoile signalée à l'école n'a pas pu être
reproduite (image brute non gardée à l'époque ; elle l'est maintenant dans `robot_control_data/auto/raw.jpg`).

### Étape 5. Après `analyse`

1. **Contrôle par la caméra Paysage** (`crosscheck.py`) : le centre de la pièce est projeté dans la vue de côté ; autour (rayon 22 pixels), on
   compte les pixels de la bonne couleur qui diffèrent de la photo vide. Réelles : 154 à 654 ; endroits sans pièce : 0 à 40 ; seuil 90. Le vert
   n'est pas jugé (tapis vert). Si Paysage ne confirme aucune pièce, le contrôle est ignoré.
2. **File d'attente** (`queue.py`) : une pièce déjà dans la zone d'échange ou la poubelle sort de la file ; les autres sont triées de la plus
   proche du pied du bras à la plus éloignée ; une pièce échouée plus de fois que le nombre d'essais est mise de côté.
3. **Pointe du triangle** (`triangle_apex`) : le triangle réel a deux côtés de 31 mm et une base de 28 mm (mesurés à la règle). La base et les
   côtés ne diffèrent que de 3 mm, soit 2,4 pixels (7,9 pixels par cm sur le tapis). Simulation, bruit de contour de 0 / 0,5 / 1 / 1,5 pixel :
   pointe trouvée 100 / 56 / 40 / 34 % du temps, juste quand trouvée 100 / 100 / 65 / 13 %. Au bruit réel d'une image floue, **la caméra ne
   suffit pas à reconnaître la pointe principale** ; la visée reste alors au centre. Piste : un repère de contraste sur la pointe (point blanc).

### Ce que ces filtres ne couvrent pas

Un câble vert qui aurait par hasard 5 pointes ; une pièce à moitié cachée par le bras ; un changement d'éclairage au-delà de ±30 % (refaire la
photo de la cellule vide) ; des pièces qui se touchent et ont la même couleur. L'effet de tout cela sur la prise elle-même n'est pas mesuré :
le modèle reçoit l'image brute, seule la détection est corrigée.
