# Stratégie : la version simple

Pôle IA · état au 12 octobre 2026. Ce qu'on veut construire et comment, sans jargon. Le détail et les
sources sont dans [rapport-technique.md](rapport-technique.md) ; ce qui est déjà fait, dans [v1.md](v1.md).

## 1. L'idée générale : chaque brique fait ce qu'elle sait faire

```mermaid
flowchart LR
    CAM["3 caméras"] --> VIS["VISION<br/>YOLO + OpenCV<br/>quelles pièces, où,<br/>conformes ou non"]
    VIS --> ORC{{"ORCHESTRATEUR<br/>(notre programme)<br/>choisit la pièce"}}
    ORC -- "consigne + pièce choisie" --> SEL["SÉLECTION<br/>du bon geste"]
    SEL --> VLA["SmolVLA v1<br/>propose des gestes"]
    VLA --> SEL
    SEL --> BRAS["Bras SO-101<br/>saisit la pièce"]
    BRAS -- "pince fermée" --> REJ["TRAJET REJOUÉ<br/>vers la poubelle<br/>ou une case d'échange"]
    REJ --> PR["P-Robo (Stäubli)<br/>« pièce X en case k »"]
```

- **La vision décide QUOI** : quelle pièce, où elle est, si elle est conforme.
- **Le modèle appris décide COMMENT** saisir : c'est la partie « imitation » demandée par l'énoncé.
- **La dépose est rejouée** : un trajet enregistré une fois au leader, toujours le même, donc précis.
- **Notre programme fait le lien** et prévient le P-Robo.

## 2. Le problème du professeur, avec les 3 singes

> « Le modèle ne sait pas où sont vos pièces. »

Notre système, ce sont **trois singes qui n'ont chacun qu'un seul talent**. Les 3 singes de la sagesse
ont chacun *un* sens bouché ; les nôtres n'en ont chacun *qu'un* qui marche, et c'est leur échange qui
fait le travail.

| Singe | Qui | Son seul talent | Ce qui lui manque |
|---|---|---|---|
| 🙈 **Celui qui voit** | La vision (caméras + YOLO + OpenCV) | Voit **toutes** les pièces, où elles sont, lesquelles sont bonnes | Ne connaît pas la mission, ne bouge pas |
| 🙊 **Celui qui parle** | L'orchestrateur : **vous** pendant les tests (vous choisissez la pièce, la consigne), puis notre programme | Connaît la mission, **décide**, donne les ordres | Ne voit pas les images, ne bouge pas |
| 🙉 **Celui qui obéit** | Le bras (SmolVLA) | **Exécute** le geste | **Regarde sans savoir quelle pièce on veut** |

```mermaid
flowchart LR
    V["🙈 Celui qui voit<br/>vision"] -- "étoile 1 en (3, 1)<br/>étoile 2 en (3, 3), ratée" --> P["🙊 Celui qui parle<br/>orchestrateur"]
    P -- "« Pick the defective star… »<br/>+ ??? laquelle ???" --> O["🙉 Celui qui obéit<br/>bras SmolVLA"]
    O --> T["Table"]
```

**Le problème, en une phrase : comment le bras va-t-il chercher LA pièce que le chef a choisie, quand il
y en a plusieurs sur la table ?**

Dit avec les singes : celui qui parle sait quelle pièce il veut (l'étoile en (3, 3)). Mais celui qui obéit
ne comprend **ni les coordonnées, ni « gauche / droite », ni « la plus grande »** : il ne connaît que des
phrases comme « prends l'étoile verte », et il a toujours été dressé avec **une seule pièce** sur la
table. Avec une pièce, il la trouve. Avec plusieurs, rien ne lui dit laquelle prendre : il peut partir
vers n'importe laquelle. Le cas le plus difficile est celui de deux pièces **identiques** (deux étoiles
vertes, dont une trop grande), parce que même la consigne ne peut pas les départager.

## 3. Notre réponse (« 3-Monkeys ») : le bras propose, celui qui parle choisit

On ne lui apprend pas un nouveau langage (ce serait réentraîner) : **on le guide en choisissant parmi
ce qu'il sait déjà faire**. Nom de travail : **3-Monkeys** : on ne le garde que si les tests confirment
que ça marche. Version jeu, pour l'expliquer à n'importe qui : [defi-3-singes.md](defi-3-singes.md).

