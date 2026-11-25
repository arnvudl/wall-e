# ADR-002 : prise ratée, retrait sécurisé et vérification de la prise

Décision du 25/11/2026. Le mode v4 « firm grip » devient le réglage par défaut. Un choix enregistré reste prioritaire. Le serrage intervient à proximité de la posture cible, sans correction géométrique. Son effet sur les prises réelles reste à mesurer.

- Statut : accepté par Arnaud le 25/11 (« Vas-y code »), codé sur la branche `werner/adr-002-prise-securisee`, pas encore essayé sur le bras
- Date : 25/11/2026
- Auteur : Werner Vogels
- Lié à : ADR-001 (précision à distance, jumeau)

## Contexte

Constat d'Arnaud (25/11) : quand la prise rate, le robot ne se met pas en sécurité. Il réessaie là où il est et déplace la pièce visée et ses voisines.

Ce que fait le code aujourd'hui (`robot_control/target/trial.py`, `V2Trial.after_model` et `abort`) :

1. **Raté détecté trop tard.** Une prise vide n'est reconnue qu'après un cycle ouverture-fermeture, puis 12 pas (0,4 s) avec la pince lue sous 3 % **et** l'ordre sous 3 %. Si la pince se referme mal, se referme sur un bord ou si le modèle la rouvre aussitôt, la règle ne se déclenche pas. Le modèle continue alors à « chercher » sur place jusqu'au délai de saisie (30 s depuis le retour aux réglages du 16/11). Pendant ce temps, il pousse les pièces.
2. **Retour au repos en ligne droite dans l'espace des articulations** (`abort` : interpolation sur 3 s de la posture courante vers `REST`). La pince reste basse au début du trajet et balaie le tapis.
3. **Seuil absolu de 3 %.** Une pince qui, fermée à vide, se lit au-dessus de 3 % (cas probable sur le PC de Tim) ne déclenche jamais « prise vide ». Le même décalage fait croire à une pièce tenue (règle `GraspWatch`, 5 à 20 %).
4. **Aucune vérification visuelle.** « Pièce tenue » repose uniquement sur la pince. Un faux « tenue » part déposer à vide, et rien ne compte les essais ratés de façon fiable.

## Décision

Quatre changements, tous dans la boucle d'essai, sans réentraînement.

### D1. Un seul geste de fermeture par essai
Dès que le modèle a ordonné la fermeture (ordre < 10 %) puis la réouverture (ordre > 20 %) sans que `GraspWatch` ait conclu « tenue », l'essai est raté. Le bras arrête de chercher sur place et passe à D2. Le délai de saisie redevient un filet de sécurité : 15 s proposé au lieu de 30.

### D2. Retrait sécurisé : monter d'abord, puis rentrer
En cas d'échec ou d'arrêt :
1. ouvrir la pince ;
2. **monter verticalement** de 6 cm au-dessus de la position courante de la pince. Le calcul de trajectoire existe déjà dans le dépôt (`raise_path` / `ArmKinematics`) ;
3. rejoindre `REST` par le haut.

On ne réessaie jamais sans être repassé par `REST` et sans une nouvelle photo de la scène. C'est déjà le cas dans `controller.py`, qui relit la scène avant la seconde tentative.

### D3. Seuils de pince relatifs à la pince fermée réelle
Au démarrage de la session, bras au repos et pince fermée, on lit la valeur de la pince fermée (`g0`). Les seuils « vide » (`< g0 + 3`) et « tenue » (`> g0 + 5`) deviennent relatifs à `g0`. Si `g0 > 8 %`, le programme affiche « calibration de la pince suspecte » et refuse de démarrer.

### D4. Vérification de la prise par la caméra du dessus
Juste après la levée (début de la dépose, environ 0,5 s), la caméra du dessus regarde l'emplacement d'origine de la pièce. La comparaison se fait avec la photo de la cellule vide et la détection existante, à 1,7 px près contre Gemini le 23/11.
- **La pièce n'y est plus** : prise confirmée, la dépose continue.
- **La pièce y est encore** : faux « tenue ». On abandonne la dépose, on fait le retrait D2 et on compte un essai raté.

