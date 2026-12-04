# Audit CPU/GPU — 17 novembre 2026

> **Archivé le 04/12/2026** (mesures de calcul du 17/11/2026 sur le PC de Tim, hors matériel). Ne décrit plus le programme actuel : voir [docs/README.md](../README.md).


## Conclusion

Des calculs CPU peuvent consommer une grande partie du budget de 33,3 ms de la boucle.
La saturation CPU et la cause des tremblements réels ne sont pas établies hors matériel.
Le réseau neuronal est déjà sur CUDA. La priorité mesurée est l'effacement des images
dans le fil de contrôle, pas le transfert de tout le programme au GPU.

## Conditions et limites

- Dépôt mis à jour sans conflit de 189e1df à 770e7c3 ; aucun code applicatif modifié.
- PC de Tim : Intel Core Ultra 7 155H, 22 processeurs logiques, RTX 4070 Laptop 8 Go.
- Images réelles locales du diagnostic v2, trois vues RGB de 640 × 360.
- Checkpoint local **smolvla_formes_v2_cible_reg final**, pas step2000 : ce dernier n'a
  pas de poids complets dans ce dossier. Les chiffres ne constituent pas un benchmark de step2000.
- Num steps 10, bruit 0,55, FP32/use_amp faux, poids réellement sur cuda:0 ; aucun changement enregistré.
- Pas de Robot, Camera, ouverture de port matériel, téléchargement ni mouvement.
- Mesures après échauffement, médiane et p95. Chronométrages GPU synchronisés.
  Les durées de blocs isolés ne s'additionnent pas exactement et ne mesurent pas les contentions de séance.
- Les images de cellule vide de la séance ne sont pas présentes sur ce PC. La détection
  a été essayée avec une référence existante non appariée : son temps de 692 ms est un
  test défavorable, **pas une estimation fiable du temps de détection en séance**.
- Utilisations CPU/GPU globales simultanées, acquisition USB, liaison série, ensemble
  affichage + enregistrement + modèle et délais de la vraie boucle non mesurés.

## Résultats

| Bloc | Médiane | p95 | Fréquence / emplacement |
|---|---:|---:|---|
| Prédicteur complet, 16 fils Torch | 442,1 ms | 496,4 ms | arrière-plan, paquet de 50 commandes |
| Préparation des images CPU puis transfert CUDA | 1,93 ms | 2,18 ms | dans le prédicteur, pas chaque ordre |
| Effacement des trois vues, petite région synthétique sur vraies images | 22,36 ms | 28,40 ms | dans le fil de contrôle lors d'une demande de paquet |
| Médiane de sept images dessus | 37,20 ms | 44,48 ms | fil du contrôleur entre essais, pas chaque tick |
| Vérification paysage, trois candidats synthétiques | 45,53 ms | 51,57 ms | entre essais ; références identiques, coût seulement |
| JPEG d'une vue pour la page, qualité 70 | 0,50 à 0,56 ms | 0,65 à 1,17 ms | fil HTTP, environ deux fois/s/vue activée |
| Copie brute des trois images | 0,081 ms | 0,105 ms | partie copie de l'enregistreur uniquement |
| SessionLoop au repos sans matériel ni publication/recorder | 0,0015 ms | 0,0036 ms | mesure de base ; pas une mesure de la boucle entière |
| Ajustement de pose de caméra PC | 570,3 ms | 578,7 ms | constructeur de scène, appelé dans le fil de contrôle au début d'un essai |
| Ajustement de pose paysage | 556,5 ms | 558,9 ms | idem ; seulement deux répétitions, ordre de grandeur |

Décomposition instrumentée du prédicteur : préparation 3,30 ms, pipeline 1,03 ms,
prédiction neuronale CUDA 456,53 ms, retour/post-traitement 0,20 ms. Cette passe est
séparée du benchmark complet et ajoute des synchronisations. Allocation Torch maximale
933 Mio ; cette valeur exclut les autres allocations du pilote et applications.

50 ordres couvrent 1,67 s à 30 Hz ; au seuil 0,7, 35 ordres représentent 1,17 s de
réserve théorique. Il n'est pas nécessaire de calculer un paquet en 33 ms en asynchrone.
En revanche, les 22 ms d'effacement exécutés dans le tick s'ajoutent aux lectures/écritures
matérielles inconnues : ils peuvent provoquer un dépassement de ce budget.
L'ajustement initial des caméras peut aussi expliquer une pause au démarrage d'essai,
sans prouver la cause de tremblements pendant toute l'approche.

## Prototypes comparés, pas intégrés

Limiter l'effacement à une boîte englobant les masques, calculée une fois par scène :

| Masque | Actuel, trois vues | Prototype | Vérification |
|---|---:|---:|---|
| Deux petites régions séparées | 20,82 ms | 4,70 ms | pixels strictement identiques sur 51 comparaisons réelles |
| Image entière | 42,45 ms | 45,10 ms | pixels strictement identiques sur 51 comparaisons réelles |

Gain de 77,4 % dans le cas localisé, régression sur masque plein : une éventuelle
intégration doit prévoir une bascule vers le calcul existant pour les grandes régions.
Les masques de ce test sont synthétiques, les images réelles. Cela ne valide pas
tous les masques, seuils ou effets sur la qualité d'une prise.

Réduire Torch de 16 à 4 fils : prédiction 442,1 → 492,8 ms, soit environ 11,5 % plus
lente sur cette courte comparaison séquentielle. Temps CPU processus moyen par appel
3134,8 → 1007,8 ms (somme du travail de tous les fils ; ce n'est pas une durée murale).
Cela réduit le travail CPU mesuré mais ralentit les paquets ; ne pas appliquer sans
tester l'effet sur les retards de la vraie boucle. Aucune politique de fils modifiée.

## Priorités proposées

1. Optimiser l'effacement CPU par zone utile, avec tests d'identité et repli pour grands masques.
2. Préparer la scène hors du tick, en conservant une observation récente et un bras immobile
   pendant la préparation ; ne pas simplement supprimer le recalage des caméras.
3. Mutualiser HSV/Lab et comparaison au fond pour les candidats d'une même image paysage.
4. Mesurer sur la vraie cellule les temps d'acquisition, de lecture et envoi moteur, les
   ticks dépassant 33,3 ms, p95/p99/max et attentes de paquets. Comparer sans/avec page,
   enregistrement et futur TCP. Ce test matériel reste à faire par l'équipe.
5. Garder les paramètres et la précision du modèle. AMP/compile/GPU pour vision restent
   des pistes non validées ; une préparation d'entrée de 2 ms n'est pas la priorité mesurée.

Le GPU convient au réseau neuronal et à certains calculs d'image importants. La gestion
des ports, du réseau, des fichiers et des décisions reste sur CPU. Déplacer des petits
calculs peut ajouter transferts et synchronisations plutôt que supprimer les pauses.

Sources locales : scripts/rollout_v2.py (chunk_predictor, make_builder),
robot_control/auto/session.py, chunker.py, recorder.py, web.py, runtime.py,
robot_control/target/live_scene.py, masking.py, masked_dataset.py, crosscheck.py,
.venv/Lib/site-packages/lerobot/policies/utils.py et modeling_smolvla.py.
Scripts de mesure : outputs/audit_cpu_gpu_20261117.py et
outputs/audit_cpu_candidates_20261117.py. Résultats bruts : measurements.json et
candidate-measurements.json dans ce dossier.
