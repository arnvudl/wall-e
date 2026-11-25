# Stratégie : la version simple

Le mode v4 « firm grip » devient le réglage par défaut. Un choix enregistré reste prioritaire. Le serrage intervient à proximité de la posture cible, sans correction géométrique. Son effet sur les prises réelles reste à mesurer.

Pôle IA · état au 20 octobre 2026. Ce qu'on veut construire et comment, sans jargon. Le détail, les
formules et les sources sont dans [rapport-technique.md](rapport-technique.md) ; ce qui est déjà fait,
dans [v1.md](v1.md) ; une explication animée, dans [tableau/tableau-3-singes.html](tableau/tableau-3-singes.html).

## 1. L'idée générale : chaque brique fait ce qu'elle sait faire

### Comparer une seconde vision, sans changer les prises

Depuis le 23 novembre, la page propose un volet **Comparaison Gemini**. « Analyser avec Gemini »
envoie une seule image de la dernière détection à Google et affiche ses centres proposés à côté
des centres locaux, sur cette même image figée. Le flux direct reste séparé. Les écarts sont des
pixels, pas des millimètres, et deux méthodes d'accord peuvent toutes deux se tromper.

Cette première intégration sert uniquement à comparer. Elle ne sélectionne pas la pièce à prendre,
ne change pas la cible ou SmolVLA et ne commande jamais le bras. L'orientation proposée par une IA
n'est pas utilisée : les essais ont montré des confusions de sommets du triangle.

La clé `GEMINI_API_KEY` doit être configurée dans l'environnement du PC qui lance `so101` ; elle
n'est saisie ni conservée dans la page. Chaque clic peut consommer du crédit sur le projet Google
associé. Le programme réserve un coût majoré avant chaque génération et s'arrête à un plafond local
persistant de **0,50 $**, sans remettre ce compteur à zéro au redémarrage. Cette réserve n'est pas
la facture Google ; les tarifs et quotas se vérifient dans le compte Google.

Pour juger son intérêt : garder les images et comparer détections, omissions, fausses pièces, temps
de réponse et coût. Il reste à tester de **vrais déplacements de caméra** avant toute conclusion de
robustesse ou utilisation dans la préparation d'une prise. Le détail est en section 8.1 du rapport.

```mermaid
flowchart LR
    CAM["3 caméras<br/>+ marqueurs ArUco"] --> VIS["VISION<br/>YOLO + OpenCV<br/>quelles pièces, où,<br/>conformes ou non"]
    VIS --> ORC{{"ORCHESTRATEUR<br/>choisit la pièce"}}
    ORC -- "la pièce choisie" --> TRA["TRADUCTEUR<br/>position → posture cible<br/>du bras"]
    TRA --> VLA["SmolVLA v2<br/>va vers la posture cible"]
    VLA --> VER{{"VÉRIFICATION<br/>+ garde-fous"}}
    VER --> BRAS["Bras SO-101<br/>saisit la pièce"]
    BRAS -- "pince fermée" --> REJ["TRAJET REJOUÉ<br/>vers la poubelle<br/>ou une case d'échange"]
    REJ --> PR["P-Robo (Stäubli)<br/>« pièce X en case k »"]
```

- **La vision décide QUOI** : quelle pièce, où elle est, si elle est conforme.
- **Le modèle appris décide COMMENT** saisir : c'est la partie « imitation » demandée par l'énoncé.
- **Le traducteur fait le lien** entre les deux : il dit au bras où aller, dans sa propre langue (les
  angles de ses moteurs). C'est le cœur du projet.
- **La dépose est rejouée** : un trajet enregistré une fois au leader, toujours le même, donc précis.

## 2. Le problème : deux intelligences qui ne parlent pas la même langue

> « Le modèle ne sait pas où sont vos pièces. »

**Le problème, en une phrase : comment le bras va-t-il chercher LA pièce que le système a choisie, quand
il y en a plusieurs sur la table ?**

Notre cellule a deux intelligences :

