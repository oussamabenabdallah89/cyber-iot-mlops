# Couverture, intégration continue et déploiement de test

## Résultat local vérifié

Le 13 décembre 2026, le pipeline a été exécuté depuis une copie propre des sources, sans données brutes, environnement Python local, registre MLflow ou modèle présents au début des tests. La cible Docker `test` se construit indépendamment du modèle de production.

- 40 tests réussis sous Linux Python 3.12.16, zéro erreur, échec ou test ignoré.
- Ruff réussit sur les sources, scripts et tests.
- Coverage.py mesure les lignes et branches du paquet `src/cyber_iot` et de `scripts/data_pipeline.py` : **89,22 % combinés**, pour un seuil bloquant de **80 %**.
- Un contrôle négatif avec un seuil de 99 % renvoie le code 2 attendu : la barrière bloque effectivement une couverture insuffisante.
- Restauration du modèle depuis une archive identifiée par SHA-256, construction runtime et disponibilité vérifiée sur le port 8002.
- Les 20 références issues de train sont reproduites via HTTP, la version et l'empreinte sont contrôlées, une entrée invalide reçoit 422.
- L'environnement de test est arrêté et ses ressources temporaires supprimées après les vérifications. Le service principal sur le port 8001 reste indépendant.

Les preuves sont [checks.json](checks.json), [coverage.txt](coverage.txt), [local_pipeline.json](local_pipeline.json) et [test_deployment.json](test_deployment.json). Les rapports détaillés HTML, XML et JSON sont générés dans `reports/ci/`. L'empreinte des sources utilisées est conservée dans `source_snapshot.json`.

## Ce que mesurent les tests

Les tests couvrent les contrats des données, doublons et conflits, séparation sans fuite, prétraitements, modèles et seuils, sérialisation, validation HTTP, erreurs et intégrité des artefacts. Une nouvelle intégration exécute la chaîne d'entraînement complète sur 100 observations artificielles dans un répertoire temporaire. Cette fixture vérifie le logiciel ; elle ne remplace aucune donnée réelle du TP et ses scores ne sont pas des résultats métier.

Des erreurs réseau simulées vérifient les nouvelles tentatives d'ingestion et l'arrêt après trois échecs. Les archives sont contrôlées contre les modifications, chemins invalides et fichiers non déclarés. Un cas de test a dû préserver le nom ZIP brut pour vérifier les antislashs de la même façon sur Windows et Linux.

La couverture annoncée comprend tout le paquet applicatif et l'ingestion. Les scripts de publication, import historique MLflow, création de visuels et lancement ne font pas partie de ce pourcentage. Le lancement, la construction et les contrôles HTTP sont vérifiés séparément par `ci_local.py`. Certains chemins d'erreur du registre réel et des commandes restent non couverts. Une couverture de 89,22 % ne prouve pas à elle seule l'absence de défaut.

Le seuil de 80 % est un choix du projet, pas une exigence chiffrée de l'enseignant. La configuration suit les options de [Coverage.py](https://coverage.readthedocs.io/en/latest/config.html).

## Pipeline GitHub Actions

Le workflow `.github/workflows/ci.yml` définit deux jobs :

1. Sur push, pull request ou déclenchement manuel : construction Linux de la cible test, Ruff, tests sans saut, seuil de couverture, puis archivage des preuves pendant 14 jours.
2. Après succès, sur la branche `main` hors pull request, si les variables du modèle sont configurées : téléchargement de l'artefact de release, contrôle SHA-256 et manifeste, construction runtime, lancement Compose, vérification HTTP et arrêt de l'environnement éphémère.

Les actions checkout et upload-artifact sont verrouillées par les SHA résolus depuis leurs dépôts officiels. Le jeton intégré conserve uniquement `contents: read`. La récupération de l'artefact se fait par `gh api` avec ce jeton, sans clé personnelle dans le code. Les événements et conditions suivent la [syntaxe officielle GitHub Actions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax).

