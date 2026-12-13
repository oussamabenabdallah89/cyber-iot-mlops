# Étape Docker : construction et déploiement local validés

## Résultat du 13 décembre 2026

Après le redémarrage de l'ordinateur, le moteur Docker répond. L'image `cyber-iot-api:0.1.0` est construite et le conteneur `cyber-iot-mlops-api-1` est **healthy**. L'API est accessible sur http://127.0.0.1:8001/docs.

- **32 tests réussis sous Linux**, Python 3.12.16 x86_64.
- `pip check` : aucune dépendance incohérente.
- **20 prédictions HTTP** reproduisent les scores et décisions de référence, issus de train.
- Une requête invalide est rejetée en **HTTP 422** ; les réponses portent un identifiant de requête.
- Version servie : `models:/cyber-iot-detector/1`, 81 variables, seuil `0.46004213097780233`.
- Aucun réentraînement ni nouvelle évaluation du test final.

Les preuves mesurées sont conservées dans [container_verification.json](container_verification.json), [deployment_evidence.json](deployment_evidence.json), [linux_tests.log](linux_tests.log), [linux_environment.txt](linux_environment.txt) et [api_container.log](api_container.log). `status.json` résume l'état et les empreintes des fichiers de déploiement.

## Construction et exécution

Le Dockerfile comporte les cibles base, test et runtime. La cible test inclut aussi le script d'ingestion utilisé par les tests. Une première exécution avait révélé son absence ; elle est conservée dans `linux_tests_initial_failure.log`. Après correction, les 32 tests passent dans l'image Linux.

L'image de base est verrouillée :

```text
python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
```

L'image runtime vérifiée porte l'identifiant :

```text
sha256:c972e36577dceaa85bfd0df76ebcf51f7d5ea798cb01da56814756eb1134ea66
```

Son volume mesuré est de 1 223 315 938 octets. Elle conserve les dépendances MLflow nécessaires au chargement du modèle ; sa taille pourra être optimisée ultérieurement. L'image runtime a été construite avant l'écriture explicite du digest dans le Dockerfile et la correction de la cible test : le digest effectif était déjà identique, et cette correction concerne uniquement la cible test.

Compose utilise l'UID 10001, une racine en lecture seule, un tmpfs temporaire et le volume `cyber-iot-mlops_api-logs` pour `/app/runtime`. Le port est lié à `127.0.0.1:8001` vers le port 8000 du conteneur. Le contrôle de santé appelle `/ready`, qui vérifie le chargement du modèle. La configuration résolue est conservée dans `compose_resolved.json`.

## Modèle portable et traçabilité

L'export depuis le registre conserve le pipeline, ses prétraitements, son seuil et sa signature. Les séparateurs de chemins et les métadonnées de transport propres à Windows sont normalisés ; le binaire du modèle conserve son empreinte originale :

```text
72c204d0360607c0211fbe13bbded0230010a55042d8c9ff44b8ce22d480130b
```

Le manifeste d'export conserve aussi les empreintes des fichiers et la provenance `models:/cyber-iot-detector/1`. Le service contrôle l'intégrité au chargement. `/model` indique `mlflow_registry_export` dans le conteneur, et `mlflow_registry` pour le mode natif. Les scores sont comparés aux références avec une tolérance absolue de 1e-12.

Le mode autonome désactive les traces MLflow pour éviter une création implicite de base de suivi ; les logs JSON applicatifs restent actifs. Un contrôle instrumenté sous Windows a confirmé l'absence d'ouverture des bases MLflow pendant les 20 inférences de référence. Le conteneur charge l'export inclus dans l'image sans montage du registre Windows. Les données brutes, environnements Python locaux et secrets sont exclus du contexte de construction.

## Commandes reproductibles

Depuis le dossier du projet, avec Docker Desktop disponible :

```powershell
.\scripts\start_docker.ps1
docker compose ps
.\.venv-mlflow\Scripts\python.exe scripts/check_docker_api.py
docker build --target test -t cyber-iot-api-tests:0.1.0 .
docker run --rm cyber-iot-api-tests:0.1.0
```

Le script de lancement exporte la version du registre, valide Compose, construit l'image et attend la disponibilité. La vérification HTTP ne produit son fichier de réussite qu'après les contrôles réels du service.

## Captures et suite

Trois captures réelles ont été enregistrées dans `reports/captures/` : `08_docker_conteneur.png`, `09_docker_prediction_200.png` et `10_docker_version_modele.png`. Leurs légendes et empreintes complètent les étapes précédentes : dix captures et deux figures au total.

Le blocage du moteur avant redémarrage est conservé comme diagnostic historique dans `engine_diagnostic.json`. Il ne décrit plus l'état courant.

Cette étape valide un déploiement **local** du service de prédiction. La base et l'interface MLflow ne sont pas conteneurisées. Le modèle exporté reste exclu de Git : une source d'artefacts versionnée devra être prévue pour construire depuis un dépôt propre en CI. Aucune publication d'image ni exécution distante de CI n'a eu lieu.

Prochaine étape : mesurer la couverture et intégrer la CI/CD, puis l'observabilité, la dérive, le réentraînement et le rollback.