| | La vision (YOLO + OpenCV) | Le bras (SmolVLA) |
|---|---|---|
| Elle sait | quelles pièces, où (en cm), lesquelles sont ratées | saisir une pièce |
| Elle ne sait pas | faire bouger le bras | laquelle on veut |
| Elle parle en | coordonnées, mesures | images, angles des moteurs, phrases apprises |

Le bras a toujours été entraîné avec **une seule pièce** sur la table. Avec une pièce, il la trouve.
Avec plusieurs, rien ne lui dit laquelle prendre. Le cas le plus difficile est celui de deux pièces
**identiques** (deux étoiles vertes, dont une trop grande) : même la consigne ne peut pas les
départager. Et il n'a pas besoin de savoir ce qu'est une pièce « ratée » : pour lui, c'est toujours
« prendre une étoile verte ».

### Avec les 3 singes

Notre système, ce sont **trois singes qui n'ont chacun qu'un seul talent**. Les 3 singes de la sagesse
ont chacun *un* sens bouché ; les nôtres n'en ont chacun *qu'un* qui marche, et c'est leur échange qui
fait le travail.

| Singe | Qui | Son seul talent | Ce qui lui manque |
|---|---|---|---|
| 🙈 **Celui qui voit** | La vision (caméras + YOLO + OpenCV) | Voit **toutes** les pièces, où elles sont, lesquelles sont bonnes | Ne connaît pas la mission, ne bouge pas |
| 🙊 **Celui qui parle** | L'orchestrateur, notre programme (pendant les premiers tests, c'est vous qui choisissez la pièce) | Connaît la mission, **décide** l'ordre, donne les ordres | Ne voit pas les images, ne bouge pas |
| 🙉 **Celui qui obéit** | Le bras (SmolVLA) | **Exécute** le geste | **Regarde sans savoir quelle pièce on veut** |

```mermaid
flowchart LR
    V["🙈 Celui qui voit<br/>vision"] -- "étoile 1 en (3, 1)<br/>étoile 2 en (3, 3), ratée" --> P["🙊 Celui qui parle<br/>orchestrateur"]
    P -- "« Trash the defective star »<br/>+ ??? laquelle ???" --> O["🙉 Celui qui obéit<br/>bras SmolVLA"]
    O --> T["Table"]
```

## 3. Notre réponse : apprendre au bras à lire la cible (« 3-Monkeys »)

**Notre position :** SmolVLA est un **outil**, pas le cerveau de la cellule. Il part toujours de sa
position de repos, comme à l'entraînement, et ne choisit jamais la pièce. On ne trie pas ses gestes au
hasard : **on lui dit où aller**, dans une langue qu'il comprend déjà.

Nom de travail : **3-Monkeys** ; on ne le garde que si les tests confirment que ça marche. Version jeu,
pour l'expliquer à n'importe qui : [defi-3-singes.md](defi-3-singes.md).

### L'idée : traduire « la pièce est en (8 ; 3) cm » dans la langue du bras

SmolVLA n'a jamais vu de centimètres. Mais il lit à chaque instant **les angles de ses propres moteurs**.
Le **traducteur** convertit donc la position de la pièce en **posture cible** : « pour la saisir, tes
moteurs doivent être à base 40°, épaule −20°, coude 55°, poignet 30° ». Cette posture est ajoutée à ce
que SmolVLA reçoit, à côté de sa posture actuelle. Il apprend une fois à s'en servir (la v2), puis il va
là où on lui indique.

```mermaid
flowchart LR
    V["🙈 Vision + ArUco<br/>« étoile 2 en (8 ; 3) cm,<br/>trop grande »"] --> O["🙊 Orchestrateur<br/>« je veux l'étoile 2 »"]
    O --> T["Traducteur<br/>« base 40°, épaule −20°,<br/>coude 55°, poignet 30° »"]
    T --> S["🙉 SmolVLA v2<br/>posture actuelle + posture cible<br/>→ « pour moi, c'est là »"]
    S --> C{"Vérification :<br/>ses gestes vont-ils<br/>vers l'étoile 2 ?"}
    C -- oui --> X["Sécurité + exécution<br/>+ contrôle par les caméras"]
    C -- "pas sûr" --> S
    C -- "non" --> N["On ne bouge pas"]
```