Le déploiement du job est un environnement de test temporaire sur le runner. Un service permanent distant, le monitoring et le rollback restent des étapes distinctes.

## Modèle versionné hors Git

L'archive `output/model-v1.zip` contient l'export MLflow et son manifeste, sans données brutes ni base locale. Son empreinte est :

```text
121b7d52cdcbb30664a6a8b11106b6468cd30d661d560624b45f97bbc8ba93fb
```

Le contenu est vérifié avant empaquetage et après restauration, sans désérialisation par l'outil de transport. Le chargement du service contrôle ensuite le binaire du modèle. La provenance de données reste [RT-IoT2022, UCI, CC BY 4.0](https://archive.ics.uci.edu/dataset/942/rt-iot2022).

La publication prévoit une release `model-v1` portant cette archive. Les variables du dépôt sont `MODEL_BUNDLE_ASSET_ID` (identifiant numérique de l'asset) et `MODEL_BUNDLE_SHA256` (empreinte ci-dessus). Tant qu'elles sont absentes, le job de déploiement est explicitement ignoré ; le job de qualité continue à fonctionner.

## Reproduire les contrôles

Dans l'environnement MLflow/API existant :

```powershell
.\.venv-mlflow\Scripts\python.exe -m pip install -r requirements-dev-lock.txt
.\.venv-mlflow\Scripts\python.exe scripts/run_checks.py
.\.venv-mlflow\Scripts\python.exe scripts/ci_local.py
```

La dernière commande nécessite Docker et l'archive locale `output/model-v1.zip`. L'archive peut être créée depuis l'export existant avec `scripts/model_bundle.py pack` ; un fichier existant n'est pas écrasé. Sur un dépôt neuf, télécharger l'archive versionnée puis utiliser `scripts/model_bundle.py restore` avec l'empreinte attendue dans `MODEL_BUNDLE_SHA256`.

Alternative Docker pour la qualité uniquement :

```powershell
docker build --target test -t cyber-iot-checks:local .
docker run --rm cyber-iot-checks:local
```

Pour conserver les rapports de cette alternative, monter un dossier local sur `/app/reports/ci`, comme le fait `ci_local.py`.

## Publication et suite

Le dépôt public `oussamabenabdallah89/cyber-iot-mlops` a été créé avec l'accord de l'étudiante. Le code et la [release model-v1](https://github.com/oussamabenabdallah89/cyber-iot-mlops/releases/tag/model-v1) sont publiés. Les deux variables de l'artefact sont configurées, dont l'identifiant d'asset 876874066. L'[exécution distante n° 3](https://github.com/oussamabenabdallah89/cyber-iot-mlops/actions/runs/49178686466) est réussie : qualité et déploiement de test, y compris arrêt de l'environnement éphémère. Ses deux artefacts ont été téléchargés et leurs empreintes contrôlées ; `github_checks.json` confirme les 40 tests et 89,22 %, `github_deployment.json` confirme les 20 références conformes et le rejet 422. Les détails sont dans `github_execution.json`.

Cette première exécution affichait un avertissement de dépréciation Node.js pour upload-artifact v5. L'action a été remplacée par v6, verrouillée sur son SHA officiel. La mise à jour est publiée sur main pour vérifier le déclenchement automatique par push. Les captures réelles et leurs légendes sont conservées dans `reports/captures/`.

Les artefacts d'exécution GitHub expirent après 14 jours ; les résumés de preuve sont également enregistrés dans le projet. La release du modèle reste un artefact de livraison séparé.

Prochaine étape après validation distante : métriques techniques et ML, Prometheus/Grafana, centralisation des logs, puis simulation de dérive.

## Vérification du dernier push

Le [run n° 5](https://github.com/oussamabenabdallah89/cyber-iot-mlops/actions/runs/49179285709), déclenché automatiquement par le push e86fe83 sur main, a réussi ses deux jobs. Le workflow utilise désormais upload-artifact v6. La preuve finale est conservée localement dans `github_push_verification.json` et la capture 14 ; le dépôt publié garde les preuves vérifiées de la première exécution complète.
