# communication/ : protocole avec le robot Romo

Dialogue TCP avec le robot de Pierre pour la zone d'échange : un seul robot dans la zone à la fois, et la position de la
pièce déposée. Code dans `robot_control/link/`. Le double chat reste indépendant du bras ; la ligne Romo de la cellule
réelle utilise les caméras et orchestre désormais le tri (validation en séance à faire).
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
En cas de doute il refuse (centre sur les 7 images, angle sur 5 au moins, 3 repères au moins, écarts de 2 mm et 5 degrés au plus, aucun zéro de
secours). Zéro : `calibration/link/romo_frame.json`, à remesurer si le tapis ou le ruban bouge. En correction, ne mettre la
main dans la zone qu'après avoir vu Romo arrêté dehors.

**Précision non validée.** Pièce dessinée sur une photo de référence : 1,8 mm d'écart en médiane, 2,3 mm au plus, avec un
décalage toujours du même côté (+1,3 mm en X, -1,3 mm en Y), non corrigé. **Avant tout usage avec Romo**, Romo arrêté :
5 positions (dont 20, 30) comparées aux carrés comptés, plus un triangle à 0° et 90° : 3 mm d'écart au plus.
La caméra ne dit pas si Romo peut atteindre un point.

## Repère (le nôtre fait foi)

Schéma du processus complet : [docs/architecture/06-echanger-romo.md](../docs/architecture/06-echanger-romo.md).

Origine au point rouge (coin intérieur bas gauche du ruban du carré de droite), +X vers la droite et +Y vers le haut de
la vue du dessus. `x`, `y` : mm entiers de 0 à 100. `angle` : degrés entiers de -180 à 179, 0 = +X, 90 = +Y.
**Confirmé le 30/11 (réponses transmises par Arnaud).** Attention : l'origine de `calibration/twin/scene.json` est mesurée 16 mm plus bas en Y que
ce point rouge (photo et caméra du dessus) ; non corrigé, à vérifier à la règle.

## Romo dans la page de la cellule (tri intégré, 3 décembre)

La ligne **Romo**, sous les boutons de mode. Une seule ligne quand Romo est éteint ; le reste de la page est inchangé.

1. Cellule lancée (menu 1), bras au repos. **Activer** : la première fois, donner l'adresse Ethernet de ce PC et le port
   (gardés dans `robot_control_data/link/config.json`, propre à chaque PC). Le port n'est ouvert que tant que Romo est activé.
2. Après `START`, le bras trie seulement les non-conformes vers la poubelle. Une `DEMANDE,<forme>` attend la fin de la
   tâche en cours ; la disponibilité est vérifiée sur une nouvelle observation, puis la zone est réservée. Après
   `ZONE_OK`, le bras cherche la forme conforme demandée. Prise manquée : une nouvelle tentative avant le défaut.
   **Pause :** pièce posée et bras au repos, le bras est verrouillé, la pièce est mesurée et la ligne Romo affiche
   **Envoyer X · Y · angle** (ou **Mesurer** si la mesure a échoué ou a plus de 30 s). Rien ne part sans ce clic. Même
   chose après `PIECE_NON_DETECTEE`. `ZONE_OK` n'est envoyé que bras au repos mesuré, sinon défaut (aucune collision).
   Au clic, la pièce est mesurée de nouveau : bougée de plus de 2 mm ou 5 degrés, rien n'est envoyé. Prise ratée ou dépose
   douteuse : défaut, rien annoncé.
3. **Défaut** arrête le dialogue et envoie `ABANDON_IA`. Ce n'est pas un arrêt d'urgence.

**Les boutons manuels Auto, formes, Poubelle et Éteindre le robot restent refusés pendant Romo** : seul le coordinateur
autorise les essais en phase libre ou après accord de dépose. Pendant la prise de Romo et les corrections, notre bras
ne démarre aucun essai. `ZONE_LIBRE` permet de reprendre le tri. Arrêter dans la page met aussi le dialogue en défaut.
Sans coordinateur (tests du panneau manuel), l'ancien comportement reste disponible : bras verrouillé et confirmation humaine.
Pour la ligne Romo, `chat_ia.py` n'est plus nécessaire (ne pas le lancer en même temps sur le même port).
Essai avec le faux Romo : activer avec `127.0.0.1`, puis `.venv\Scripts\python.exe scripts\chat_romo.py --port 5000`.
La précision de la caméra n'est pas validée : comparer aux carrés avant d'envoyer au vrai Romo.