### Le traducteur : la pièce qui est à nous

Les équipes de recherche repèrent la cible en 3D, avec un capteur de profondeur et un modèle du bras.
Nous n'avons que des webcams. Notre **traducteur** est appris sur nos propres démonstrations : dans
chaque épisode, on sait où était la pièce et comment le bras s'est placé quand la pince s'est fermée
dessus (on le lit sur le moteur de la pince).

**Testé ✅ (13 octobre), sur des positions que le traducteur n'avait jamais vues :**

| Données | Erreur sur la rotation de la base | Écart entre deux positions voisines |
|---|---:|---:|
| Cercle (enregistrements homogènes) | **1,7°** | 7,9° |
| Hexagone, étoile, triangle | 4,1° | 6,4° |

La posture cible désigne donc bien une pièce parmi ses voisines, très nettement quand les démonstrations
sont régulières. Pour l'améliorer : une **calibration à la main** sur 15 à 20 points du quadrillage,
coins compris, **toujours à la même hauteur et avec la même orientation de pince**.

### Le robot choisit tout seul : une file d'attente

Le système est **entièrement automatique**. L'orchestrateur tient une **file d'attente** des pièces à
traiter et prend toujours la première :
- **au démarrage**, les pièces présentes sont rangées : d'abord les non conformes (poubelle), puis les
  conformes, chaque fois de la plus proche à la plus loin du bras ;
- **à chaque image**, une pièce retrouvée au même endroit (à 1 ou 2 cm près, même forme, même couleur)
  garde sa place ; une **nouvelle pièce est ajoutée à la fin** ; une pièce disparue est retirée ;
- si le robot **refuse** une pièce (trop risquée), elle repart en fin de file au lieu de tout bloquer ;
  après trois refus, on prévient l'opérateur.

Choisir la pièce à la main ne sert qu'aux **premiers tests**, pour contrôler chaque situation.

### Quand faut-il la posture cible ?

Pas toujours. Si on **efface les autres pièces** de l'image, le bras voit une scène à une seule pièce,
exactement comme à l'entraînement, et il sait faire. La posture cible ne sert que quand on ne peut pas
effacer.

| Situation | Solution | Réentraîner ? |
|---|---|---|
| Pièces séparées, même identiques | Effacer les autres pièces **sur les 3 caméras** | **Non** |
| Pièces collées, empilées, ou identiques et proches | Posture cible (v2) | Oui |
| Poubelle | Trajet rejoué ; la saisie d'une pièce plus grande ou plus petite est à vérifier (test T6) | Seulement si T6 échoue |
| Nouveau montage, positions extrêmes | Nouvelles données | Oui, déjà prévu |

Effacer sur **les 3 caméras** est indispensable : le premier essai a montré qu'effacer seulement sur la
vue globale ne change rien, les caméras gauche et droite voyant toujours la pièce. Il faut donc retrouver
chaque pièce dans chaque vue (YOLO sur les 3 images) : c'est du code, pas un entraînement.

Le réentraînement a donc d'abord une autre raison : le bon montage de caméras et toute la zone couverte.
Y ajouter la posture cible ne coûte rien de plus.

**Le traducteur reste valable dans le temps.** Il est construit sur les angles des moteurs déjà
enregistrés dans nos datasets. Il reste juste tant que la **calibration du bras** ne change pas (elle est
versionnée, on ne recalibre jamais) et que **le pied du bras reste au même endroit sur le tapis**. Les
caméras, elles, peuvent bouger : les marqueurs ArUco recalculent la position des pièces à chaque séance.

### Les garde-fous autour

