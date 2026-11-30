# communication/ : protocole avec le robot Romo

Dialogue TCP avec le robot de Pierre pour la zone d'échange : un seul robot dans la zone à la fois, et la position de la
pièce déposée. Code dans `robot_control/link/`. **Il n'est relié ni à notre bras, ni aux caméras, ni à la page.**
Testé en simulation ; le 30/11 le dialogue a marché avec le vrai Romo (positions et prise **non validées** : « hors de portée »).

## Le double chat (sans matériel)

Deux fenêtres PowerShell, dans le dossier du projet. La fenêtre IA en premier.

```powershell
.venv\Scripts\python.exe scripts\chat_ia.py --auto     # fenêtre 1 : notre IA
.venv\Scripts\python.exe scripts\chat_romo.py          # fenêtre 2 : faux Romo
```

Dans la fenêtre 2 : Entrée à chaque étape ; `n` = pièce non détectée ; `s` = STOP. Avec `--auto` (et `--puzzles 2`),
tout le script se déroule seul. Le faux Romo suit le script de Pierre et s'arrête à la première réponse inattendue.

Mode manuel (sans `--auto` dans la fenêtre 1) : la fenêtre IA affiche ce qu'elle attend, et vous tapez
`dispo`, `absente`, `posee 50 50 0`, `corrigee 55 48 0` ou `defaut`. Une commande tapée trop tôt est jetée.
Journal horodaté : `robot_control_data\link\journal-AAAAMMJJ.log`.

## Messages

Texte ASCII terminé par `@`. Formes : `ETOILE`, `ROND`, `HEXAGONE`, `TRIANGLE`.

| Reçu de Romo | Nous envoyons | Condition chez nous |
|---|---|---|
| `ROMO_ONLINE` | `IA_ONLINE` | |
| `START` | `START_OK` | |
| `DEMANDE,<forme>` | `RESERVE_ZONE` ou `FORME_ABSENTE` | pièce disponible ou absente |
| `ZONE_OK` | `FORME_PRESENTE,<forme>,x,y,angle` | **pièce posée et notre bras sorti** |
| `RESERVE_ZONE` | `ZONE_OK` | seulement après notre annonce |
| `ZONE_LIBRE` | `ACK` | |
| `PIECE_NON_DETECTEE,<forme>` | `FORME_PRESENTE,…` corrigé | 3 fois au maximum ; **notre bras ne bouge pas** |
| `STOP` | `STOP_OK` | aucun échange en cours |
| (incident) | `ABANDON_IA`, une fois, puis plus rien | à programmer côté Romo |

Incident : coupure, message illisible, Romo qui redémarre, les deux robots qui demandent la zone, `STOP` en plein
échange, `defaut` tapé. Le défaut est définitif. Avant de relancer, **un humain vérifie que la zone est libre et
redémarre les deux côtés**. `ABANDON_IA` n'est pas un arrêt d'urgence. Aucun délai : un câble débranché peut passer
inaperçu, d'où l'affichage de ce qui est attendu et la commande `defaut`.

## Position par la caméra du dessus (affichage seul)

La cellule fermée, la caméra du dessus branchée, une photo du tapis vide à jour (menu « Cellule vide », `so101 vide`,
à refaire si la caméra ou le tapis a bougé). Poser la pièce demandée, retirer ses mains, puis dans une deuxième fenêtre :

```powershell
.venv\Scripts\python.exe scripts\camera_romo.py ROND              # ou ETOILE, HEXAGONE, TRIANGLE
.venv\Scripts\python.exe scripts\camera_romo.py ROND --corrigee   # après PIECE_NON_DETECTEE
```

Il affiche `posee X Y A` (ou `corrigee X Y A`) et **n'envoie rien** : on vérifie, puis on tape la ligne dans `chat_ia`.
En cas de doute il refuse (7 images toutes valides, 3 repères au moins, écarts de 2 mm et 5 degrés au plus, aucun zéro de
secours). Zéro : `calibration/link/romo_frame.json`, à remesurer si le tapis ou le ruban bouge. En correction, ne mettre la
main dans la zone qu'après avoir vu Romo arrêté dehors.

**Précision non validée.** Pièce dessinée sur une photo de référence : 1,8 mm d'écart en médiane, 2,3 mm au plus, avec un
décalage toujours du même côté (+1,3 mm en X, -1,3 mm en Y), non corrigé. **Avant tout usage avec Romo**, Romo arrêté :
5 positions (dont 20, 30) comparées aux carrés comptés, plus un triangle à 0° et 90° : 3 mm d'écart au plus.
La caméra ne dit pas si Romo peut atteindre un point.

## Repère (le nôtre fait foi)

Origine au point rouge (coin intérieur bas gauche du ruban du carré de droite), +X vers la droite et +Y vers le haut de
la vue du dessus. `x`, `y` : mm entiers de 0 à 100. `angle` : degrés entiers de -180 à 179, 0 = +X, 90 = +Y.
**Confirmé le 30/11 (réponses transmises par Arnaud).** Attention : l'origine de `calibration/twin/scene.json` est mesurée 16 mm plus bas en Y que
ce point rouge (photo et caméra du dessus) ; non corrigé, à vérifier à la règle.

## Avec le vrai Romo (Ethernet)

Constaté le 30/11 : **Romo est le client ; notre PC attend sa connexion** (serveur). Romo : `192.168.100.21`, port `5000`, IPv4, fin de
message 64 (`@`), délai 0 (aucun). PC : adresse fixe sur le même réseau (`192.168.100.22` depuis le 30/11, masque
`255.255.255.0`, sans passerelle).

```powershell
.venv\Scripts\python.exe scripts\chat_ia.py --hote 192.168.100.22 --port 5000
```

Confirmé aussi : Romo n'entre jamais dans la zone sans notre `ZONE_OK`, et il en est sorti avant
`PIECE_NON_DETECTEE`. **Règle d'or : aucune collision.** Reste ouvert : la prise en charge de `ABANDON_IA` par Romo.
Le protocole ne lit aucune caméra et ne pilote pas notre bras.

Mode manuel seulement ; `--auto` refuse toute adresse autre que ce PC. `--hote <adresse de ce PC> --port <port>` pour
attendre Romo, ou `--client --hote <adresse de Romo>`. Aucune authentification : câble direct ou réseau de confiance.
Nos messages font bouger le robot de Pierre : lui présent, arrêt d'urgence à portée. `posee` seulement quand la pièce est
posée et les mains sorties, Romo arrêté hors de la zone. Commencer par un essai sans mouvement de Romo.

## Décisions

| Choix | Écarté | Coût du choix |
|---|---|---|
| Automate sans réseau, TCP à part | tout dans la boucle réseau | un module de plus |
| Messages de Pierre tels quels (texte, `@`) | JSON de `docs/depose-orientee-et-tcp-ip.md` §9 | pas d'identifiant de demande : doublons et reprise mal couverts |
| Défaut définitif | reprise automatique | relance à la main après tout incident |
| Faux Romo indépendant | réutiliser notre automate | le script est écrit deux fois |

Réussir le double chat prouve que nous suivons **notre lecture** du script, pas que nous sommes compatibles ou en
sécurité avec le vrai Romo.
