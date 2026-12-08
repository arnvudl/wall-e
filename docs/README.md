# Documentation

Une page pour savoir où lire quoi. Les schémas décrivent **le code tel qu'il est** ; ce qui n'est pas validé sur le
bras est écrit dans chaque fichier. L'historique de chaque changement est dans [CHANGELOG.md](../CHANGELOG.md).

## Comprendre la cellule : un schéma par processus

| Fichier | Processus |
|---|---|
| [architecture/00-carte.md](architecture/00-carte.md) | **commencer ici** : la carte d'ensemble |
| [architecture/01-preparer-seance.md](architecture/01-preparer-seance.md) | caméras recalées, photo du tapis vide, tests du bras |
| [architecture/02-voir-pieces.md](architecture/02-voir-pieces.md) | image du dessus → pièces conformes ou non |
| [architecture/03-choisir-piece.md](architecture/03-choisir-piece.md) | file d'attente, modes, case de chaque forme |
| [architecture/04-prendre.md](architecture/04-prendre.md) | posture cible, SmolVLA, serrage v4, retrait après un raté |
| [architecture/05-deposer-verifier.md](architecture/05-deposer-verifier.md) | trajet rejoué, lâcher centré, mesure après dépose |
| [architecture/06-echanger-romo.md](architecture/06-echanger-romo.md) | dialogue TCP avec Romo, repère du point rouge, angle envoyé |
| [architecture/07-donnees-entrainement.md](architecture/07-donnees-entrainement.md) | enregistrer, préparer, entraîner, choisir le modèle |
| [architecture/08-tester-sans-bras.md](architecture/08-tester-sans-bras.md) | jumeau, Rerun, Romo simulé, tests |

**Règle** : tout commit qui change un processus met à jour son fichier `architecture/` dans le même commit
([AGENTS.md](../AGENTS.md)).

## Vue d'ensemble et détail

- [strategie.md](strategie.md) : la stratégie en une page, sans jargon.
- [rapport-technique.md](rapport-technique.md) : le détail, les mesures et les sources (perception, modèle, page, limites).
- [historique-idees.md](historique-idees.md) : toutes les pistes, essayées ou non, avec leur résultat.
- [adr/](adr/) : les décisions d'architecture (ADR-001 précision à distance, ADR-002 prise ratée, ADR-003 cette documentation).
- [communication/README.md](../communication/README.md) : le protocole avec Romo, pour le lancer et le lire.

## Guides pratiques

- [guides/entrainement-runpod.md](guides/entrainement-runpod.md) : entraîner sur Runpod sans refaire nos erreurs.
- [guides/outils.md](guides/outils.md) : les outils d'analyse et de données hors du menu.
- [DJI à 26 cm : activation, profil et mesure bras immobiles](guides/outils.md#dji-osmo-action-6-à-26-cm--essai-immobile-et-preuve-pia), avec résolution effective et exemples pour les livrables PIA.
- [guides/seance-pince-v4.md](guides/seance-pince-v4.md) : la séance de comparaison de la pince v4 sur le PC de Tim.

- [Sauvegarde locale du dernier cours avant examen](guides/outils.md#sauvegarde-locale-avant-examen--8-décembre-2026) : version `2f3920a`, copie complète sur le PC de Tim et procédure de restauration.

## Archive

[archive/](archive/) garde les documents dépassés, pour mémoire. Ils ne décrivent plus le programme actuel :

| Fichier | Pourquoi archivé |
|---|---|
| [archive/v1.md](archive/v1.md) | tout ce qui était fait jusqu'au premier modèle (octobre) |
| [archive/strategie-2026-10.md](archive/strategie-2026-10.md) | l'ancienne stratégie longue (« 3-Monkeys »), mises à jour empilées jusqu'au 03/12 |
| [archive/defi-3-singes.md](archive/defi-3-singes.md), [archive/tableau/tableau-3-singes.html](archive/tableau/tableau-3-singes.html), [archive/figures/3-monkeys-flux.svg](archive/figures/3-monkeys-flux.svg) | l'explication « 3 singes » d'octobre |
| [archive/seance-2026-10-19.md](archive/seance-2026-10-19.md) | plan de la séance du 19/10 |
| [archive/depose-orientee-et-tcp-ip.md](archive/depose-orientee-et-tcp-ip.md), [archive/repere-echange.svg](archive/repere-echange.svg) | protocole JSON jamais codé, ancien zéro au coin du quadrillage |
| [archive/audit-cpu-gpu-2026-11-17.md](archive/audit-cpu-gpu-2026-11-17.md) | mesures de calcul du 17/11 |

Les documents plus anciens encore (feuilles de route, checklist) : `git checkout docs-v1 -- docs/`.