| Garde-fou | Ce qu'on fait |
|---|---|
| **Vérifier** | SmolVLA propose 4 à 8 gestes ; on contrôle qu'ils **se rapprochent** bien de la cible |
| **« Pas là »** | On gomme la cible de l'image : si le geste ne change pas du tout, c'est qu'il suit la posture cible **sans regarder** la pièce ; on veut qu'il fasse les deux |
| **Dire « non »** | Si les gestes ne vont pas vers la cible, on en redemande ; si toujours rien, **on ne bouge pas** |
| **Gommer** | On efface de l'image les pièces éloignées de la cible, pour qu'il soit moins distrait |
| **Sécurité** | On garde la **vraie** scène : un geste qui frôle une pièce gommée de l'image est refusé |
| **Contrôle** | Les caméras repèrent la pince (dessus : position, côté : hauteur) ; si elle s'éloigne de la cible, on s'arrête |

**Les idées publiées et ce qui est à nous :** donner un but à une politique et le déduire après coup
des démonstrations (imitation conditionnée par un but, 2019 ; HER, 2017), le point cible (ITPS, 2025 ;
OmniGuide, 2026), la vérification des gestes (V-GPS, 2024 ; TACO, 2025), le « pas là » (PCD, 2026 ; TAG,
2026), le masquage (CGVD, 2026) et le contrôle par caméras (asservissement visuel) existent déjà. Ce qui
est à nous : exprimer la cible comme **une posture du bras lui-même**, grâce au **traducteur appris**
avec des webcams, et l'assembler avec le reste pour **désigner une pièce parmi des pièces identiques**.

**Pourquoi pas simplement trier ses gestes sans réentraîner ?** On l'a essayé (13 octobre, sur des
scènes fabriquées) : sans posture cible, ses 32 propositions partaient toutes vers la même pièce. Il n'y
avait rien à trier.

**Coût mesuré ✅** sur nos cartes de 8 Go : 1 geste 828 ms, 4 gestes + « pas là » ~1,1 s, pour 1,67 s
de mouvement. Ça tient.

## 4. Les coordonnées, les marqueurs ArUco et la 3D

```mermaid
flowchart LR
    M["4 marqueurs ArUco<br/>aux coins du tapis"] --> H["OpenCV retrouve les marqueurs<br/>à chaque démarrage"]
    H --> T["Caméra du dessus :<br/>pixel → cm sur la table"]
    H --> S["Caméra de côté (+ la 3e) :<br/>hauteur de la pince"]
    T --> Q["Position de chaque pièce"]
    S --> C["Contrôle : la pince<br/>se rapproche-t-elle ?"]
```

Le matériel est remonté à chaque séance (c'est une salle de classe) : les caméras ne sont jamais au même
endroit. Les marqueurs **voyagent avec le tapis** : à chaque démarrage, le programme retrouve tout seul le
lien entre les images et la table. Les positions sont en cm, pas en cases : deux pièces dans la même case
ont deux positions différentes.

**Le montage v2 (décidé le 16 octobre) :**
- une caméra **au-dessus** de la table, qui voit tout le tapis : elle donne la position des pièces ;
- une caméra **de côté**, tournée vers la zone d'alimentation : elle voit la hauteur de la pince ;
- la 3e **au poignet** du bras si on arrive à la fixer (elle verrait la pièce en gros plan au moment de
  la prise), sinon près de la zone d'échange ;
- les images en **16:9** (640 × 360) : en 640 × 480, nos caméras coupent les côtés de l'image ;
- **4 marqueurs ArUco de 5 cm aux coins du tapis**, chacun dans un carré blanc. Découpés au ras du noir,
  les anciens n'étaient pas détectés sur le vert foncé du tapis.

## 5. La dépose : un trajet rejoué

Le modèle **saisit** (le même geste pour une pièce conforme ou non). Dès que la pince est fermée sur la
pièce (on le lit sur le moteur de la pince, le signal est très net), on coupe le modèle et on **rejoue un
trajet enregistré une fois** : vers la poubelle, ou vers la case k de la zone d'échange.

## 6. Entraîner la v2

**Ce qu'il faut pour qu'il apprenne à lire la posture cible :**
- **Un entraînement** : SmolVLA accepte jusqu'à 32 valeurs d'état et n'en utilise que 6 ; on en ajoute
  4, sans rien changer à sa structure (vérifié dans le code).
- **Les postures cibles d'entraînement sont gratuites** : dans chaque démo, on connaît la vraie posture
  au moment où la pince se ferme.
- **Des scènes où la posture cible est indispensable**, sinon il l'ignore (avec une seule pièce, l'image
  suffit) : les épisodes à plusieurs pièces, et des **pièces collées dans les images** des démos
  existantes.
