# Stratégie : la version simple

Pôle IA · état au 13 octobre 2026. Ce qu'on veut construire et comment, sans jargon. Le détail, les
formules et les sources sont dans [rapport-technique.md](rapport-technique.md) ; ce qui est déjà fait,
dans [v1.md](v1.md) ; une explication animée, dans [tableau/tableau-3-singes.html](tableau/tableau-3-singes.html).

## 1. L'idée générale : chaque brique fait ce qu'elle sait faire

```mermaid
flowchart LR
    CAM["3 caméras<br/>+ marqueurs ArUco"] --> VIS["VISION<br/>YOLO + OpenCV<br/>quelles pièces, où,<br/>conformes ou non"]
    VIS --> ORC{{"ORCHESTRATEUR<br/>choisit la pièce"}}
    ORC -- "la pièce choisie" --> INT["INTERFACE 3-Monkeys<br/>traduit la décision<br/>en geste"]
    INT <--> VLA["SmolVLA v1<br/>propose des gestes"]
    INT --> BRAS["Bras SO-101<br/>saisit la pièce"]
    BRAS -- "pince fermée" --> REJ["TRAJET REJOUÉ<br/>vers la poubelle<br/>ou une case d'échange"]
    REJ --> PR["P-Robo (Stäubli)<br/>« pièce X en case k »"]
```

- **La vision décide QUOI** : quelle pièce, où elle est, si elle est conforme.
- **Le modèle appris décide COMMENT** saisir : c'est la partie « imitation » demandée par l'énoncé.
- **L'interface 3-Monkeys fait le lien** entre les deux : c'est le cœur du projet.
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
| 🙊 **Celui qui parle** | L'orchestrateur : **vous** pendant les tests, puis notre programme | Connaît la mission, **décide**, donne les ordres | Ne voit pas les images, ne bouge pas |
| 🙉 **Celui qui obéit** | Le bras (SmolVLA) | **Exécute** le geste | **Regarde sans savoir quelle pièce on veut** |

```mermaid
flowchart LR
    V["🙈 Celui qui voit<br/>vision"] -- "étoile 1 en (3, 1)<br/>étoile 2 en (3, 3), ratée" --> P["🙊 Celui qui parle<br/>orchestrateur"]
    P -- "« Pick the defective star… »<br/>+ ??? laquelle ???" --> O["🙉 Celui qui obéit<br/>bras SmolVLA"]
    O --> T["Table"]
```

## 3. Notre réponse : l'interface « 3-Monkeys »

**Notre position :** SmolVLA est un **outil**, pas le cerveau de la cellule. Il part toujours de sa
position de repos, comme à l'entraînement.

- **Avec le modèle actuel (v1)**, qu'on ne réentraîne pas, notre programme **choisit** parmi ses gestes,
  les **vérifie**, les **refuse**, et en dernier recours les **corrige un peu**. C'est « faire obéir ».
- **Pour la v2, le plan principal est de lui apprendre à lire la cible** (section 6). C'est « faire
  comprendre ». Les mécanismes ci-dessous restent comme garde-fous.

Nom de travail : **3-Monkeys** ; on ne le garde que si les tests confirment que ça marche. Version jeu,
pour l'expliquer à n'importe qui : [defi-3-singes.md](defi-3-singes.md).

### Quatre façons de faire passer le message

| Canal | Ce qu'on fait | En une phrase |
|---|---|---|
| **Ce qu'il voit** | Masquage | On gomme les pièces éloignées de la cible sur l'image ; il ne voit plus qu'elle (et ses voisines collées) |
| **Ce qu'on choisit** | Sélection | Il propose 8 gestes au hasard ; on garde celui qui **se rapproche** le plus de la bonne pièce |
| | « Pas là » | On gomme la cible de l'image : un geste qui change quand elle disparaît allait vers elle **parce qu'elle était là** |
| **Ce qu'on accepte** | Dire « non » | Si aucun geste ne vise la cible, on en redemande ; si toujours rien, **on ne bouge pas** |
| | Sécurité | On garde la **vraie** scène : un geste qui frôle une pièce gommée de l'image est refusé |
| | Contrôle | Les caméras gauche et droite repèrent la pince en 3D ; si elle s'éloigne de la cible, on rechoisit |
| **Ce qu'on corrige** | Correction | Petit ajustement du geste vers la cible, plafonné, en dernier recours |

