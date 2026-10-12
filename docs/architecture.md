# Architecture — vue d'ensemble

Décisions du 12 octobre (avec l'équipe) : **SmolVLA** est le modèle de geste principal (pi0.5 ne tient pas
dans les 8 Go de nos cartes graphiques), **ACT** sert de comparaison. Un **orchestrateur** (un programme
Python, pas un modèle) fait parler la vision, le modèle de geste, le bras et le P-Robo. Pour dire au
bras **quelle** pièce prendre, l'orchestrateur donne au modèle la **position (x, y) en cm** de la pièce
choisie (option A). Détail et pistes écartées : [roadmap-entrainement.md](roadmap-entrainement.md) (le
geste) et [roadmap-vision-tri.md](roadmap-vision-tri.md) (vision, défauts, poubelle).

## 1. Les blocs

```mermaid
flowchart LR
    subgraph Capteurs
        CG["Caméra globale<br/>(au-dessus)"]
        CL["Caméra gauche"]
        CD["Caméra droite"]
    end

    subgraph Vision["VISION — décide QUOI"]
        Y["YOLO<br/>trouve et sépare les pièces<br/>+ leur forme"]
        R["OpenCV<br/>position en cm (homographie),<br/>taille en cm², teinte"]
        Y --> R
    end

    O{{"ORCHESTRATEUR<br/>(programme Python)<br/>choisit la pièce,<br/>écrit la consigne"}}

    subgraph Geste["GESTE APPRIS — décide COMMENT"]
        S["SmolVLA<br/>3 caméras + angles + consigne<br/>+ position (x, y) de la cible<br/>→ angles des 6 moteurs"]
    end

    B["Bras SO-101<br/>(follower)"]
    P["P-Robo (Stäubli)<br/>TCP/IP"]

    CG --> Y
    R -- "liste des pièces :<br/>forme, conforme ?, x/y cm, confiance" --> O
    O -- "consigne fixe<br/>« Pick the defective circle<br/>and place it in the trash »<br/>+ position (x₂, y₂)" --> S
    CG --> S
    CL --> S
    CD --> S
    S -- "actions 30 fois/s" --> B
    B -- "position des moteurs<br/>(pince fermée ? retour au repos ?)" --> O
    O -- "type de pièce + case de dépose" --> P
    P -- "accusé de réception" --> O
```

## 2. Le trajet d'une pièce

```mermaid
sequenceDiagram
    autonumber
    participant Cam as Caméra globale
    participant Y as YOLO + règles
    participant O as Orchestrateur
    participant S as SmolVLA
    participant B as Bras SO-101
    participant P as P-Robo

    Cam->>Y: image de la zone d'alimentation
    Y->>O: pièce 1 : forme, x₁/y₁ cm, taille, teinte, confiance<br/>pièce 2 : forme, x₂/y₂ cm, …
    alt aucune pièce, ou confiance trop faible
        O->>O: attendre / signaler, ne rien bouger
    else pièce choisie (la plus haute si superposées)
        O->>O: conforme ? taille et teinte attendues pour cette forme
        O->>S: consigne "Pick the yellow hexagon and place it in the exchange zone"<br/>ou "... in the trash" + position (xₖ, yₖ) de la pièce choisie
        loop jusqu'au retour au repos (ou délai dépassé)
            S->>B: angles des moteurs
            B->>S: position actuelle + images des 3 caméras
        end
        O->>Cam: nouvelle image : la pièce a-t-elle quitté l'alimentation ?
        alt pièce conforme déposée dans la zone d'échange
            O->>P: type de pièce + case de dépose
            P->>O: OK, je la prends
        else pièce non conforme
            O->>O: compter dans la poubelle
        end
    end
```

## 3. Ce que fait l'orchestrateur, en boucle

```mermaid
stateDiagram-v2
    [*] --> Observer
    Observer --> Choisir: YOLO voit au moins une pièce
    Observer --> Observer: rien / confiance faible
    Choisir --> Juger: pièce la plus accessible (celle du dessus si superposées) → sa position (x, y)
    Juger --> ConsigneEchange: taille et teinte attendues
    Juger --> ConsignePoubelle: plus grande, plus petite ou autre couleur
    ConsigneEchange --> Geste
    ConsignePoubelle --> Geste
    Geste --> Verifier: bras revenu au repos
    Geste --> Arret: délai dépassé ou anomalie
    Verifier --> PRobo: déposée dans l'échange
    Verifier --> Observer: déposée à la poubelle
    Verifier --> Observer: ratée → on retente (max 2 fois)
    PRobo --> Observer: accusé de réception
    Arret --> [*]
```

## 4. De la donnée au modèle

```mermaid
flowchart LR
    L["Démonstrations au leader<br/>menu 5"] --> E["Enregistrements<br/>HEX_1, STAR_2,<br/>TRIANGLE_1, CERCLE_1"]
    E -- "sauvegarde" --> HF1[("Hugging Face<br/>so101_*_1")]
    E --> PR["Préparation menu 7 → 2<br/>fusion + consignes<br/>+ 1 épisode sur 10 en test"]
    E -. "1re image de chaque épisode<br/>vs table vide → (x, y) en cm" .-> PR
    PR --> TR[("formes_v1_train<br/>352 épisodes")]
    PR --> TE[("formes_v1_test<br/>38 épisodes")]
    TR --> T["Entraînement SmolVLA<br/>(validation suivie,<br/>5 sauvegardes)"]
    TR --> TA["Entraînement ACT<br/>serveur de l'école"]
    T --> M[("Modèles sur<br/>Hugging Face, privés")]
    TA --> M
    M --> EV["Tests sur le bras<br/>10 essais / forme<br/>intervalle de Wilson"]
    EV -- "ratés corrigés au leader<br/>(DAgger)" --> E
```

## 5. Pièces non conformes : qui fait quoi

| Défaut | Qui le détecte | Comment |
|---|---|---|
| Autre couleur | règle de teinte | teinte mesurée sur la pièce détectée par YOLO, comparée à la couleur attendue de la forme |
| Plus grande / plus petite | règle de taille | surface en cm² (la caméra globale est fixe et le quadrillage donne l'échelle), comparée à la taille attendue |
| Forme | YOLO | classe de la pièce |

## 6. Dire au bras quelle pièce prendre (option A)

```mermaid
flowchart LR
    P1["Pièce 1<br/>conforme<br/>(x₁, y₁)"]
    P2["Pièce 2<br/>trop grande<br/>(x₂, y₂)"]
    P3["Pièce 3<br/>conforme<br/>(x₃, y₃)"]
    V["YOLO + OpenCV"]
    O{{"Orchestrateur<br/>choisit la pièce 2"}}
    S["SmolVLA"]
    P1 --> V
    P2 --> V
    P3 --> V
    V --> O
    O -- "« Pick the defective circle and place it in the trash »<br/>+ (x₂, y₂)" --> S
    S -- "va chercher la pièce 2" --> P2
```

À l'entraînement, (x, y) est calculé tout seul sur la première image de chaque épisode (une seule pièce,
comparée à la table vide). ACT accepte cette entrée nativement ; pour SmolVLA, x et y sont ajoutés à la
suite des 6 angles des moteurs.

Le **modèle de geste ne juge rien** : il exécute la consigne écrite par l'orchestrateur. Pour qu'il lise
vraiment la destination, **chaque forme doit apparaître avec les deux destinations** dans les
démonstrations (sinon il apprend « étoile = échange » au lieu de lire la consigne).
