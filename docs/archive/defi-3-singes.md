# Le défi des 3 singes : notre problème, expliqué à tout le monde

> **Archivé le 04/12/2026** (l'explication « 3 singes » d'octobre 2026, supprimée par `2c9eb06` puis restaurée ici). Ne décrit plus le programme actuel : voir [docs/README.md](../README.md).


Ce document explique le problème central du projet **sans maths ni science**, sous forme d'un petit
défi. Ce problème tient en une question : **comment le bras va-t-il chercher la pièce qu'on a choisie,
quand il y en a plusieurs ?** Le défi prend le cas le plus difficile, deux pièces identiques. On l'a d'abord écrit pour des personnes de 17 ans qui ne font pas de sciences : si elles trouvent
des solutions, on les compare aux nôtres. La version pour le professeur est dans
[strategie.md](strategie-2026-10.md) ; la version scientifique dans [rapport-technique.md](../rapport-technique.md).

---

## 1. Le défi (à envoyer tel quel)

### 🐒 Le défi des 3 singes

Dans une petite usine, trois singes travaillent ensemble pour trier des pièces en forme d'étoile.
Chacun n'a **qu'un seul talent** :

- 🙈 **Le singe qui voit** est perché au plafond. Il voit toute la table : où sont les étoiles,
  lesquelles sont belles, lesquelles sont ratées. Mais il ne connaît pas la mission, et il n'a pas de bras.
- 🙊 **Le singe chef** connaît la mission : « jette les étoiles ratées à la poubelle ». C'est lui qui
  donne les ordres. Mais il est dans le bureau d'à côté : il ne voit pas la table, il sait seulement ce
  que le singe du plafond lui raconte.
- 🙉 **Le singe aux mains** est le seul qui peut attraper les pièces. Il regarde la table, mais il ne
  sait pas laquelle on veut. Et il a été dressé d'une façon très particulière :
  - il ne comprend qu'**une seule phrase** : « prends l'étoile verte » ;
  - il ne comprend **ni les chiffres, ni « gauche / droite », ni « la plus grande »** ;
  - pendant tout son dressage, il n'y avait **toujours qu'une seule étoile** sur la table.

**Aujourd'hui, il y a deux étoiles vertes presque identiques.** L'une est un peu trop grande : elle est
ratée. Le singe du plafond prévient le chef : « La ratée, c'est celle du fond. » Le chef crie : « Prends
l'étoile verte ! »… et le singe aux mains hésite. Un coup il part vers la bonne, un coup vers l'autre.

**🎯 Ton défi :** comment le chef peut-il s'arranger pour que le singe aux mains aille chercher **la
pièce que le chef a choisie**, ici la bonne étoile ?

**Les règles :**
1. On ne peut **pas redresser le singe** : ça coûte très cher et ça prend des jours.
2. On ne peut **pas lui apprendre de nouveaux mots**.
3. Le chef ne peut pas aller à la table lui-même.
4. Tout le reste est permis : sois créative !

**Bonus :** et s'il y avait trois étoiles ? Et si deux étoiles étaient **empilées** ?

**Partie 2 :** maintenant, tu as droit à **un seul** court dressage, mais toujours pas de nouveaux mots.
Le singe aux mains connaît très bien une chose : **la position de ses propres bras**. Comment t'en
servirais-tu pour lui dire quelle étoile prendre ?

---

## 2. Les indices (à donner un par un, seulement si ça bloque)

1. « Le singe aux mains n'hésite jamais quand il n'y a **qu'une** étoile sur la table… »
2. « Il n'est pas obligé de réussir du premier coup : il peut **commencer** un geste… »
3. « Tu connais le jeu **chaud-froid** ? »

---

## 3. Les solutions, et ce qu'elles sont dans le vrai projet

```mermaid
flowchart TD
    D["Deux étoiles vertes :<br/>le singe aux mains hésite"] --> M["Partie 2 : lui MONTRER<br/>la position de bras<br/>qu'il aurait en saisissant<br/>la bonne étoile"]
    M --> M2["Notre solution :<br/>le traducteur donne la posture<br/>cible, SmolVLA apprend à la lire"]
    D --> A["Cacher l'autre étoile"]
    D --> B["Le laisser essayer et dire<br/>« oui » ou « stop »"]
    D --> E["Cacher la BONNE étoile<br/>pour voir s'il la regardait"]
    A --> A2["Masquage<br/>(garde-fou)"]
    B --> B2["Vérification et abstention<br/>(garde-fou)"]
    E --> E2["Test du « pas là »<br/>(garde-fou)"]
```

| Idée des singes | Dans le projet | Rôle |
|---|---|---|
| **Lui montrer la position de bras** qu'il aurait en saisissant la bonne étoile (partie 2) | Le **traducteur** convertit la position de la pièce en **posture cible** (les angles des moteurs) ; SmolVLA, réentraîné une fois, apprend à aller vers cette posture | **notre solution** |
| **Cacher** l'autre étoile sous un drap | **Masquage** : on efface les pièces éloignées de l'image envoyée au bras | garde-fou |
| Le laisser **esquisser** quelques gestes et dire « oui » ou « stop » | **Vérification** : on contrôle que ses gestes vont vers la cible, sinon **on ne bouge pas** | garde-fou |
| Cacher **la bonne** étoile, et voir si son geste change | **« Pas là »** : on vérifie qu'il regarde vraiment la pièce et ne se contente pas de suivre la posture | garde-fou |
| Le laisser **essayer plein de fois** sans lui montrer quoi que ce soit, et garder le bon essai | Essayé : sans posture cible, ses essais partaient **tous vers la même étoile**, il n'y avait rien à garder | abandonné |
| Retirer l'étoile en trop de la table | Personne ne peut aller à la table | interdit (règle 3) |
| Lui apprendre « la plus grande » | Nouvelle consigne à apprendre | interdit (règle 2) |

**Ce que le défi montre :** le singe aux mains n'a pas besoin de devenir plus intelligent. Il faut lui
parler **dans une langue qu'il connaît déjà**. Il ne comprend pas « l'étoile du fond », mais il comprend
« mets ton bras comme ça ». C'est l'idée de notre méthode (nom de travail : **3-Monkeys**). Le reste
(cacher les autres étoiles, dire « stop ») sert de garde-fou.

**Les cas bonus :**
- **Trois étoiles :** même solution : on montre la position de bras de la bonne étoile.
- **Étoiles empilées :** le cas difficile. On vise celle du dessus ; cacher celle du dessous est
  impossible proprement (voir [rapport-technique.md](../rapport-technique.md) §9).

---

## 4. Réponses reçues

Si quelqu'un trouve une idée qui n'est pas dans le tableau, on la note ici : ça peut être une vraie
piste.

| Qui | Idée | Correspond à | Nouvelle piste ? |
|---|---|---|---|
| | | | |
