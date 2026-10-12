# Stratégie — la version simple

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

## 2. Le problème du professeur

> « Le modèle ne sait pas où sont vos pièces. »

Avec **une seule pièce**, le modèle va la chercher : il la voit. Avec **plusieurs pièces**, surtout
deux qui se ressemblent (deux étoiles vertes, dont une trop grande), **rien dans ce qu'il reçoit ne dit
laquelle prendre**. Il n'a jamais appris à choisir.

## 3. Notre réponse : le modèle propose, nos coordonnées choisissent

```mermaid
flowchart TD
    V["Vision : étoile 1 en (3, 1) cm<br/>étoile 2 en (3, 3) cm — trop grande"] --> O["Orchestrateur :<br/>« je veux l'étoile 2 »"]
    O --> P["SmolVLA propose 8 gestes<br/>(au hasard : certains vers l'étoile 1,<br/>d'autres vers l'étoile 2)"]
    P --> C1["Contraste (idée de TAG) :<br/>on efface l'étoile 2 de l'image<br/>et on regarde où le bras irait SANS elle"]
    C1 --> S["On garde le geste qui va<br/>vers l'étoile 2 et PAS<br/>là où il irait sans elle"]
    P --> S
    S --> B["Le bras exécute ce geste"]
```

Trois idées, prises dans la recherche récente, **sans réentraîner le modèle** :

| Idée | En une phrase | Source |
|---|---|---|
| **Plusieurs propositions, on garde la meilleure** | Le modèle tire ses gestes au hasard : on lui en demande 8 et on choisit | V-GPS (CoRL 2024) |
| **Un point désigne la cible** | On garde le geste qui se dirige vers la pièce choisie par nos coordonnées | ITPS (ICRA 2025) |
| **« Bah non, c'est pas là »** | On efface la pièce choisie de l'image : là où le bras irait **sans** elle, c'est **pas** la bonne direction | TAG (2026) |

**« Effacer »** = remplacer les pixels de la pièce par ceux d'une **photo de la table vide** prise en début
de séance, comme une gomme. La pièce reste sur la table ; seule l'image donnée au modèle change.

**Différence avec l'autre groupe :** eux effacent **toutes les autres** pièces (masquage) pour que le
modèle n'en voie qu'une. Nous gardons la scène entière et nous **orientons** le choix. Le masquage reste
notre filet de sécurité.

**Coût mesuré ✅** sur nos cartes de 8 Go : 1 geste 828 ms, 8 propositions ~1,1 s, 16 propositions
(8 + contraste) 1,4 s, pour 1,67 s de mouvement. Ça tient.

## 4. Les coordonnées et les marqueurs ArUco

```mermaid
flowchart LR
    M["4 marqueurs ArUco<br/>collés sur le tapis"] --> H["OpenCV retrouve les marqueurs<br/>à chaque démarrage"]
    H --> T["Conversion<br/>pixel → cm sur la table"]
    T --> Q["Position de chaque pièce<br/>+ case (1–3 × A–C)"]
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
