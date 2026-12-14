# Étape 9 — Réentraînement et rollback

Réalisation du 13 décembre 2026, heure de Toronto ; preuves horodatées en UTC. Démonstration réelle : **version 1 → candidat version 3 → version 1**, sur une API Docker de test isolée.

## Méthode définie avant calcul

Politique : `configs/retraining.json`, copiée et identifiée par SHA-256 dans chaque réalisation. Un seul candidat : Random Forest de 300 arbres, profondeur non limitée, feuille minimale de deux exemples, graine 43, deux threads. Aucune recherche d'hyperparamètres après résultat.

Les 10 959 observations de train sont conservées. Les poids individuels donnent une masse nominale de 90 % à UDP, avant les poids de classes `balanced_subsample`. Les poids de protocole ne dépendent pas des étiquettes. Les transformations sont ajustées sur train uniquement. Ce n'est ni une nouvelle collecte ni un entraînement sur validation ou sur le lot simulé.

Le seuil du candidat maximise le rappel sur validation sous une contrainte expérimentale de FPR au plus 1 %. La version 1 conserve son seuil original. Comparaison sur validation historique et sur le lot simulé de l'étape Evidently, avec vérification des empreintes. Ce rééchantillonnage contient des répétitions et dérive de validation : les deux scénarios ne sont pas des tests indépendants. Le test final n'est pas lu ni réévalué.

Pour chacun des deux scénarios, le candidat doit respecter : FPR au plus 1 %, rappel au moins égal à celui de la référence moins 0,002, et Average Precision au moins égale à celle de la référence moins 0,005. Ce sont des tolérances absolues. Les six contrôles doivent réussir pour rendre le candidat éligible à une revue, sans promotion automatique.

## Résultats mesurés

| Modèle | Comparaison | Rappel | Fausses alertes | FPR | AP |
| --- | --- | ---: | ---: | ---: | ---: |
| Version 1 | Validation historique | 99,208 % | 23 / 2 390 | 0,962 % | 0,999427 |
| Candidat version 3 | Validation historique | 99,129 % | 22 / 2 390 | 0,921 % | 0,999414 |
| Version 1 | Simulation UDP | 98,481 % | 44 / 2 007 | 2,192 % | 0,998764 |
| Candidat version 3 | Simulation UDP | 98,542 % | 41 / 2 007 | 2,043 % | 0,998771 |

Source : [run_02/results.json](run_02/results.json). Le candidat améliore légèrement les résultats simulés, mais **échoue au critère FPR de 1 % sur la simulation**. Cinq contrôles sur six réussissent. La référence dépasse aussi ce budget sur le scénario simulé : la conserver pour le rollback ne signifie pas qu'elle est validée pour ce trafic. Les petites différences ne sont pas présentées comme statistiquement significatives.

Le seuil du candidat est 0,44646316324185314, contre 0,46004213097780233 pour la version 1. Sur train, son rappel est de 99,974 % et son AP de 0,999986 ; l'écart avec validation et sa réutilisation limitent les conclusions. Des données récentes étiquetées seraient nécessaires pour une décision opérationnelle. Le service principal conserve la version 1.

## MLflow et incident conservé

Suivi pendant les entraînements : paramètres, 42 métriques, politique, empreintes des données et du code, versions des bibliothèques, modèle et signature. Expérience : `Cyber-IoT - reentrainement trace`. Run final : `fd84b45a19824f3286e75003efb0c688`, version 3 de `cyber-iot-detector`. Le rechargement du registre reproduit les vingt références de train.

La version 2 du premier essai avait une signature MLflow sur les types entiers du CSV, incompatible avec les mesures float64 transmises par FastAPI. Le contrôle HTTP a détecté l'erreur et restauré automatiquement la version 1. Les preuves `run_01` sont conservées et sa démonstration reste marquée incomplète. La fonction `serving_sample` corrige les types de signature ; un test de régression l'accompagne. Le second entraînement utilise la même politique et donne exactement les mêmes métriques de comparaison. Aucun critère n'a été ajusté. Voir [l'incident](incident_signature.md).

Les empreintes de `provenance.json` et les copies de sources dans MLflow identifient le code exécuté. Le commit automatiquement affiché par MLflow peut provenir du dépôt parent du workspace ; il ne remplace pas ces empreintes ni le commit du dépôt public indépendant. Modèles binaires et base MLflow restent locaux, hors Git ; la release publique `model-v1` est conservée.

## Déploiement et rollback vérifiés