```mermaid
flowchart TD
    V["Vision : étoile 1 en (3, 1) cm<br/>étoile 2 en (3, 3) cm, trop grande"] --> O["Orchestrateur :<br/>« je veux l'étoile 2 »"]
    O --> P["SmolVLA propose 8 gestes<br/>(au hasard : certains vers l'étoile 1,<br/>d'autres vers l'étoile 2)"]
    P --> C1["Contraste (idée de TAG) :<br/>on efface l'étoile 2 de l'image<br/>et on regarde où le bras irait SANS elle"]
    C1 --> S["On garde le geste qui va<br/>vers l'étoile 2 et PAS<br/>là où il irait sans elle"]
    P --> S
    S --> B["Le bras exécute ce geste"]
```

Quatre idées, prises dans la recherche récente, **sans réentraîner le modèle** :

| Idée | En une phrase | Sources |
|---|---|---|
| **Masquer les autres pièces** | Le modèle ne voit plus que la bonne pièce, comme à l'entraînement | CGVD (2026) |
| **Plusieurs propositions, on garde la meilleure** | Le modèle tire ses gestes au hasard : on lui en demande 8 et on choisit | V-GPS (CoRL 2024), TACO (2025) |
| **Un point désigne la cible** | On garde le geste qui se dirige vers la pièce choisie par nos coordonnées | ITPS (ICRA 2025), OmniGuide (2026) |
| **« Bah non, c'est pas là »** | On efface la pièce choisie de l'image : là où le bras irait **sans** elle, c'est **pas** la bonne direction | PCD (ICLR 2026), TAG (2026) |

**Ce qui est à nous :** ces quatre idées sont publiées. Les autres équipes de recherche repèrent la cible
en 3D (capteur de profondeur, modèle du bras) ; nous n'avons que des webcams. Notre **carte de saisie**,
apprise sur nos propres démonstrations, traduit « la pièce est en (3, 3) cm » en « le bras doit prendre
telle posture ». C'est elle qui rend l'assemblage possible sur notre matériel, pour **deux pièces
identiques**.

**« Effacer »** = remplacer les pixels de la pièce par ceux d'une **photo de la table vide** prise en début
de séance, comme une gomme. La pièce reste sur la table ; seule l'image donnée au modèle change.

**Et le masquage ?** Effacer **toutes les autres** pièces pour que le modèle n'en voie qu'une marche
bien (de 43 à 77 % de réussite dans une publication de 2026), donc **on le fait aussi**, en premier,
quand les pièces sont séparées. Mais il ne sait pas séparer deux pièces **collées** ou **empilées** :
effacer la voisine abîmerait la bonne. C'est là que la sélection et le contraste prennent le relais.

| Scène | Ce qu'on fait |
|---|---|
| Pièces séparées | masquage seul |
| Une pièce collée à la cible | masquage des autres, puis sélection + contraste |
| Pièces empilées | sélection + contraste, on prend celle du dessus |

Détail, formules et sources : [rapport-technique.md](rapport-technique.md).

**Coût mesuré ✅** sur nos cartes de 8 Go : 1 geste 828 ms, 8 propositions ~1,1 s, 16 propositions
(8 + contraste) 1,4 s, pour 1,67 s de mouvement. Ça tient.

## 4. Les coordonnées et les marqueurs ArUco

```mermaid
flowchart LR
    M["4 marqueurs ArUco<br/>collés sur le tapis"] --> H["OpenCV retrouve les marqueurs<br/>à chaque démarrage"]
    H --> T["Conversion<br/>pixel → cm sur la table"]
    T --> Q["Position de chaque pièce<br/>+ case (1 à 3 × A à C)"]
```

Le matériel est remonté à chaque séance : la caméra n'est jamais au même endroit. Les marqueurs
**voyagent avec le tapis** : à chaque démarrage, le programme retrouve tout seul le lien entre l'image et
la table. Les cases (1 à 3 × A à C) servent à l'orchestrateur, au P-Robo et au rapport.

## 5. La poubelle, sans réentraîner

Le modèle **saisit** (le même geste pour une pièce conforme ou non). Dès que la pince est fermée sur la
pièce, on coupe le modèle et on **rejoue un trajet enregistré une fois** : vers la poubelle, ou vers la
case k de la zone d'échange.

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
    A["19 oct.<br/>Tester v1"] --> B["Coller ArUco<br/>table vide"]
    B --> C["Sélection :<br/>8 propositions<br/>+ coordonnées"]
    C --> D["+ contraste<br/>(TAG)"]
    D --> E["Trajets rejoués<br/>poubelle / cases"]
    E --> F["v2 : nouvelles<br/>données, 1 entraînement"]
    F --> G["Orchestrateur<br/>+ P-Robo"]
```