Chaque essai est enregistré dans le journal, avec la forme, la distance, le résultat de la pince, le résultat de la caméra, la durée et la cause. C'est le **taux de réussite honnête** qui manque depuis le début. Gemini n'est pas utilisé ici : notre détection suffit, elle est gratuite et répond en moins de 100 ms.

## Alternatives écartées

| Option | Pourquoi pas maintenant |
|---|---|
| Gemini comme juge de prise | 4 à 17 s de latence et 0,01 $ par appel, pour une question que notre caméra tranche déjà |
| Laisser le modèle réessayer sur place | C'est le comportement qui déplace les pièces |
| Retour au repos plus lent | Ça réduit les chocs, mais la pince balaie toujours le tapis |
| Capteur de force ou de courant sur la pince | Le courant du STS3215 est bruité, et ça demande du matériel ou des réglages des servos. À revoir si D3 et D4 ne suffisent pas |

## Conséquences

- Un essai raté coûte environ 6 s (montée, repos, photo), contre jusqu'à 30 s aujourd'hui, et ne déplace plus les voisines. Le nombre d'essais par pièce (5) devient utile.
- Le taux par essai et le taux par pièce sont mesurés séparément.
- Risque : D1 peut couper un essai que le modèle aurait réussi au deuxième serrage. On le vérifie avec le journal : on compte les réussites obtenues au deuxième serrage dans les essais qui en ont eu un.
- Le bras bouge différemment en cas d'échec : un premier essai à vitesse 0,5, avec le « oui » d'Arnaud, est obligatoire.

## Critères d'acceptation

1. Tests unitaires : D1, D2 (la pince ne descend jamais pendant le retrait, simulé avec `ArmKinematics`), D3 (avec `g0` = 0,5 %, 6 % et 14 %) et D4 (pièce partie ou restée).
2. Dans le jumeau : 20 essais ratés provoqués, aucune pièce voisine déplacée de plus de 5 mm.
3. Sur le bras (après validation) : une série de 20 pièces, avec le journal par essai.

## Ce qui vient après (hors de cet ADR)

- **v4, la prise finale programmée** (Andrej, sur sa branche, d'abord dans le jumeau) : SmolVLA approche, puis le calcul géométrique finit les derniers centimètres. Elle réutilise D2, D3 et D4.
- **Échantillonnage au moment de l'exécution** (RoboMonkey, V-GPS) : tirer 4 propositions de mouvement en un seul calcul et garder la plus proche de la posture cible donnée par le traducteur. On ne le mesure qu'une fois D4 en place.
- **Zone d'alimentation 2×2** : quatre emplacements fixes, espacés d'environ 6,5 cm, placés dans la partie proche et médiane du carré blanc.

## Mise en œuvre (25/11)

Branche `werner/adr-002-prise-securisee`. Écarts avec le texte ci-dessus :
- **Délai de saisie** : laissé à 30 s, la valeur des réglages du 16/11 qu'Arnaud a demandé de garder. Avec D1, il ne sert plus que de filet de sécurité.
- **D4** : la vérification ne se fait pas 0,5 s après la levée. Elle attend que la pince soit à **8 cm** de l'endroit où était la pièce, sinon la pince la cache à la caméra du dessus. Si la pince s'ouvre déjà à ce moment-là, l'essai est seulement noté, sans abandonner la dépose.
- **D3** : une pince fermée lue au-dessus de 20 % est jugée ouverte, pas mal calibrée. On garde alors les seuils d'origine. La mesure est refaite à chaque retour au repos, quand la pince est commandée fermée.

Réglages de la page, section Grasp :
- « Retreat lift » : 6 cm, ou 0 pour le retour direct d'avant ;
- « One closing per try » : coché ;
- « Camera grasp check » : coché ;
- « Stiff arm (next launch) » : décoché.

Le journal des essais est écrit dans `robot_control_data/auto/essais.jsonl`, une ligne par essai.

Pas encore fait : le critère 2 (20 ratés provoqués dans le jumeau) et le critère 3 (série de 20 pièces sur le bras).
