# Le défi des 3 singes : notre problème, expliqué à tout le monde

Ce document explique le problème central du projet **sans maths ni science**, sous forme d'un petit
défi. Ce problème tient en une question : **comment le bras va-t-il chercher la pièce qu'on a choisie,
quand il y en a plusieurs ?** Le défi prend le cas le plus difficile, deux pièces identiques. On l'a d'abord écrit pour des personnes de 17 ans qui ne font pas de sciences : si elles trouvent
des solutions, on les compare aux nôtres. La version pour le professeur est dans
[strategie.md](strategie.md) ; la version scientifique dans [rapport-technique.md](rapport-technique.md).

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

---

## 2. Les indices (à donner un par un, seulement si ça bloque)

1. « Le singe aux mains n'hésite jamais quand il n'y a **qu'une** étoile sur la table… »
2. « Il n'est pas obligé de réussir du premier coup : il peut **commencer** un geste… »
3. « Tu connais le jeu **chaud-froid** ? »

---

## 3. Les solutions, et ce qu'elles sont dans le vrai projet

```mermaid
flowchart TD
    D["Deux étoiles vertes :<br/>le singe aux mains hésite"] --> A["Cacher l'autre étoile"]
    D --> B["Le laisser essayer plusieurs fois<br/>et dire « oui ! » au bon essai"]
    D --> C["Chaud-froid pendant le geste"]
    D --> E["Cacher la BONNE étoile pour voir<br/>où il irait sans elle :<br/>« pas là, l'autre ! »"]
    D --> F["Le redresser avec deux étoiles"]
    A --> A2["Masquage<br/>(l'autre groupe)"]
    B --> B2["8 propositions, on garde la bonne<br/>V-GPS + ITPS (nous)"]
    C --> C2["Guidage pendant le geste<br/>ITPS (nous, plus tard)"]
    E --> E2["Contraste inspiré de TAG<br/>(nous)"]
    F --> F2["Réentraînement<br/>interdit par la règle 1 (~10 $)"]
```

| Idée des singes | Dans le projet | Qui | Ça respecte les règles ? |
|---|---|---|---|
| **Cacher** l'autre étoile sous un drap | **Masquage** : on efface les autres pièces de l'image envoyée au bras | l'autre groupe | ✅ |
| Le laisser **essayer plusieurs fois** et crier « oui ! » quand il part vers la bonne | Le bras **propose 8 gestes**, on garde celui qui va vers la bonne pièce | **nous** | ✅ |
| **Chaud-froid** : « tu chauffes, tu refroidis » | **Guidage** du geste pendant qu'il se construit | **nous**, variante plus avancée | ✅ |
| Cacher **la bonne** étoile, regarder où il part, et lui dire « pas là, l'autre » | **Contraste** : on efface la pièce voulue pour voir où irait le bras sans elle, et on s'en écarte | **nous** | ✅ |
| Retirer l'étoile en trop de la table | Personne ne peut aller à la table | aucun | ❌ règle 3 |
| Le redresser avec deux étoiles | **Réentraîner** le modèle sur des scènes à plusieurs pièces | plus tard (v2) | ❌ règle 1 |
| Lui apprendre « la plus grande » | Nouvelle consigne à apprendre | aucun | ❌ règle 2 |

**Ce que le défi montre :** le singe aux mains n'a pas besoin de devenir plus intelligent. Il suffit
que celui qui parle **choisisse parmi ce que le singe aux mains sait déjà faire**. C'est exactement
l'idée de notre méthode (nom de travail : **3-Monkeys**).

**Les cas bonus :**
- **Trois étoiles :** même solution, on choisit parmi plus d'essais (c'est pour ça qu'on en tire 8).
- **Étoiles empilées :** le cas difficile. Cacher celle du dessous est impossible proprement ; on prend
  celle du dessus. C'est aussi notre limite (voir [rapport-technique.md](rapport-technique.md) §8).

---

## 4. Réponses reçues

Si quelqu'un trouve une idée qui n'est pas dans le tableau, on la note ici : ça peut être une vraie
piste.

| Qui | Idée | Correspond à | Nouvelle piste ? |
|---|---|---|---|
| | | | |
