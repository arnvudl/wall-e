# ADR-003 : documentation rangée par processus, schémas Mermaid

- Statut : **accepté par Arnaud le 04/12/2026** (« 9 c'est good », « point rouge », « Mermaid dans un 1er temps »)
- Auteur : Werner Vogels
- Périmètre : `docs/`, `README.md`, `AGENTS.md`, renvois `docs/...` dans les commentaires du code. Aucun changement de comportement du programme.

## Contexte

Relecture complète de `docs/` le 03/12 (12 fichiers) :

- **Contradictions** : deux zéros pour Romo (coin du quadrillage dans `repere-echange.svg` et `depose-orientee-et-tcp-ip.md` §13 ; point rouge dans le code et `communication/README.md`) ; bruit du modèle 0,55 dans le code (`auto/noise.py`) contre 0,8 ou 1 dans `README.md` et `strategie.md` ; angle hexagone/étoile encore décrit par comptage des coins (`rapport-technique.md` §10.1) alors que `83dc575` lit tout le contour ; protocole JSON (`depose-orientee…` §7-11) jamais codé, remplacé par le protocole texte de Pierre.
- **Liens morts** : `v1.md`, `tableau/`, `defi-3-singes.md`, `seance-2026-10-19.md` (supprimés de `docs/` par `2c9eb06` ; restaurés dans `docs/archive/` le 04/12), cités par `README.md`, `AGENTS.md`, `strategie.md` et ~12 docstrings ; « section 9.2 » inexistante.
- **Empilement** : le paragraphe « firm grip » collé dans 3 documents ; mises à jour de décembre ajoutées en tête de documents datés d'octobre/novembre ; YOLO cité alors qu'il n'est pas utilisé ; `figures/3-monkeys-flux.svg` orphelin.

Cause : aucune règle ne lie un commit de code à la doc qui le décrit.

## Décision

1. **Neuf schémas courts, un fichier par processus**, dans `docs/architecture/` :
   `00-carte`, `01-preparer-seance`, `02-voir-pieces`, `03-choisir-piece`, `04-prendre`, `05-deposer-verifier`,
   `06-echanger-romo`, `07-donnees-entrainement`, `08-tester-sans-bras`.
   Chaque fichier : un schéma Mermaid de **10 cases au plus**, 5 à 10 lignes d'explication, la liste des fichiers
   sources, ce qui n'est pas validé sur le bras. Garde-fous en rouge dans le schéma où ils agissent ; réglages de
   la page là où ils s'appliquent.
2. **Repère Romo : le point rouge fait foi** (`calibration/link/romo_frame.json`, +X droite, +Y haut, mm 0-100,
   angle -180..179). Le repère `exchange_bottom_left` et `repere-echange.svg` passent en archive. L'écart de 16 mm
   en Y avec `calibration/twin/scene.json` reste **non vérifié à la règle** et doit être écrit comme tel.
3. **Rangement** (rien n'est effacé ; Git garde l'historique) :
   - `docs/README.md` : index d'une page ;
   - `docs/guides/` : `entrainement-runpod`, `outils`, `seance-pince-v4` ;
   - `docs/adr/` : inchangé, statut d'ADR-001 à corriger d'après `historique-idees.md` ;
   - `docs/historique-idees.md` : gardé, lignes du 30/11 mises à jour (hexagone côté plat et tri des non-conformes : codés) ;
   - `docs/archive/` : `audit-cpu-gpu-2026-11-17`, protocole JSON (§7-11 de `depose-orientee…`), `3-monkeys-flux.svg`,
     `repere-echange.svg`, parties d'octobre de `strategie.md` ;
   - `rapport-technique.md` et `strategie.md` allégés : ils renvoient aux schémas au lieu de répéter.
4. **Règle ajoutée à `AGENTS.md`** : tout commit qui change un processus met à jour son fichier
   `docs/architecture/0X-…md` (schéma et fichiers sources) dans le même commit, en plus du `CHANGELOG.md`.
5. **Push direct autorisé par Arnaud** pour ce rangement, puis avance rapide de `main` sur `andrej/pince-v4`.

## Alternatives écartées

| Option | Pourquoi pas |
|---|---|
| Un seul gros schéma | illisible ; refusé par Arnaud |
| Un seul `architecture.md` avec 9 sections | Arnaud préfère découper |
| SVG dessinés | plus jolis mais ne se relisent pas dans un diff ; plus tard si besoin |
| Supprimer les vieux documents | règle « corbeille uniquement » ; l'archive coûte peu |

## Conséquences et risques

- Un commit de code coûte quelques minutes de plus (schéma à jour).
- **`main` reçoit 9 commits jamais essayés sur les deux robots** (firm grip par défaut, tri orchestré par Romo, angle
  par contour). Tim doit le savoir avant sa prochaine séance sur `main`.
- Les schémas décrivent le code, pas une précision mesurée : chaque fichier garde sa ligne « non validé ».

## Critères d'acceptation

1. Aucun lien `docs/...` mort dans `README.md`, `AGENTS.md`, `docs/` et le code (vérifié par un script).
2. Chaque schéma compile en Mermaid et compte 10 cases au plus.
3. Plus aucune contradiction de la liste « Contexte » (zéro Romo, bruit, angle, protocole).
4. `pytest` vert ; aucun fichier `.py` modifié hors docstrings.
5. `main` = `andrej/pince-v4` après le push, sans réécriture d'historique.