- **Une partie des postures cibles venant du traducteur** plutôt que de la vraie posture, pour qu'il
  tolère ses petites erreurs.

**Les données : on refait tout, d'un coup, dans le montage v2** (300 épisodes, suivis dans le menu 2) :

| Cas | Épisodes |
|---|---:|
| Une pièce seule, par forme (hexagone, étoile, triangle, cercle) | 4 × 60 |
| Pièce non conforme vers la poubelle, toutes formes dans un seul jeu | 40 |
| Pièce posée sur une autre (les pièces côte à côte sont collées dans les images après coup) | 4 × 5 |

**La chaîne est prête** (menu 4) : « Préparer » (4) fusionne les jeux, puis « posture cible » (5) écrit deux jeux,
`…_cible` (épisodes coupés juste après la prise, avec la posture cible) et `…_coupe` (mêmes épisodes, sans cible). On
entraîne un modèle sur chacun : c'est la comparaison décisive. « Trajets de dépose » (6) garde, pour chaque case de la
zone d'échange, le trajet de démo qui y lâche le plus près.

Formes mélangées, pièces posées **partout** (coins compris), et tous les 10 épisodes une caméra bougée
un peu : le modèle doit supporter un montage jamais remis exactement au même endroit (détail :
[seance-2026-10-19.md](seance-2026-10-19.md)).

**Pourquoi tout refaire : le test de la v1 sur le bras (16 octobre).** La dépose dans la zone d'échange
est bonne, mais la **prise tâtonne** : le bras part souvent à côté et essaie une dizaine de fois avant
d'attraper la pièce. Il est très sensible à la position des caméras (quelques degrés suffisent), et on
ne peut pas les fixer pour de bon. Le lissage RTC faisait saccader le bras : le modèle tourne maintenant
en mode simple (un paquet de gestes, une courte pause de calcul, le paquet suivant).

**Comment on saura que ça marche :** on entraîne deux v2, une avec la posture cible et une sans, et on
compare leur taux de bonne pièce sur les mêmes scènes à plusieurs pièces. C'est le test décisif.

**Le mode automatique** (menu 3, `so101 auto`). Tout est automatique : la caméra du dessus voit les pièces, une **file
d'attente** choisit la suivante (la plus proche du bras d'abord), le robot la prend et la dépose, puis on regarde de nouveau
le tapis. Une pièce **conforme** va dans la zone d'échange, une pièce **non conforme** est jetée à la poubelle. Une pièce
ratée deux fois est mise de côté. La page ne sert qu'à voir la file et à appuyer sur **Marche** ou **Arrêter**. Une pièce est
conforme si sa couleur, sa forme et sa taille (±20 %) sont celles de sa forme ; tout est mesuré par la caméra du dessus,
calibrée en millimètres. Prochaine séance : [seance-2026-11-16.md](seance-2026-11-16.md).

**Voir ce qui se passe : Rerun.** On ne devine plus, on regarde :
- **un épisode** (`docs/outils.md`) : le bras en 3D sur le vrai tapis, les trois caméras à leur place, l'ordre du
  leader et la mesure du bras pour chaque articulation, le moment de la prise ;
- **le même épisode à côté du jumeau** (`docs/outils.md`) : MuJoCo rejoue les mêmes ordres, on voit l'écart ;
- **la qualité de tous les épisodes** (`docs/outils.md`) avant d'entraîner : images perdues, pas de prise, saut
  du leader, attente, durée anormale ; la liste des épisodes à revoir, et tous les épisodes dans un catalogue ;
