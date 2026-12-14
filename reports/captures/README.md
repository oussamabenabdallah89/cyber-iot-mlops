# Captures et figures pour le rapport

Visuels enregistrés le 13 décembre 2026 depuis notre propre solution. Les captures Docker Desktop, MLflow et FastAPI sont des images des interfaces locales, sans reconstitution ni modification des résultats affichés. Le fichier `manifest.json` conserve leurs dimensions, empreintes SHA-256 et dates de fichier en UTC.

## Capture 1 - Expériences MLflow

![Quatre configurations importées dans notre expérience MLflow](01_mlflow_experiences.png)

Légende proposée : « Suivi des quatre configurations : deux régressions logistiques et deux forêts aléatoires. Le modèle retenu est associé au run random_forest_None. »

Section du rapport : gestion des expériences et comparaison des modèles.

Précision : les durées visibles sont celles de l'import des résultats dans MLflow. Les temps d'entraînement mesurés avant l'installation de MLflow sont conservés séparément dans la métrique `original_fit_seconds`. Les modèles des trois candidats non retenus n'avaient pas été sauvegardés ; leurs paramètres et résultats historiques sont importés, et le modèle retenu est le seul modèle enregistré.

## Capture 2 - Résultats du modèle retenu

![Métriques de test final du modèle sélectionné](02_mlflow_metriques_test.png)

Légende proposée : « Métriques du test final importées dans MLflow pour le modèle sélectionné sur validation : rappel de 99,683 %, précision de 98,205 % et taux de fausses alertes de 0,962 %. »

Section du rapport : évaluation, analyse des erreurs et traçabilité.

Précision : la description visible indique explicitement qu'il s'agit d'un import historique, sans réentraînement ni nouvelle évaluation du test. Le champ Git automatiquement affiché par MLflow concerne le dépôt parent du workspace ; l'empreinte du code réellement utilisé pour l'entraînement et sa copie sont les références de provenance de cette expérience, jusqu'à la création d'un historique Git propre au projet.

## Capture 3 - Registre et version du modèle