```mermaid
flowchart TD
    V["Vision : étoile 1 en (3, 1) cm<br/>étoile 2 en (3, 3) cm, trop grande"] --> O["Orchestrateur :<br/>« je veux l'étoile 2 »"]
    O --> M["Masquage des pièces<br/>éloignées"]
    M --> P["SmolVLA propose 8 gestes"]
    P --> G["On les range par destination :<br/>5 vers l'étoile 1, 3 vers l'étoile 2"]
    G --> S["Parmi les 3 qui vont vers l'étoile 2 :<br/>celui qui s'en rapproche le plus<br/>+ test du « pas là »"]
    S --> D{"Assez sûr ?"}
    D -- oui --> X["Sécurité + exécution<br/>+ contrôle par les caméras"]
    D -- "non, ambigu" --> P
    D -- "aucun geste crédible" --> N["On ne bouge pas"]
```

### Le traducteur : la pièce qui est à nous

Pour savoir si un geste va vers la bonne pièce, il faut traduire « la pièce est en (3, 3) cm » en « le
bras doit prendre telle posture ». Les équipes de recherche font ça en 3D, avec un capteur de profondeur
et un modèle du bras. Nous n'avons que des webcams. Notre **traducteur** est appris sur nos propres
démonstrations : dans chaque épisode, on sait où était la pièce et comment le bras s'est placé quand la
pince s'est fermée dessus.

**Testé ✅ (13 octobre), sur des positions que le traducteur n'avait jamais vues :**

| Données | Erreur sur la rotation de la base | Écart entre deux positions voisines |
|---|---:|---:|
| Cercle (enregistrements homogènes) | **1,7°** | 7,9° |
| Hexagone, étoile, triangle | 4,1° | 6,4° |

Le traducteur distingue donc deux positions voisines, très nettement quand les démonstrations sont
régulières. Pour l'améliorer : une **calibration à la main** sur 15 à 20 points du quadrillage, coins
compris, **toujours à la même hauteur et avec la même orientation de pince**.

**Les idées publiées et ce qui est à nous :** le masquage (CGVD, 2026), la sélection (V-GPS, 2024 ;
TACO, 2025), le point cible (ITPS, 2025 ; OmniGuide, 2026), le « pas là » (PCD, 2026 ; TAG, 2026) et le
contrôle par caméras (asservissement visuel) existent déjà. Ce qui est à nous : les **assembler** pour
faire communiquer la vision et le bras, et le **traducteur appris** qui rend ça possible avec des
webcams.

**Coût mesuré ✅** sur nos cartes de 8 Go : 1 geste 828 ms, 8 propositions ~1,1 s, 16 propositions
(8 + « pas là ») 1,4 s, pour 1,67 s de mouvement. Ça tient.

## 4. Les coordonnées, les marqueurs ArUco et la 3D

```mermaid
flowchart LR
    M["4 marqueurs ArUco<br/>collés sur le tapis"] --> H["OpenCV retrouve les marqueurs<br/>à chaque démarrage"]
    H --> T["Caméra globale :<br/>pixel → cm sur la table"]
    H --> S["Caméras gauche + droite :<br/>position de la pince en 3D"]
    T --> Q["Position de chaque pièce"]
    S --> C["Contrôle : la pince<br/>se rapproche-t-elle ?"]
```

