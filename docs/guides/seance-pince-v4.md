# Séance « pince v4 » sur le PC de Tim

But : savoir si les **nouveaux doigts imprimés** et la **fermeture lente** prennent mieux les pièces que la pince d'avant.
On compare **avant / après** avec le même nombre d'essais. Rien de ce qui suit n'a encore été essayé sur le bras.

> Pour un assistant (ChatGPT, Claude…) qui aide Tim : ce document suffit. Le code concerné est
> `robot_control/target/finish.py` (fermeture), `robot_control/target/trial.py` (`GraspWatch`, règle « pièce tenue »),
> `robot_control/link/fingers.py` (plages par paire de doigts) et `scripts/fingers_report.py`. Règles du dépôt : `AGENTS.md`
> (ne jamais toucher à `main` sans accord, jamais de mouvement du bras sans accord humain).

## 0. Préparer le PC (une fois)

```powershell
cd <dossier du projet>
git fetch
git checkout dev
.venv\Scripts\python.exe -m pytest -q
```

Les tests doivent tous passer (864 sur le PC d'Arnaud le 02/12). La branche contient aussi le panneau Romo et le nettoyage.
Le modèle 3D du bras doit être présent (voir `README.md`, « Modèle 3D du bras »).

## 1. Deux mesures avant tout essai (sans faire bouger le bras)

1. **Longueur du bout de pince.** Pince **hors tension**, à la règle : de combien de mm le nouveau doigt dépasse (ou recule)
   par rapport à l'ancien. À noter. Si l'écart dépasse 3 mm, le mode « geometry » visera à côté : le laisser sur « firm grip ».
2. **Pince fermée à vide.** Menu 1 (Lancer la cellule), bras au repos, pince fermée, rien dedans : relever le pourcentage de la
   pince affiché (journal ou page). À noter. Au-dessus de 8 %, la cellule refuse de démarrer un essai : vérifier la calibration
   (menu 4 → 3 → Réinstaller les calibrations du dépôt) et que rien ne bloque les doigts.

## 2. Réglages de la page

| Réglage | Valeur |
|---|---|
| Approach speed | **0,5** |
| Gripper speed | **1** (sinon il ralentit aussi la fermeture et fausse la comparaison) |
| Finish grasp (v4) | **firm grip** |
| Close time | **0,2** pour la série « avant », **1** pour la série « après » |
| Max attempts | 1 (on compte la réussite au premier essai) |

Tout le reste : ne pas toucher.

## 3. Les séries (environ 1 h)

Une pièce à la fois, posée **au même endroit** pour les deux séries, au milieu de la zone de prise. Mains hors du tapis
pendant que le bras bouge, main près de « Éteindre le robot ». En cas de choc ou de bruit anormal : couper l'alimentation.

| Série | Doigts | Close time | Essais |
|---|---|---|---|
| A (avant) | anciens doigts **ou** nouveaux doigts | 0,2 | 5 par forme (rond, hexagone, étoile, triangle) |
| B (après) | nouveaux doigts plats larges | 1 | 5 par forme, mêmes positions |
| C (si le temps) | nouveaux doigts plats larges | 1,5 | 5 par forme |
| D (si le temps) | doigt fixe en V | 1,5 | 5 par forme |

Noter sur papier, pour chaque essai : forme, prise oui/non, remarque (glisse, tourne, rebondit, tombe pendant le transport).
Le journal `robot_control_data\auto\essais.jsonl` garde aussi chaque essai (forme, distance, résultat, ouverture de la pince).

**Lire le résultat** : 20 essais ne prouvent pas un taux, ils montrent une tendance. 5 réussites sur 5 donnent seulement
« au moins environ 55 % » avec 95 % de confiance. Pour annoncer 99 %, il faut environ 300 réussites d'affilée.

## 4. Après les séries : les plages « pièce tenue »

Avec les nouveaux doigts, la pince ne s'arrête plus au même pourcentage sur une pièce. Le programme utilise encore la règle
des anciens doigts (5 à 20 %) tant que ce n'est pas mesuré : le journal de la cellule l'écrit au premier essai.

```powershell
.venv\Scripts\python.exe scripts\fingers_report.py --closed <valeur de l'étape 1.2>
```

L'outil affiche, par paire de doigts et par forme, les ouvertures vues sur les prises confirmées par la caméra, et une plage
proposée. Il n'écrit rien. Avec au moins 5 prises par forme, recopier les plages à la main dans
`robot_control_data\link\fingers.json` (propre à ce PC, pas dans Git) :

```json
{"active": "plats-L",
 "pairs": {"plats-L": {"closed_reading": 1.0,
                       "held": {"ROND": [6.5, 11.5], "HEXAGONE": [8.0, 13.0], "ETOILE": [7.0, 12.0], "TRIANGLE": [6.0, 11.0]}}}}
```

Les valeurs ci-dessus sont des **exemples**, pas des mesures. `closed_reading` = la valeur de l'étape 1.2. Une plage qui commence
à moins de 3 points de cette valeur est refusée. Pour la paire en V, ajouter une autre entrée (par exemple `"V90"`) et changer
`"active"`. Relancer la cellule : le journal doit écrire « Doigts : plats-L, pièce tenue mesurée (…) ».

## 5. Ce qu'il faut renvoyer à Arnaud / Andrej

- les deux mesures de l'étape 1 ;
- le tableau des séries (prises sur essais, par forme et par série) et les remarques ;
- la sortie de `fingers_report.py` ;
- toute erreur affichée (copier le texte).

## Pas encore fait

« Geometry » orienté pièce (pointe du triangle, côté plat de l'hexagone) et l'approche sans SmolVLA : plan à venir, pas codé.
La fermeture lente n'a été testée que sans le bras (tests automatiques).

### Mesure Romo automatique après dépose

- [x] Reprises caméra, stabilisation au repos et envoi sans clic testés en logiciel.
- [ ] Après arrêt coordonné des deux robots, fermer puis relancer complètement la cellule.
- [ ] Tester une dépose : stabilisation 1 s, refus éventuel puis reprise 2 s, un seul FORME_PRESENTE reçu par Pierre. Aucun nouveau mouvement avant libération de zone.

### Ajustements après essai du triangle

- [x] Reprise de vision différée, absence non terminale et remise à zéro séparée : tests logiciels.
- [ ] Après arrêt coordonné puis redémarrage : vérifier le bouton des compteurs et les messages de mesure.
- [ ] Vérifier avec Pierre la réception de FORME_ABSENTE après ZONE_OK, puis une nouvelle demande sans redémarrage.

### Validation manuelle

- [x] Validation ciblée et archivage d’image exact testé sans matériel.
- [ ] Après arrêt coordonné puis redémarrage : sur une pièce refusée, cliquer « Valider conforme », puis lancer son mode ou attendre la demande Romo. Vérifier la dépose et la mention opérateur ; revalider après un raté si nécessaire.

### Démo locale

- [x] Choix de durée, arrêt après pièce et attente des cases libres : tests logiciels sans mouvement.
- [ ] Après arrêt coordonné puis redémarrage, Romo éteint : sélectionner 2 min et lancer la démo, contrôler l’enchaînement.
- [ ] Tester Pause avant de libérer la zone ; ne pas intervenir dans le passage du bras pendant la marche.

- [x] Correctif logiciel : tri démo aux cases habituelles, compteur au trajet terminé et bouton de conformité visible.
- [ ] Valider sur le bras : conforme par forme, non-conforme poubelle, compteurs exacts et durée démo.


### Comparatif DJI, sans Pierre — 7 décembre

- [x] Connexion webcam DJI en portrait et capture sans robot ; hauteur annoncée : 63 cm.
- [x] Référence DJI séparée, tapis vide confirmé ; références existantes intactes.
- [x] Tests logiciels du comparatif, acquisitions indépendantes et absence de lien Romo dans ce mode.
- [ ] Fermer la session normale. Lancer `so101 auto --compare-dji CONFIG` avec le fichier annoncé lors de la préparation ; garder Pierre immobile/hors de l’échange.
- [ ] Premier cycle : une pièce conforme dans la prise, choisir sa forme. Après dépose, lire les deux résultats dans Journal. Le programme force la pause ; retirer la pièce seulement bras au repos, avant le prochain cycle.
- [ ] Couvrir les quatre cases : régler la case de la forme dans Réglages, cliquer Appliquer avant l’essai. Ne mettre qu’une pièce dans l’échange.
- [ ] Pour chaque case : cercle une pose ; triangle trois orientations différentes (par exemple 0/90/180°), étoile trois (0/24/48°), hexagone trois (0/20/40°). Total : 40 déposes si chaque combinaison est essayée une fois. Noter les angles réels ; les angles de prise peuvent changer pendant le transport.
- [ ] Ajouter des positions près des bords et refaire les cas refusés en conservant les premiers échecs dans le bilan.
- [ ] Vérifier quelques positions/angles connus à la règle ou sur gabarit : deux caméras d’accord ne prouvent pas l’exactitude.
- [ ] Comparer les résultats `results.jsonl` et `summary.json` du dossier annoncé, avec `python scripts/dji_compare.py report DOSSIER_SESSION`. Ne pas conclure 100 % à partir du seul triangle ou des seules paires qui réussissent.

Premier lot réel avec le nouveau fond : triangle reconnu correctement sur 1/7 images, mesure complète refusée.
Le test du cycle robot n’a pas été lancé par l’agent. Pour revenir au fonctionnement normal : quitter puis relancer
`so101 auto` sans l’option comparatif.

- [x] Corriger la course entre fin de dépose et repos mesuré : attente bornée 5 s, puis 1 s stable ; « non acquis » séparé des échecs caméra.
- [ ] Relancer un cycle comparatif après ce correctif et vérifier que les deux acquisitions démarrent réellement.


### DJI à 26 cm, repère fixe
- [x] Dimensions intérieures du carré confirmées par Tim : 100 × 100 mm.
- [x] Nouvelle référence DJI vide à 26 cm, profil séparé ; un ArUco visible suffit dans ce mode expérimental.
- [x] Tester les gardes de mouvement et la projection à la hauteur de pièce ; rejouer les sept images proches sur le repère à lignes ajustées.
- [x] Résoudre le découpage couleur dans le comparatif DJI : trois lots du triangle rejoués et un lot neuf en direct passent.
- [ ] Vérifier X/Y à la règle et en comparaison avec la caméra actuelle, puis seulement relancer le cycle complet sans Pierre.
La commande de préparation est `python scripts/dji_compare.py prepare --height-cm 26 --fixed-square --square-mm 100 100`.
Le profil à utiliser est celui annoncé après la préparation ; ne pas réutiliser le profil à 63 cm.

- [x] Conserver et comparer les X/Y même si la caméra actuelle ne détermine pas la pointe.
- [ ] Relancer un cycle automatique avec le profil fixe à 26 cm et vérifier les écarts X/Y dans Journal ; confronter quelques poses à la règle/au rapporteur.

- [x] Rejouer le cycle complet : deux mesures valides après garde ArUco robuste ; distance 3,36 mm et angle 3°.
- [ ] Relancer un cycle avec le garde robuste puis varier la position ; ne pas corriger le repère sur une seule paire.

- [x] Essayer les quatre formes : mesure complète native dessus 1/4, DJI 3/4 ; conserver les images.
- [x] Corriger/rejouer le cercle et le contrôle du ruban : DJI 4/4 sur les mêmes images ; pas une nouvelle campagne indépendante.
- [ ] Confirmer sur une nouvelle dépose du cercle, puis vérifier des positions connues dans les quatre cases.


### Série indépendante de dix cas et rangement DJI
- [x] Sauvegarder la référence exacte du profil 26 cm : `alignment/reference.png`, metadata et aperçu avec guides.
- [x] Préparer `python scripts/dji_compare.py align CONFIG` : contours/mélange/direct, caméra seule, sans moteurs.
- [x] Corriger la dérive stable mesurée sur le marqueur et le contrôle du ruban masqué par les pièces ; garder images et calibration originales.
- [x] Afficher les propositions combinées (sources X/Y et angle) sans pilotage : rejeu 8/8, cinq accords XY entre 0,47 et 2,45 mm.
- [x] Après redémarrage avec les correctifs, faire 4 triangles aux orientations variées, 2 cercles, 2 hexagones, 2 étoiles. Retirer chaque pièce après le bilan. Garder les refus, sans remise à zéro pendant la série.
- [ ] Le lendemain : remettre la DJI en portrait et au même champ/zoom, environ 26 cm ; carré vide, bras au repos ; lancer le guide et chercher le vert. Fermer avec Q avant le comparatif.
- [ ] Confirmer quelques positions connues à la règle et l’orientation du triangle au rapporteur avant utilisation de la proposition combinée avec Pierre.

- [x] Série réelle comparative : Logitech 6/10, DJI 8/10 ; secours de reconnaissance Logitech et coordonnées explicites dans les logs ajoutés.
- [x] Confirmer en direct le secours Logitech : deuxième série réelle Logitech 6/10, DJI 9/10, combinaison 10/10.
- [ ] Comparer à des positions et orientations connues pour la précision absolue.

- [x] Préparer la commande `dji_compare.py measure CONFIG --shape triangle`, caméra seule, et les preuves locales `outputs/pia-dji-2026-12-07.zip`. La photo triangle possède une pose mesurée, pas une vérité terrain indépendante.

- [x] 8 décembre : nouvelle référence DJI à 26 cm, paysage 1920 × 1080 utile, profil `176edf3b175247689a8d4ecba25fbb1b` et lot triangle live 7/7.
- [x] Raccorder la sélection combinée aux propositions et confirmations fraîches Romo ; activer le profil local pour `so101 auto`.
- [ ] Tester le cycle complet des deux bras avec le fournisseur combiné, en observant les logs de sources et l’envoi unique à Pierre.

- [x] Intégrer la DJI activée comme quatrième vue à valider dans le contrôle du menu 1 ; annulation bloquante, capture libérée avant démarrage.
- [ ] Confirmer en séance les quatre validations successives et le lancement après Entrée sur la DJI.

- [x] Diagnostiquer le premier lancement 4 caméras : trois natives validées, DJI ouverte puis erreur de paquet vidéo ; récupération bornée ajoutée sans réutiliser les anciennes images du guide.
- [ ] Confirmer que le contrôle DJI reprend après une erreur vidéo isolée, puis valider avec Entrée.

- [x] Simplifier le démarrage DJI : Entrée confirme manuellement le placement, sans blocage sur les indicateurs du guide ; contrôles de mesure production conservés.

- [x] Refaire la référence DJI après dérive observée 33,8 px, profil `a0800855df3340ae98b61fd73ce01ad5`, marges 12/2,5/1,5 px ; deux lots hexagone live passent, sélection DJI seule valide sans TCP.
- [ ] Redémarrer la production avec ce nouveau profil et confirmer l’envoi effectif à Pierre après deux mesures fraîches.

- [x] Accélérer la métrologie DJI (rejeu six lots avec mêmes poses/refus), ajouter les durées aux logs.
- [x] Ajouter les corrections opérateur conforme ↔ non conforme, testées sans matériel.
- [x] Activer localement le tri parallèle après confirmation Pierre/Tim des trajets séparés ; échanges TCP simulés testés.
- [x] Envoyer et vérifier l’enregistrement brut `20261208-101835` sur le dataset privé du 8 décembre.
- [ ] Relancer la cellule, contrôler le délai fin de dépose → envoi et le tri poubelle pendant la prise de Pierre avec le montage validé.

- [x] Diagnostiquer les refus de 11 h 18 et rejouer le lot Logitech [18,10,39] ; priorité native complète et envoi automatique sur un lot stable testés sans matériel.
- [x] Figer le premier verdict, conserver les corrections opérateur et actualiser les positions ; tests de présence, absence et remplacement de verdict.
- [ ] Relancer la cellule et vérifier le temps complet dépose → réception Pierre, puis le verdict fixe en séance.

- [x] Ajouter les scores des trois pointes, les diagnostics par image et la photo numérotée ; tests synthétiques et rejeu de cinq poses enregistrées.
- [ ] Relancer la cellule, comparer les flèches des photos à la pointe attendue et vérifier l’angle réellement reçu et transformé chez Pierre.

- [x] Annuler les médianes après retour négatif en séance ; restaurer la méthode par scores d’e83846c.

- [x] Dernier cours avant examen : pousser tous les commits sur dev et conserver localement le point de reprise 2f3920a, projet complet et modèles disponibles, avec manifeste SHA256 et instructions de restauration.
