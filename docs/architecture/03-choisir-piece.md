# 3 · Choisir la pièce

Hors attente de mesure Romo, à chaque tour, la file d'attente reprend les pièces vues (2). Une pièce déjà dans la zone d'échange ou dans la poubelle
est faite : elle sort de la file. Les autres attendent, la plus proche du bras en premier. Une pièce ratée autant de fois
que le réglage « essais » (2 par défaut) est mise de côté pour ne pas bloquer les autres ; « Effacer le journal » la
remet dans la file. Après un raté, le bras ne reprend que la même pièce, retrouvée à 6 cm près. Sinon il s'arrête et
demande de vérifier le tapis.

Trois façons de choisir la cible :
- **normal** : la première de la file ;
- **une forme demandée** sur la page : seulement une pièce conforme de cette forme ;
- **poubelle** : les non-conformes, l'une après l'autre.

Quand Romo est actif, c'est lui qui décide (6) : il impose « poubelle » en phase `LIBRE` et la forme demandée en phase
`DEPOSE`. Dans les autres phases, notre bras attend. Après dépose ou pendant une correction, le contrôleur actualise seulement la vue brute et les compteurs ; il ne recalcule plus la file ni la vision de prise. La mesure dédiée Romo continue selon sa cadence (6).

```mermaid
flowchart TD
  ATTENTE{"Dépose Romo<br/>en attente de mesure ?"} -- oui --> REPOS["Mesure dédiée (6)<br/>vue brute, sans vision de prise"]
  ATTENTE -- non --> PIECES["Pièces vues (2)"]
  PIECES --> FILE["File : hors zone d'échange<br/>et poubelle, la plus proche d'abord"]
  FILE --> MODE{"Qui choisit ?<br/>validation opérateur possible"}
  MODE -- "page : normal, forme, poubelle" --> MIS
  MODE -- "Romo actif" --> ROMO["LIBRE → poubelle<br/>DEPOSE → forme demandée<br/>absente : observer 6 s<br/>sinon : on attend"]
  MIS{"Mise de côté ?<br/>essais max atteints"}
  ROMO --> MIS
  MIS -- non --> CIBLE["Cible + case de sa forme"]
  CIBLE --> MARCHE{"Marche ?"}
  MARCHE -- oui --> PRENDRE["4 · Prendre"]
  class MIS,MARCHE guard
  classDef guard fill:#fde2e2,stroke:#c00,color:#600
```

Case de chaque forme (réglable sur la page) : étoile `case_1_1`, triangle `case_1_2`, hexagone `case_2_1`,
cercle `case_2_2`. Non conforme : poubelle.

**Fichiers sources** : `robot_control/auto/queue.py` (`waiting_pieces`, `Attempts`, `next_piece`),
`robot_control/auto/controller.py` (`turn`, `queue_of`), `robot_control/auto/cells.py`, `robot_control/auto/runtime.py`
(réglages validés), `robot_control/link/automation.py` (`RomoAutomation.select`).

**Non validé** : deux pièces de même forme vont dans la même case (empilement possible). Le choix imposé par Romo
n'a été essayé qu'en simulation.

Après une prise ratée, si la pièce réservée disparaît ou n’est plus reconnue conforme, Romo attend jusqu’à six secondes de nouvelles observations. Si elle revient, la reprise utilise ses nouvelles coordonnées. Sinon `FORME_ABSENTE` termine la demande et notre bras attend la suivante ; une pièce non conforme n’est pas jetée au milieu de cette demande.

Le bouton « Remettre les compteurs à zéro » remet déposées/jetées/échecs à zéro au prochain tour, après l’essai en cours. Il ne remet ni les essais par pièce ni l’ordre des cases à zéro et n’efface aucun journal.

### Corriger une conformité à la main

Une ligne non conforme, de forme connue et en attente propose « Valider conforme ». Le clic n’émet pas de commande de marche. L’image exacte, la boîte de la pièce, le verdict et les motifs originaux sont conservés dans `robot_control_data/auto/manual-validations/` (JPEG et `labels.jsonl`, hors Git). Au prochain tour, seule une pièce unique de même forme/couleur à moins de 10 mm est validée pour une prise ; l’autorisation expire au bout de 30 secondes et ne survit pas à un redémarrage. Un déplacement ou une ambiguïté exige un nouveau clic. La prise utilise les coordonnées actuelles et les verrous habituels ; le journal distingue la validation opérateur. Les seuils de conformité et SmolVLA restent inchangés : pas d’apprentissage automatique en ligne.
