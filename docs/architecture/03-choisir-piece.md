# 3 · Choisir la pièce

À chaque tour, la file d'attente reprend les pièces vues (2). Une pièce déjà dans la zone d'échange ou dans la poubelle
est faite : elle sort de la file. Les autres attendent, la plus proche du bras en premier. Une pièce ratée autant de fois
que le réglage « essais » (2 par défaut) est mise de côté pour ne pas bloquer les autres ; « Effacer le journal » la
remet dans la file. Après un raté, le bras ne reprend que la même pièce, retrouvée à 6 cm près. Sinon il s'arrête et
demande de vérifier le tapis.

Trois façons de choisir la cible :
- **normal** : la première de la file ;
- **une forme demandée** sur la page : seulement une pièce conforme de cette forme ;
- **poubelle** : les non-conformes, l'une après l'autre.

Quand Romo est actif, c'est lui qui décide (6) : il impose « poubelle » en phase `LIBRE` et la forme demandée en phase
`DEPOSE`. Dans les autres phases, notre bras attend.

```mermaid
flowchart TD
  PIECES["Pièces vues (2)"] --> FILE["File : hors zone d'échange<br/>et poubelle, la plus proche d'abord"]
  FILE --> MODE{"Qui choisit ?"}
  MODE -- page --> PAGE["normal · forme demandée<br/>· poubelle"]
  MODE -- "Romo actif" --> ROMO["LIBRE → poubelle<br/>DEPOSE → forme demandée<br/>sinon : on attend"]
  PAGE --> MIS{"Mise de côté ?<br/>essais max atteints"}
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