- **chaque essai du modèle** (menu 3 → 1 puis 3 → 3) : ce que le modèle avait prévu, bloc par bloc, en 3D.
  Quand la pince part à côté, on voit si le modèle a visé à côté (il voit mal) ou si le bras n'a pas suivi.

## 7. L'ordre

```mermaid
flowchart LR
    A["✅ Traducteur testé<br/>✅ v1 testée (16 oct.)"] --> B["19 oct.<br/>Montage v2 : caméras 16:9<br/>+ ArUco aux coins"]
    B --> C["Nouvelles références<br/>caméras + 20 points<br/>du traducteur"]
    C --> D["Enregistrer la v2<br/>300 épisodes (menu 2)"]
    D --> E["Préparer : posture cible<br/>+ pièces collées"]
    E --> F["Entraîner v2<br/>avec et sans cible"]
    F --> G["Garde-fous 3-Monkeys<br/>+ contrôle 3D<br/>puis P-Robo"]
```

## 8. Tester sans remonter la cellule

Depuis le 20 octobre, **`so101 sim`** ouvre un atelier virtuel MuJoCo sur le PC. On peut voir
le bras bouger, ralentir, avancer image par image, comparer les commandes d'une démonstration avec
celles du modèle et piloter les six articulations au clavier. Aucun bras ni aucune webcam n'est utilisé.

Deux tests se complètent :

- **Avec les vraies images enregistrées** : on donne les mêmes images et angles à plusieurs modèles,
  puis on compare leurs mouvements avec le réglage habituel, une part aléatoire réduite et une part
  aléatoire nulle. Le bouton compare désormais **tout l'épisode** (10,4 s pour le cercle v1), en
  renouvelant les observations enregistrées pendant le trajet. Ce retour enregistré ne remplace pas
  une boucle autonome. Une banque du montage v2 se construit à partir d'un enregistrement local.
- **Dans la scène 3D** : les pièces, la table, la poubelle et les caméras sont simulées ; SmolVLA peut
  recevoir ces images et commander le bras virtuel en boucle fermée. C'est exploratoire : la scène ne
  ressemble pas exactement aux images sur lesquelles le modèle a appris.

La scène démarre sur la démonstration complète, avec les contacts activés. La référence humaine
soulève et dépose maintenant le cercle dans la zone d'échange en simulation. La base est orientée
vers les pièces et la poubelle est séparée de la zone de prise. La barre de lecture permet de revoir
la prise ou le dépôt ; les contacts sont recalculés depuis le début lorsqu'on avance dans le cycle.
La case « réponse mécanique » simule les moteurs et les contacts ; décochée, on voit directement les
angles demandés et les pièces restent immobiles. **Ce banc sert d'abord à repérer les commandes irrégulières et les erreurs de chaîne
logicielle. Il ne certifie pas qu'une prise marchera dans la vraie cellule.** Les positions des caméras,
les dimensions des pièces, les zéros géométriques du bras et les frottements restent à mesurer et valider.

**Résultat du diagnostic v1** : les deux sauvegardes `step7100` et `step5680` produisent des petits
allers-retours même avec les observations enregistrées. Réduire le hasard de génération les atténue
fortement ; un bruit initial nul supprime les inversions comptées sur les 16 observations testées,
mais laisse des écarts de trajectoire. Aucun changement du pilotage réel n'est appliqué. On compare
d'abord hors matériel, puis on valide sur le bras avec accord et garde-fou, avant de décider d'un
nouvel entraînement ou de refaire les données.


### Diagnostic v2 du 16 novembre : réduire les secousses sans réentraîner

Le modèle `smolvla_formes_v2_cible_reg` a été téléchargé et vérifié. Sur 17 observations réelles du
jeu de test v2, réduire le bruit de départ à 0,3 diminue de 84 % l'irrégularité des commandes
calculées, tout en réduisant l'écart au geste démontré. **Ce n'est pas un taux de réussite sur le bras.**
Le dernier code d'Arnaud (`94f61d2`) rend déjà le mode automatique asynchrone, mais conserve le bruit
normal. Un bug de commandes périmées a aussi été reproduit si le calcul arrive après épuisement
de la file. Ce bug est corrigé : les commandes déjà dépassées ne sont plus rejouées.

