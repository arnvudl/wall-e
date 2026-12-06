# Ticket lot 2 — Présentation 3D (Three.js), rejouable image par image

Statut : **proposé, en challenge (Werner), en attente de validation d'Arnaud**. Aucun code écrit.
Branche : `dev`. Dossier nouveau : `presentation/` (isolé de `robot_control/` : le bras n'en dépend jamais).

## But
Expliquer le projet de bout en bout dans un décor Three.js animé : **voir → décider → prendre → déposer → dialogue Romo**.
Le SO-101 est visible en 3D en arrière-plan. Quand le robot détecte une pièce : une zone de recherche « film » (réticule, grille, cadre qui se referme). Noir par défaut (cohérent avec l'interface), variante blanche. Le lot 3 (Remotion) enregistrera les vidéos : la scène doit donc être **une fonction pure du temps**.

## Principe clé : `render(t)`
Chaque scène est une fonction `frame(t) -> SceneState` (données seules, gelées), puis `apply(state)` met à jour Three.js.
Aucun `Date.now()`, aucun `Math.random()` non semé (PRNG à graine fixe), aucun `requestAnimationFrame` dans la logique.
Lecture temps réel = une boucle qui appelle `render(t)` ; Remotion = appelle `render(frame/fps)`. Même image, au pixel près à fps égal.

## Fichiers touchés (tous nouveaux sauf mention)
| Fichier | Rôle |
|---|---|
| `presentation/package.json`, `vite.config.js`, `index.html` | Vite + Three.js (versions épinglées, `package-lock.json` commité) |
| `presentation/src/timeline.js` | liste immuable des chapitres `{id,start,end,title,text}` ; `chapterAt(t)` |
| `presentation/src/state.js` | `frame(t)` pure : caméra, bras (angles), pièces, scan, textes, thème |
| `presentation/src/arm.js` | charge le SO-101, applique 6 angles articulaires |
| `presentation/src/scan.js` | zone de détection (réticule, grille, cadre qui se ferme, balayage) |
| `presentation/src/scene.js` | rendu Three.js, `render(t)` |
| `presentation/src/player.js` | lecture / pause / glisser dans le temps, clavier, raccourci thème |
| `presentation/src/theme.js` | `dark` / `light` : jeu de couleurs gelé |
| `presentation/src/fallback.js` | pas de WebGL : page texte + images fixes des chapitres |
| `presentation/tools/make_arm.py` | URDF + STL → `public/so101.glb` allégé (≤ 2 Mo cible) |
| `presentation/tests/*.test.js` | Vitest (voir plus bas) |
| `.gitignore`, `CHANGELOG.md`, `DESIGN.md` (section Présentation) | modifiés |

## Modèle du SO-101
Source locale : `robot_control_data/so101_model_src/.../Simulation/SO101/so101_new_calib.urdf` + 31 STL (19 Mo). Ce dossier est ignoré par Git.
Choix : `make_arm.py` génère **un seul `so101.glb` allégé** (STL réduits, 1 matériau par pièce) qu'on commite. Si la source manque : le script le dit et la scène utilise un bras **simplifié** (cylindres/boîtes aux bonnes longueurs) — jamais d'écran vide.
Question licence : vérifier la licence du dépôt SO-ARM100 avant de commiter le GLB (à confirmer par Werner/Arnaud).

## Chapitres (première version, ~90 s)
1. **Cellule** : tapis, 4 formes, bras au repos, SO-101 en fond.
2. **Voir** : caméra du dessus, **scan de détection** (grille, réticule, cadre qui se ferme sur la pièce, étiquette forme + verdict).
3. **Décider** : file d'attente, verdict conforme/non conforme (seuil de tolérance).
4. **Prendre** : trajectoire du bras (poses échantillonnées, interpolation).
5. **Déposer** : zone d'échange 2×2, ou poubelle.
6. **Romo / WALL-E** : bulles de dialogue (`DEMANDE,ETOILE` → « Je voudrais une étoile. »).
7. **Fin** : bouclage sur la routine.
Les textes viennent d'un seul fichier de données ; aucune valeur chiffrée inventée (les chiffres du projet sont repris de `docs/`).

## Structures immuables
`Object.freeze` profond sur : `TIMELINE`, `THEMES`, `Pose = {shoulder_pan, shoulder_lift, elbow_flex, wrist_flex, wrist_roll, gripper}`, `SceneState`. `frame(t)` ne modifie rien et ne lit rien d'extérieur.

## Cas limites
- `t < 0` → état du début ; `t > durée` → état de fin (pas d'exception, pas de NaN).
- `t` non fini (NaN, Infinity) → refusé avec erreur claire.
- Pas de WebGL / contexte perdu → `fallback.js`, message en une phrase.
- `prefers-reduced-motion` → pas de lecture auto, images fixes par chapitre, scrub manuel.
- Onglet caché → la boucle temps réel s'arrête (pas de CPU gaspillé). Rien ne touche au bras ni au port local 8765.
- Fenêtre redimensionnée / iPad : ratio de pixels plafonné à 2, rendu à la demande.
- Fichier GLB absent → bras simplifié.
- Scène « blanche » : mêmes tests de contraste (≥ 4,5:1 texte).
- Aucune requête réseau externe (pas de CDN, polices du système) : tout fonctionne hors ligne.

## Tests (écrits avant le code)
Vitest, sans navigateur :
1. `frame(t)` est **déterministe** : deux appels identiques donnent des états égaux en profondeur.
2. `frame` est **continue** aux frontières de chapitres (écart de pose < seuil entre `t-ε` et `t+ε`).
3. `frame(-5)` = `frame(0)` ; `frame(durée+9)` = `frame(durée)` ; `frame(NaN)` lève une erreur.
4. `chapterAt` couvre toute la durée sans trou ni recouvrement.
5. Les structures sont gelées (écriture → erreur en mode strict).
6. Les angles du bras restent dans les limites de l'URDF.
7. Le scan : cadre = taille de la pièce à la fin du chapitre « Voir », réticule centré sur la pièce.
8. Thèmes : contraste texte/fond ≥ 4,5:1 en `dark` et `light`.
9. Aucun `Math.random`, `Date.now`, `fetch`, ni URL externe dans `src/` (test de grep).
10. Rendu de bout en bout dans un navigateur (headless) : 3 images à t = 5 s, 30 s, 60 s, non vides, sans erreur console ; mode sans WebGL → fallback affiché.
Les tests Python existants (959) doivent rester verts ; `make_arm.py` a un test pytest (génère un GLB valide, borne de taille).

## Hors périmètre
Rendu vidéo Remotion (lot 3), son, pilotage du vrai bras, lecture de l'état en direct du robot, accès réseau.

## Questions pour Werner
1. `render(t)` pure + PRNG semé suffit-il pour que Remotion rende exactement la même image (WebGL headless ≠ GPU local) ? Faut-il prévoir un mode « images PNG de référence » ?
2. Commiter le GLB (licence, taille) ou le générer à l'installation ?
3. Vite + Three.js dans `presentation/` (Node requis seulement pour cette partie) : acceptable, ou faut-il un build statique commité ?
4. Le dossier doit-il avoir sa propre CI/test séparée de pytest ?

---

## Révision après challenge de Werner (07/12) — remplace ce qui contredit le texte ci-dessus

Statut : **révisé, en attente de validation explicite d'Arnaud.**

### Corrections des 3 points bloquants
1. **Déterminisme = même état, pas mêmes pixels.** Promesse : `frame(t)` donne le même état. Les pixels ne sont comparables que dans le même environnement (Chromium sans écran, ANGLE), avec tolérance (pixelmatch, ≤ 0,5 % de pixels différents).
   Règle : **tout état se calcule directement depuis `t`, sans accumulation** (interdits : `THREE.Clock`, `AnimationMixer.update(delta)`, amorti des contrôles, `performance.now`, effets lisant l'image précédente, particules pas à pas).
   Chargement asynchrone : `createPresentation(...).ready` (promesse) à attendre avant `render(t)` (Remotion : `delayRender`). `pixelRatio = 1` en mode rendu.
   Test ajouté : des `t` rendus dans un ordre mélangé donnent les mêmes états qu'en ordre et qu'en appels isolés.
2. **Point d'entrée unique pour le lot 3** : `createPresentation(canvas, {theme, pixelRatio}) -> {ready, render(t), resize, dispose}`. Pas de boucle propre, pas de dépendance à la page. `player.js` et `index.html` en sont de simples utilisateurs, comme Remotion. Pas de react-three-fiber.
3. **Modèle 3D converti en Node**, pas en Python (rien d'installé dans `.venv`, et le bras ne doit pas gagner de dépendances) : `presentation/tools/make-arm.mjs` (URDF + STL → `gltf-transform`, simplification + meshopt). `make_arm.py` est abandonné.
   Forme du GLB : **un nœud par segment**, repère de chaque articulation tiré de l'URDF.
   Angles : zéro de l'URDF « new calib » au milieu de la course ; la conversion depuis les valeurs calibrées LeRobot est écrite et testée dans `arm.js`.
   Tests ajoutés : les noms de nœuds attendus existent dans le GLB ; une pose connue place la pince au bon endroit (tolérance).

### Améliorations retenues
- Licence : SO-ARM100 est sous Apache 2.0. On commite le GLB avec une copie de `LICENSE` et une note « dérivé de SO-ARM100, maillages simplifiés » dans `presentation/public/`.
- Poses du bras : **tirées d'un vrai épisode enregistré**, exporté une fois en JSON (aucune pose inventée) ; vérification possible avec le jumeau MuJoCo.
- Bulles Romo / WALL-E : réutiliser `speak()` de `robot_control/ui/chat.js` (une seule source ; la dépendance va de la présentation vers le robot, jamais l'inverse).
- Test de continuité : autoriser les **coupes de caméra annoncées** entre chapitres.
- `.gitignore` : `presentation/node_modules/`, `presentation/dist/`. Vérifier que ruff et mypy ignorent `presentation/`.
- Contexte WebGL perdu pendant la lecture : repli sans perdre `t`, reprise au même instant au retour du contexte.
- Limites vérifiées par test : GLB ≤ 2 Mo, JS compilé ≤ 1 Mo.
- Versions épinglées, `package-lock.json` commité. Règle : `so101` et le bras ne dépendent jamais de Node. Tests séparés : `npm test` dans `presentation/`, jamais appelé par pytest ; règle écrite dans `AGENTS.md` et `DESIGN.md` : avant un commit touchant `presentation/` → `npm test` puis `npm run build`.

### Décision laissée à Arnaud
Une **CI GitHub** (le dépôt n'en a aucune et il est partagé avec Tim) ou **seulement la règle écrite** ? Recommandation : règle écrite seule pour l'instant.

---

## Révision 2 (07/12) — périmètre décidé par Arnaud, qui valide le « go »

- **Livrable** : un **site web de 3 pages** dans `presentation/` (Vite + Three.js, versions épinglées) : **Accueil** (on vend la chaîne comme une solution, avec le contexte), **Projet** (toutes les explications de bout en bout), **Équipe** (Arnaud et Tim, liens vers onyl.be et techbusiness.be).
- **Scène 3D** : pièces sur un **tapis roulant**, le **SO-101 les prend seul** et les distribue à **Romo (Stäubli)** ; une scène de détection (réticule, cadre qui se referme) ; thème noir par défaut, variante blanche.
- **Matériel réel** : le SO-101 (SO-ARM100) a des **pinces agrandies** : la pince 3D est dessinée plus grosse.
- **Remotion reporté** (pas de temps maintenant) : on garde seulement `createPresentation(canvas, …) -> {ready, render(t), resize, dispose}` pour le brancher plus tard.
- **Première version du bras** : modèle **simplifié** (proportions tirées de l'URDF), mouvement par cinématique inverse. Le GLB réel et les poses d'un épisode enregistré restent à faire (pas livrés dans cette étape).
- **Contrôle** : **règle écrite** seulement (pas de CI) : avant un commit touchant `presentation/` → `npm test` puis `npm run build`. Une CI GitHub reste possible plus tard, sur décision d'Arnaud.
- **Contenu** : aucun taux de réussite inventé. Le statut est affiché tel quel : prototype, rien de mesuré sur le bras.
