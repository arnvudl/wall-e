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
position de repos, comme à l'entraînement, et on ne le réentraîne pas. Notre programme peut **choisir**
parmi ses gestes, les **vérifier**, les **refuser**, et en dernier recours les **corriger un peu**.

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

## 6. Ce qui demandera un (seul) réentraînement

Le modèle v1 a appris avec un seul montage par forme et des pièces posées sur 9 points. Pour qu'il
**tolère** un montage différent à chaque séance, **un** réentraînement (v2) regroupera tout :

- des enregistrements sur **plusieurs séances**, formes mélangées, marqueurs ArUco en place ;
- des pièces posées **partout**, coins compris ;
- une augmentation d'images plus forte.

On ne paie pas avant d'avoir **testé v1** (séance du 19 octobre : [seance-2026-10-19.md](seance-2026-10-19.md)).

## 7. L'ordre

```mermaid
flowchart LR
    A["✅ Traducteur<br/>testé sur les démos"] --> B["19 oct.<br/>Tester v1<br/>+ carte de réussite<br/>par position"]
    B --> C["Sans bouger le bras :<br/>32 propositions face<br/>à 2 pièces"]
    C --> D["Coller ArUco<br/>calibrer à la main"]
    D --> E["Sélection<br/>+ « pas là »<br/>+ dire non"]
    E --> F["Contrôle 3D<br/>caméras gauche/droite"]
    F --> G["v2 : 1 entraînement<br/>puis P-Robo"]
```

Le test décisif est le troisième : **face à deux pièces, est-ce que SmolVLA propose des gestes vers
les deux ?** S'il ne propose jamais la bonne, choisir parmi ses gestes ne sert à rien. On le saura sans
même faire bouger le bras.