Le matériel est remonté à chaque séance : les caméras ne sont jamais au même endroit. Les marqueurs
**voyagent avec le tapis** : à chaque démarrage, le programme retrouve tout seul le lien entre les
images et la table. La caméra globale donne la position des pièces sur la table ; les caméras gauche et
droite, qui voient la pince sous deux angles, donnent aussi sa **hauteur**. Les positions sont en cm, pas
en cases : deux pièces dans la même case ont deux positions différentes.

## 5. La poubelle, sans réentraîner

Le modèle **saisit** (le même geste pour une pièce conforme ou non). Dès que la pince est fermée sur la
pièce (on le lit sur le moteur de la pince, le signal est très net), on coupe le modèle et on **rejoue un
trajet enregistré une fois** : vers la poubelle, ou vers la case k de la zone d'échange.

## 6. La v2 : apprendre au bras à lire la cible (plan principal)

**Pourquoi.** Trier les gestes de SmolVLA ne marche que s'il propose des gestes vers plusieurs pièces.
Le premier essai (13 octobre, sur des scènes fabriquées) montre l'inverse : ses 32 propositions partaient
toutes dans la même direction. Plutôt que de trier des gestes aveugles, on va **lui dire où aller**.

**Comment.** SmolVLA ne comprend pas « la pièce est en (8 ; 3) cm » : il n'a jamais vu de centimètres.
Mais il lit à chaque instant **les angles de ses propres moteurs**. Le traducteur convertit donc la
position de la pièce en **posture cible** : « pour la saisir, tes moteurs doivent être à base 40°,
épaule −20°, coude 55°, poignet 30° ». Cette posture est ajoutée à ce que SmolVLA reçoit, à côté de sa
posture actuelle.

```mermaid
flowchart LR
    V["Vision + ArUco<br/>« pièce en (8 ; 3) cm »"] --> T["Traducteur<br/>« base 40°, épaule −20°,<br/>coude 55°, poignet 30° »"]
    T --> S["SmolVLA v2<br/>posture actuelle<br/>+ posture cible<br/>→ « pour moi, c'est là »"]
    S --> B["Bras"]
```

**Ce qu'il faut pour qu'il apprenne :**
- **Un entraînement**, de toute façon prévu pour la v2. SmolVLA accepte jusqu'à 32 valeurs d'état et
  n'en utilise que 6 : on en ajoute 4, sans rien changer à sa structure (vérifié dans le code).
- **Les postures cibles d'entraînement sont gratuites** : dans chaque démo, on connaît la vraie posture
  au moment où la pince se ferme.
- **Des scènes où la posture cible est indispensable**, sinon il l'ignore (avec une seule pièce,
  l'image suffit) : les épisodes à plusieurs pièces, et des **pièces collées dans les images** des
  démos existantes, comme pour le premier essai.
- **Une partie des postures cibles venant du traducteur** plutôt que de la vraie posture, pour qu'il
  tolère ses petites erreurs.

**Comment on saura que ça marche :** on entraîne deux v2, une avec la posture cible et une sans, et on
compare leur taux de bonne pièce sur les mêmes scènes à plusieurs pièces.

La v2 regroupe aussi le reste :
- des enregistrements dans le **montage de référence** (celui du cercle), formes mélangées, marqueurs
  ArUco en place, micro-variations des caméras ;
- des pièces posées **partout**, coins compris ;
- une augmentation d'images plus forte.

On ne paie pas avant d'avoir **testé v1** (séance du 19 octobre : [seance-2026-10-19.md](seance-2026-10-19.md)).

## 7. L'ordre

```mermaid
flowchart LR
    A["✅ Traducteur<br/>testé sur les démos"] --> B["19 oct.<br/>Tester v1 par forme<br/>+ T8 bras en mouvement"]
    B --> C["Coller ArUco<br/>calibrer les 20 points"]
    C --> D["Enregistrer la v2<br/>montage du cercle"]
    D --> E["Préparer : posture cible<br/>+ pièces collées"]
    E --> F["Entraîner v2<br/>avec et sans cible"]
    F --> G["Garde-fous 3-Monkeys<br/>+ contrôle 3D<br/>puis P-Robo"]
```