Le script exporte les versions précises du registre, contrôle les binaires et manifestes, puis construit deux images distinctes. Contextes figés : `output/lifecycle/run_02/`. Le service principal et son monitoring restent sur 8001, avec la configuration version 1. Le projet Compose de démonstration utilise 8002 et sa propre configuration.

Le déploiement du candidat refusé dans cet environnement est un exercice technique explicite, sans promotion métier. À chaque phase : vérification de `/health`, `/ready`, `/model`, vingt prédictions et un refus 422. Les phases sont :

1. Version 1 : état initial, seuil et empreinte vérifiés.
2. Version 3 : nouveau conteneur, scores et décisions conformes à ses références.
3. Version 1 : image précédente restaurée ; vingt scores, décisions et métadonnées identiques à l'état initial.

L'alias MLflow `demo` suit les phases après contrôle HTTP et revient à 1 ; `candidate` reste sur 3. L'API utilise une version figée, donc déplacer un alias seul ne recharge pas son modèle. Le rollback concerne l'image et le modèle ; il ne modifie aucune base métier. La recréation du conteneur peut provoquer une brève indisponibilité du port de test.

Preuve finale : [run_02/deployment.json](run_02/deployment.json), trois phases, 60 prédictions contrôlées, trois refus 422 et `rollback_scores_and_decisions_identical: true`. Le premier retour automatique après erreur est aussi conservé. Après captures, les deux projets de démonstration sont arrêtés ; volumes de logs et images restent disponibles. La pile principale continue de fonctionner.

## Commandes

Prérequis : `.venv-mlflow` et ses dépendances verrouillées, train/validation de l'expérience initiale, version 1 dans le registre local, et lot simulé de l'étape Evidently. Dans un clone propre, réaliser d'abord les étapes données, entraînement initial, import MLflow et dérive décrites dans le README. Leur enchaînement global reste à finaliser.

Choisir un nouvel identifiant pour conserver les preuves existantes, par exemple :

```powershell
.\.venv-mlflow\Scripts\python.exe scripts/run_retraining.py --output reports/retraining/run_03
.\.venv-mlflow\Scripts\python.exe scripts/demo_lifecycle.py all --run run_03
.\.venv-mlflow\Scripts\python.exe scripts/demo_lifecycle.py stop --run run_03
```

Pour les captures intermédiaires, remplacer `all` par les trois commandes successives `prepare`, `candidate`, `rollback` avec le même `--run`. Les scripts refusent l'écrasement et les étapes hors séquence. MLflow attribue les futurs numéros de version : ils ne seront pas nécessairement 3. Le port 8002 doit être libre. `stop` arrête uniquement le projet indiqué et conserve ses volumes de logs.

Six nouveaux tests unitaires vérifient pondération, signature et décision. Le cycle HTTP constitue la vérification réelle d'intégration du candidat et du rollback. La CI vérifie le logiciel sur fixtures et la release version 1 ; elle ne relance pas ces entraînements à chaque push.

Captures 21 à 25, avec [légendes](../captures/README.md). Références : [RT-IoT2022, UCI, CC BY 4.0](https://doi.org/10.24432/C5P338), [MLflow Registry](https://mlflow.org/docs/latest/ml/model-registry/), [RandomForestClassifier](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.RandomForestClassifier.html), [Docker Compose](https://docs.docker.com/compose/).

## Validation finale et publication

Pipeline local en copie propre : 58 tests applicatifs sans saut, Ruff et 91,30 % de couverture combinée sous Linux, deux tests Evidently supplémentaires, Promtool et déploiement de test réussis. Le commit publié `aa93f4f` est validé par le [run GitHub n° 8](https://github.com/oussamabenabdallah89/cyber-iot-mlops/actions/runs/49189069863), dont les trois jobs réussissent. Les artefacts téléchargés et vérifiés par SHA-256 confirment ces résultats et les vingt références HTTP du modèle version 1 en CI. Cette CI ne rejoue pas le cycle local version 1 → 3 → 1 : ses preuves restent dans `run_02/deployment.json`.

Les preuves finales `github_execution.json`, `github_qualite_checks.json`, `github_evidently_checks.json`, `github_deployment.json` et `registry_state.json` sont enregistrées localement après le commit qu'elles valident, pour la prochaine synchronisation. Les résultats des entraînements, la preuve du rollback et les captures sont déjà publiés. Le service principal a été confirmé prêt avec la version 1 après les vérifications.