Le premier correctif avait mis le bruit à 0,3 par défaut. Après le retour opérateur
« plus fluide mais saisit à côté », le défaut est rétabli à **1 (habituel)**, réglable avec
`so101 auto --noise-scale 0.5` ; `--noise-scale 1` rétablit le bruit habituel. Le réglage s’applique
aussi au jumeau (`--jumeau`). Les poids et la logique de prise/dépose sont conservés.
Il reste à comparer la réussite sur le bras avec accord matériel. Vérifier le
nom du modèle chargé : le défaut de `so101 auto` est `reg_step2000`, pas le modèle final `reg` indiqué
pour ce diagnostic. Les détails et limites sont dans le rapport technique, section 9.2.


### Comparer la précision après le retour opérateur (16 novembre)

Une commande plus lisse n'est pas forcément une meilleure prise. Le bruit habituel **1** redevient
la référence en automatique, sur le bras comme dans le jumeau. Le fondu asynchrone d'Arnaud et le
filtrage des commandes périmées sont conservés. Un contrôle synchrone est accessible
explicitement avec `--inference sync --noise-scale 1`, sans retirer les corrections de sécurité.

Le mode progressif est une **expérience désactivée par défaut** :
`--noise-scale 1 --near-noise-scale 0.3`. Il réduit graduellement le bruit quand les quatre angles
mesurés approchent des quatre angles cibles. Ce n'est ni une mesure de hauteur au-dessus de la
pièce, ni une garantie de précision. Le facteur est choisi au calcul de chaque paquet ; la file
et le fondu empêchent une bascule instantanée. Aucun lissage, ralentissement ou changement de
pince/dépose ajouté. Une cible inventée ou mal localisée reste un problème de vision à traiter.

Comparer avec le même modèle nommé explicitement, les mêmes pièces et positions. D'abord retrouver
une prise fiable à bruit 1, puis changer **une seule chose à la fois** (synchrone/asynchrone, facteur
constant, enfin profil progressif). Noter les prises réelles avant les tremblements. Le protocole
et les commandes sont dans `docs/rapport-technique.md`, section 10. Aucun essai matériel n'a été lancé.


### Réglage retenu pour le prochain essai : bruit 0,8

Le compte rendu d'Arnaud corrige notre référence : le bras saisissait avec **step2000, asynchrone,
bruit 1**, pas en synchrone. Sur cette même base, le bruit du mode automatique est maintenant
**0,8 par défaut**, réduction légère demandée par l'équipe ; pas de profil progressif activé.
`--noise-scale 1` revient à la référence observée. Comparer les prises avec ces deux facteurs,
les mêmes pièces et les mêmes positions. 0,8 n'est pas encore validé sur le bras.

Les filtres de câbles d'Arnaud sont conservés, et les étoiles restent ignorées par défaut pendant
les tests. **Sur place, remettre d'abord la caméra PC comme la référence, puis menu 1 et photo de
cellule vide (menu 3 → 1), sans câble sur le tapis.** Une nouvelle photo vide ne remplace pas un
recalage de caméra. Aucun mouvement, recalibrage ni remplacement de référence réalisé par l'agent.


### Panneau de réglages pendant les essais

La page automatique affiche maintenant les réglages actifs, un curseur de hasard, des références
préparées en un clic et le mode de pilotage. On applique depuis la page : hasard et étapes au prochain
calcul, changement synchrone/asynchrone à la prochaine pièce. Plus besoin d'un commit/push pour
chaque valeur. Le modèle reste chargé ; son nom et le calculateur sont visibles. Les réglages avancés
et le profil proche restent des expériences, pas une garantie de meilleure prise.