## Brancher Romo sur n'importe quel PC (guide pour Tim)

Rien dans le code ne dépend d'un PC : adresse et port se donnent dans la commande, la caméra a son numéro propre à chaque
PC. Les réglages Windows ci-dessous sont **à faire sur le PC qui pilote** ; Git ne les transporte pas.

### 1. Récupérer le programme

```powershell
git checkout main
git pull
```

PC neuf : suivre d'abord « Installer sur un nouveau PC » du [README](../README.md). **Ne pas recalibrer les bras.**

### 2. Adresse Ethernet (une fois)

Romo est réglé pour **appeler `192.168.100.22`**. Le PC relié au câble doit donc prendre cette adresse (un seul PC à la
fois), ou bien Pierre doit changer l'adresse que Romo appelle.

Brancher le câble (un adaptateur USB-Ethernet convient). Windows en anglais : **Settings > Network & internet >
Ethernet > IP assignment > Edit > Manual > IPv4 on**.

| Champ | Valeur |
|---|---|
| IP address | `192.168.100.22` |
| Subnet mask (ou Subnet prefix length) | `255.255.255.0` (ou `24`) |
| Gateway, DNS | vides |

Pour utiliser ensuite le câble sur un réseau normal : remettre **Automatic (DHCP)**.

Contrôle : `ping 192.168.100.21` (Romo allumé) doit répondre.

### 3. Pare-feu Windows (une fois)

Notre PC **attend** la connexion : Windows doit laisser entrer Romo. Au premier lancement, si la fenêtre
« Windows Security Alert » apparaît : cocher **Public networks** (le câble est vu comme réseau public), **Allow access**.
Sinon, ou si la fenêtre avait été refusée, ouvrir **PowerShell en administrateur** :

```powershell
New-NetFirewallRule -DisplayName "Romo 5000" -Direction Inbound -Protocol TCP -LocalPort 5000 -RemoteAddress 192.168.100.21 -Action Allow -Profile Public
```

Une ancienne règle qui **bloque** Python passe avant celle-ci : la chercher dans **Windows Defender Firewall with
Advanced Security > Inbound Rules**. Ne pas désactiver le pare-feu.

### 4. Lancer

Notre fenêtre **d'abord**, le programme de Romo ensuite. Sans `--auto` ni `--client`.

```powershell
.venv\Scripts\python.exe scripts\chat_ia.py --hote 192.168.100.22 --port 5000
```

Attendu : `En attente de Romo`, puis `connecté`. `Ctrl+C` ferme le port. Garder `--port 5000` (sans lui : 5005).

### 5. Caméra du dessus (sur chaque PC)

- Le numéro change d'un PC à l'autre et peut changer quand on rebranche. Reconnaître les caméras :
  menu **2 > Reconnaître quelle caméra est quelle vue**, ou forcer avec `--camera N` (essayer 0, 1, 2 : un mauvais
  numéro donne un refus « 0 repère »).
- La photo du tapis vide n'est pas dans Git : la refaire sur ce PC (menu **2 > Photo de la cellule vide**). Cette
  commande vise toutes les caméras enregistrées ; son usage avec une seule caméra branchée n'a pas été vérifié.
- Le zéro (`calibration/link/romo_frame.json`) dépend du tapis et du ruban, pas du PC : à remesurer s'ils bougent.
- Le calibrage de la caméra du dessus est celui de la caméra du labo (Logitech C310).

```powershell
.venv\Scripts\python.exe scripts\camera_romo.py ROND --camera 0
```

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

**Angle** (0 = vers la droite, 90 = vers le haut) : triangle = vers la pointe principale (-180 à 179) ; étoile = vers une
pointe (0 à 71) ; **hexagone = vers le milieu d'un côté plat** (0 à 59, décidé le 30/11) ; rond = 0.

## Décisions

| Choix | Écarté | Coût du choix |
|---|---|---|
| Automate sans réseau, TCP à part | tout dans la boucle réseau | un module de plus |
| Messages de Pierre tels quels (texte, `@`) | JSON de `docs/archive/depose-orientee-et-tcp-ip.md` §9 (archivé, jamais codé) | pas d'identifiant de demande : doublons et reprise mal couverts |
| Défaut définitif | reprise automatique | relance à la main après tout incident |
| Faux Romo indépendant | réutiliser notre automate | le script est écrit deux fois |

Réussir le double chat prouve que nous suivons **notre lecture** du script, pas que nous sommes compatibles ou en
sécurité avec le vrai Romo.