![Version 1 du modèle avec l'alias candidate](03_mlflow_registre_version_1.png)

Légende proposée : « Version 1 du modèle cyber-iot-detector dans le Model Registry. L'alias candidate pointe vers le modèle sélectionné ; les vérifications d'inférence et l'empreinte du modèle sont conservées dans ses tags. »

Section du rapport : Model Registry et versionnage des modèles.

Précision : l'alias candidate indique une candidature locale pour la prochaine étape. Cette capture précède le déploiement de l'API, désormais réalisé aux étapes suivantes.

## Figure 1 - Comparaison sur validation

![Comparaison des rappels et taux de fausses alertes sur validation](../figures/01_comparaison_validation.png)

Légende proposée : « Comparaison des quatre configurations sur validation, après ajustement des seuils sous une contrainte expérimentale de 1 % de fausses alertes. »

Section du rapport : sélection du modèle. Il s'agit d'une figure calculée depuis `reports/experimentation_01/results.json`, pas d'une capture d'écran. Les quatre configurations ont été comparées avant de consulter le test final.

## Figure 2 - Matrice de confusion

![Matrice de confusion du test final](../figures/02_matrice_confusion_test.png)

Légende proposée : « Matrice de confusion de la Random Forest sur 3 653 connexions distinctes : 1 258 attaques détectées, quatre attaques manquées, 23 fausses alertes et 2 368 connexions normales correctement reconnues. »

Section du rapport : analyse des erreurs. Figure calculée depuis les résultats déjà enregistrés, sans réévaluer le test.

## Capture 4 - Documentation de l'API

![Documentation interactive de notre API FastAPI](04_api_documentation.png)

Légende proposée : « Documentation OpenAPI de notre service : état du processus, disponibilité du modèle, identification de sa version et endpoint de prédiction. »

Section du rapport : déploiement et utilisation de l'API.

## Capture 5 - Prédiction réussie

![Réponse HTTP 200 d'une prédiction réelle](05_api_prediction_200.png)

Légende proposée : « Requête de prédiction exécutée depuis Swagger UI. La réponse HTTP 200 identifie la version 1 du modèle, son seuil et la décision suspecte. L'identifiant de requête permet de retrouver l'événement dans les logs. »

Section du rapport : validation du service et démonstration. Le score visible vaut 1 sur cet exemple ; il n'est pas présenté comme une certitude ni comme une probabilité calibrée.

## Capture 6 - Requête invalide refusée

![Réponse HTTP 422 à une requête incomplète](06_api_entree_invalide_422.png)

Légende proposée : « Une requête vide est rejetée en HTTP 422 avant la prédiction, car l'objet features est requis. Le message identifie le champ manquant et porte un identifiant de requête. »

Section du rapport : tests d'intégration et gestion des erreurs.

## Capture 7 - Modèle réellement chargé

![Version et empreinte du modèle exposées par l'API](07_api_version_modele.png)

Légende proposée : « Le endpoint /model confirme la version précise chargée depuis le registre, son seuil, le nombre de variables et l'empreinte du modèle. »

Section du rapport : traçabilité du déploiement.

## Capture 8 - Conteneur Docker actif

![Service API dans Docker Desktop](08_docker_conteneur.png)

Légende proposée : « Le projet Compose cyber-iot-mlops exécute le service api-1 avec l'image cyber-iot-api:0.1.0 et le port 8001:8000. »

Section du rapport : conteneurisation. La capture montre le service actif ; l'état healthy est conservé séparément dans `reports/docker/deployment_evidence.json`.

## Capture 9 - Prédiction du service Docker

![Prédiction HTTP 200 sur le port 8001](09_docker_prediction_200.png)

Légende proposée : « Une requête exécutée sur l'API conteneurisée reçoit HTTP 200 avec la version 1 du détecteur, son seuil et un identifiant de requête. »

Section du rapport : validation du déploiement. Le score d'attaque n'est pas une probabilité calibrée.

## Capture 10 - Provenance du modèle embarqué

![Version et empreinte dans le conteneur](10_docker_version_modele.png)

Légende proposée : « Le endpoint /model confirme l'export de la version 1 du registre MLflow, les 81 variables et l'empreinte du modèle embarqué. »

Section du rapport : reproductibilité et traçabilité du déploiement.

## Capture 11 - Couverture des tests

![Couverture réelle du cœur applicatif et de l'ingestion](11_couverture_tests.jpg)

Légende proposée : « Rapport Coverage.py sous Linux : 90,58 % des lignes et 84,18 % des branches couvertes, soit 89,22 % combinés. Les 40 tests réussissent sans saut et le seuil bloquant est fixé à 80 %. »

Section du rapport : tests et qualité logicielle. Le périmètre comprend tout le paquet cyber_iot et le script d'ingestion ; les scripts d'orchestration ne sont pas inclus dans ce pourcentage. Le rapport complet conserve les lignes et branches non exécutées.

## Capture 12 - Artefact du modèle versionné sur GitHub

![Release du modèle avec archive et empreinte SHA-256](12_github_modele_versionne.jpg)

Légende proposée : « Release model-v1 : export portable de la version 1 du registre MLflow, archive de déploiement et empreinte SHA-256. La provenance UCI et la licence des données sont citées. »

Section du rapport : versionnage et livraison du modèle. Cette archive est distincte du code Git et ne contient pas les données brutes.

## Capture 13 - Pipeline GitHub Actions réussi

![Les deux jobs de qualité et de déploiement de test réussissent](13_github_actions_reussite.jpg)

Légende proposée : « Exécution réelle GitHub Actions n° 3 : le job qualité puis le déploiement du modèle en environnement de test réussissent. Deux artefacts conservent les preuves de test et de déploiement. »

Section du rapport : automatisation CI/CD. Cette exécution est un déclenchement manuel sur main ; le workflow est aussi configuré pour les push et pull requests. L'avertissement de version Node.js visible dans cette première exécution a motivé le passage de upload-artifact v5 à v6. Le service sur le runner est temporaire, et ne constitue pas un hébergement permanent.

## Capture 14 - Déclenchement automatique après push

![Pipeline réussi après un push sur main](14_github_push_reussite.jpg)

Légende proposée : « Le push e86fe83 sur main déclenche automatiquement le workflow n° 5 : qualité, construction et déploiement temporaire du modèle réussissent. »

Section du rapport : démonstration de CI/CD. Le statut global Success et les deux jobs du graphe sont confirmés par l'API GitHub dans `reports/ci/github_push_verification.json`. La capture est conservée localement après le dernier commit pour éviter de déclencher une nouvelle exécution en publiant sa propre preuve.

## Capture 15 - Supervision technique dans Grafana

![Disponibilité, prédictions, latence, mémoire et CPU](15_grafana_supervision.jpg)

Légende proposée : « Tableau de bord alimenté par Prometheus : collecte active, modèle prêt, 120 prédictions servies, décisions suspectes, latence et ressources du processus API. Le rejeu de démonstration distingue les réponses 200 et 422. »

Section du rapport : monitoring technique et applicatif. Les 30 % désignent la part des décisions suspectes, sans mesure de précision opérationnelle. Les valeurs de latence et de mémoire sont celles du moment de la capture, pas un objectif garanti.

## Capture 16 - Indicateurs du modèle et des entrées

![Décisions, scores non calibrés, protocoles et version servie](16_grafana_indicateurs_modele.jpg)

Légende proposée : « Décisions cumulées, distribution des scores et des protocoles du rejeu public. Le service identifie le modèle cyber-iot-detector version 1 et présente des mesures agrégées des flux. »

Section du rapport : monitoring ML. Aucun label réel récent n'est disponible pour calculer une précision en production. Les variations de ces graphiques ne suffisent pas à conclure à une dérive.

## Capture 17 - Journaux centralisés et corrélés

![Recherche du même identifiant dans les logs de prédiction et HTTP](17_grafana_logs_correles.jpg)

Légende proposée : « Le filtre d'identifiant retrouve dans Loki les événements prediction et http_request d'une même requête. Les logs JSON sont transmis depuis le volume de l'API par Grafana Alloy. »

Section du rapport : journalisation et observabilité. L'identifiant est conservé dans le contenu des logs et n'est pas utilisé comme label Prometheus ou Loki. Aucun corps de requête ni vecteur brut des 81 variables n'est journalisé.

## Capture 18 - Collecte Prometheus opérationnelle

![Cible API UP dans Prometheus](18_prometheus_collecte_api.jpg)

Légende proposée : « Prometheus collecte /metrics à l'adresse interne api:8000. La cible cyber-iot-api est UP ; le moment et la durée du dernier scrape sont visibles. »

Section du rapport : validation de la chaîne de surveillance.

## Capture 19 - Comparaison des trois lots

![Synthèse calculée de la dérive](19_drift_synthese.jpg)

Légende proposée : « La synthèse compare les rapports Evidently : zéro variable signalée pour le contrôle identique et la validation historique ; 49 sur 81 après rééchantillonnage des lignes de validation pour obtenir 90 % UDP. La référence comporte 10 959 lignes de train. »

Section du rapport : scénario de dérive. Capture réelle de notre page de synthèse alimentée par les résultats JSON ; cette page est distincte de l'interface native Evidently. Les lots sont historiques ou simulés, sans observation de trafic récent.

## Capture 20 - Alerte dans Evidently

![Rapport natif Evidently sur le scénario simulé](20_evidently_simulation.jpg)

Légende proposée : « L'export HTML natif Evidently indique Dataset Drift detected, 49 variables signalées sur 81 et une proportion de 0,605, supérieure au seuil global de 0,1. »

Section du rapport : détection et réaction à la dérive. Une alerte sur les entrées ne démontre pas une dégradation du modèle. Les distances numériques et catégorielles ont été contrôlées indépendamment. Aucun réentraînement automatique n'a été lancé.

## Capture 21 - Version initiale de l'API de test

![Version 1 avant changement](21_api_test_avant_rollback.jpg)

Légende : « L'API de test sur le port 8002 identifie la version 1, son seuil et son empreinte avant le premier essai. » Le service principal utilise un autre port, 8001.

## Capture 22 - Premier réentraînement suivi dans MLflow

![Premier run réel](22_mlflow_reentrainement.jpg)

Légende : « Le premier run réel conserve les FPR de référence et du candidat, l'origine actual_retraining et l'absence d'utilisation du test final. » Sa version 2 a ensuite échoué au contrôle HTTP à cause d'une signature de types incompatible ; cet essai est conservé pour la traçabilité.

## Capture 23 - Réentraînement après correction de signature

![Run corrigé](23_mlflow_candidat_corrige.jpg)

Légende : « Le second run, associé à la version 3, reprend les mêmes données, paramètres et critères. Les métriques comparatives restent identiques ; le FPR simulé du candidat est 0,0204285, soit 2,043 %, au-dessus du budget de 1 %. » Le candidat n'est pas promu. Le commit affiché automatiquement par MLflow relève du dépôt parent ; la provenance du code exécuté est documentée par ses empreintes.

## Capture 24 - Candidat version 3 servi en test

![Candidat vérifié par HTTP](24_api_test_candidat_version_3.jpg)

Légende : « Après vérification de vingt prédictions de train, /model sur le port de test 8002 identifie la version 3, son seuil et son empreinte. Ce déploiement est un exercice technique isolé. »

## Capture 25 - Version 1 restaurée après rollback

![Rollback vérifié](25_api_test_rollback_version_1.jpg)

Légende : « Le même endpoint de test identifie de nouveau la version 1, avec le seuil et l'empreinte initiaux. Les vingt scores et décisions ont été vérifiés identiques à l'état initial. » La preuve complète 1 → 3 → 1 figure dans `reports/retraining/run_02/deployment.json`. Les conteneurs de test sont arrêtés après capture.

## Capture 26 - Les cinq runs de la commande unique

![Exécution et quatre candidats](26_mlflow_pipeline_complet.jpg)

Légende : « La commande run_pipeline.ps1 crée un run parent et quatre runs enfants dans un registre MLflow neuf. Les cinq exécutions sont terminées ; les modèles ont été entraînés à partir du CSV public téléchargé par la même commande. » L'interface sur 5056 est distincte du suivi historique sur 5055.

## Capture 27 - Sélection et modèle enregistré

![Métriques du candidat sélectionné](27_mlflow_selection_pipeline.jpg)

Légende : « Le run parent conserve les métriques de validation du candidat sélectionné, les liens vers les quatre enfants et le modèle enregistré. Le tag final_test_evaluated=false indique que cette démonstration n'a pas réévalué le test final historique. » Les valeurs affichées concernent la validation, pas un nouveau test indépendant.

## Capture 28 - Validation finale GitHub

![Trois jobs réussis](28_github_validation_finale.jpg)

Légende : « Le run GitHub n° 9 du commit b6ad98e réussit les contrôles applicatifs, les tests Evidently et le déploiement de test. Les artefacts vérifiés confirment 61 tests applicatifs, deux tests Evidently et 92,16 % de couverture. » Cette capture constitue une preuve historique ; les publications suivantes créent d'autres runs.

Total : vingt-huit captures réelles et deux figures, toutes issues de la solution.