Temps de calcul, préparation des images, réserve d'ordres et rythme de boucle aident à vérifier la
piste du processeur trop lent. L'historique local conserve chaque demande. La référence reste
step2000/asynchrone/1, avec 0,8 comme essai léger actuel. Aucun essai réel de prise n'a été lancé
pendant le développement du panneau ; navigateur et session simulée uniquement.
## Reprendre une pièce déplacée après un raté

En mode automatique, si la pince s'est ouverte puis reste complètement refermée à vide,
le modèle cesse de viser l'ancien point. Le bras reçoit le retour au repos existant ;
le programme attend que les articulations atteignent cette position et que les images
soient renouvelées. Il recherche ensuite la même forme et couleur à proximité et recalcule
la cible et les masques pour une seconde tentative. Les anciennes commandes sont écartées.

Deux prises manquées, une pièce introuvable ou plusieurs candidates arrêtent le mode automatique.
Cette reprise est testée par logiciel, pas encore sur le bras : elle ne garantit ni une prise réussie
ni l'absence de collision sur le retour. Le dégagement réel doit être vérifié en séance.

## Dépose centrée et orientée, échange avec l'autre robot

Décision du 17 novembre : une prise puis une seule dépose chez nous, sans reprise
pour recentrer la pièce. Viser le centre et, si la cinématique le permet, orienter
la pointe pendant le transport ; après retrait, mesurer la position et l'orientation
réelles avant d'annoncer la pièce prête. Millimètres transmis et précision réelle
sont distincts. L'échange Ethernet/TCP réservera la zone à un seul robot à la fois.
Cette conception reste à implémenter et valider :
[dépose orientée et TCP/IP](depose-orientee-et-tcp-ip.md).

## Dépose centrée et coordonnées disponibles — 17 novembre 2026

La session automatique prépare désormais les quatre trajets pour viser le centre de
chaque case avec la pince. Le calcul est borné et fait au démarrage ; les calibrations
restent intactes. La pince ouvre sur place, puis le bras rejoint son retour enregistré.
Cela reste une approximation du centre de la pièce, car sa position dans la pince varie.

Après retrait, des images renouvelées servent à estimer le centre réel de la pièce.
Le journal distingue prise détectée, centre théorique et dépose mesurée en mm dans le
repère ArUco 0. `robot_control_data/auto/state.json` contient `last_delivery` et
`deliveries.jsonl` conserve les résultats. Case occupée ou mesure non confirmée : arrêt,
sans seconde dépose. Les anciennes coordonnées sont invalidées à la nouvelle tentative.
L'angle reste inconnu et aucun message TCP n'est envoyé. Validation physique à faire.
Détails : [dépose et TCP/IP](depose-orientee-et-tcp-ip.md).

## Ajuster la dépose et transmettre le repère à Pierre

Dans Motion : régler Décalage X/Y en mm puis Appliquer. Les quatre déposes prennent
la même correction à la prochaine pièce, entre -10 et +10 mm. Commencer par 1 ou 2 mm,
observer le sens et la position finale, puis ajuster ; 0 reste le défaut faute de mesure.
Remettre à zéro annule la correction dans le formulaire, et Garder comme défaut la conserve
après application. Les trajectoires préparées sont mises en cache hors du tick moteur.

Triangle standard remet la visée au centre et retire la correction du poignet dans le
formulaire, à appliquer. Les réglages réellement utilisés apparaissent dans le journal.
Les images et la posture cible continuent d'alimenter le modèle comme auparavant.

Pour Pierre : origine locale au coin inférieur gauche de l'échange, X à droite, Y en haut.
La ligne du bas vaut Y=0, le bord gauche X=0. Centre + angle dans `exchange_pose`, pointe
principale dans `exchange_apex_mm`. 0° vers la droite, 90° vers le haut. Angle inconnu si
la pointe n'est pas distinguable ; ne pas réutiliser l'angle modulo 120° de la prise.
L'origine globale reste le centre ArUco 0. Voir le [schéma](repere-echange.svg) et le
[contrat de coordonnées](depose-orientee-et-tcp-ip.md). Pas de commande du Stäubli ajoutée.
