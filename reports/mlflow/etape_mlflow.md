# Étape réalisée : MLflow Tracking et Model Registry

## Ce qui était déjà fait

Les données ont été téléchargées et auditées, puis préparées sans doublons communs aux partitions. Deux familles de modèles ont été comparées sur validation. La Random Forest retenue, son prétraitement, ses 81 variables et son seuil ont été sauvegardés dans un artefact local. Le test final a été évalué une fois pour le candidat sélectionné et une référence triviale.

## Ce que nous avons ajouté

MLflow 3.7.0 est installé dans `.venv-mlflow`, distinct de `.venv`. MLflow impose Pandas inférieur à 3, alors que l'expérience initiale utilisait Pandas 3.0.2. Les versions de l'environnement initial sont donc conservées, et un fichier `requirements-mlflow-lock.txt` décrit le nouvel environnement vérifié. SQLAlchemy est fixé à 2.0.45 pour sa compatibilité avec cette version de MLflow.

Le suivi utilise une base SQLite locale (`runtime/mlflow.db`) et un dossier local d'artefacts (`runtime/artifacts`). C'est une première configuration reproductible pour le projet individuel. PostgreSQL et MinIO ne sont pas encore configurés ; ils pourront être intégrés lors de la conteneurisation. La documentation MLflow confirme la prise en charge de SQLite et la nécessité d'un backend de base de données pour le registre : [hébergement local](https://mlflow.org/docs/latest/self-hosting/), [Model Registry](https://mlflow.org/docs/latest/ml/model-registry/workflow/).

Les quatre configurations historiques sont consultables dans une même expérience. Chaque run conserve paramètres, métriques d'entraînement et de validation, durée d'entraînement originale et pièces justificatives. Les métriques de test ne sont attachées qu'au run du modèle sélectionné. Les runs sont explicitement marqués `historical_import` : leurs dates et durées visibles correspondent à l'import, pas à de nouveaux entraînements.

La version 1 du modèle `cyber-iot-detector` est enregistrée, avec l'alias `candidate`. Le modèle MLflow expose trois sorties : `attack_score`, `prediction` et `label`. Son enveloppe Python applique le seuil choisi sur validation, soit environ 0,460042, et inclut les prétraitements. Le score n'est pas présenté comme une probabilité calibrée.

## Pourquoi cette étape est utile

Les résultats deviennent consultables dans une interface commune et reliés à leur source. La future API pourra charger une version identifiée du modèle plutôt qu'un fichier choisi manuellement. L'alias fournit une référence modifiable vers une version, tandis que l'URI `models:/cyber-iot-detector/1` désigne une version précise.

Le seuil fait partie du comportement du détecteur : une prédiction fondée sur le seuil par défaut de 0,5 pourrait produire des alertes différentes. Le registre conserve donc l'ensemble « prétraitement + modèle + seuil », comme une unité d'inférence.

## Vérifications effectuées

- 15 tests locaux réussis dans `.venv-mlflow`, dont le contrôle du seuil et le rejet d'entrées invalides.
- `pip check` réussi dans les deux environnements.
- Rechargement de la version enregistrée et comparaison avec une référence exportée depuis l'environnement initial : mêmes scores à une tolérance absolue de 1e-12 et mêmes décisions sur 20 exemples d'entraînement.
- Contrôle des métriques MLflow contre le JSON original.
- Second import exécuté : toujours quatre runs terminés et une seule version du modèle.
- Interface MLflow ouverte et vérifiée visuellement ; trois captures réelles sauvegardées.
- Deux figures produites à partir des résultats enregistrés et vérifiées visuellement.

Les preuves structurées sont conservées dans `registration.json`, `verification.json`, `reference_predictions.json` et le manifeste des captures. Aucune nouvelle mesure de performance du test n'a été calculée pendant cette étape.

## Commandes de reproduction

Depuis le dossier du projet :

```powershell
python -m venv .venv-mlflow
.\.venv-mlflow\Scripts\python.exe -m pip install -r requirements-mlflow-lock.txt
.\.venv\Scripts\python.exe scripts/export_reference.py
.\.venv-mlflow\Scripts\python.exe scripts/register_experiment.py
.\.venv-mlflow\Scripts\python.exe -m unittest discover -s tests -v
.\.venv-mlflow\Scripts\python.exe scripts/create_report_figures.py
.\scripts\start_mlflow.ps1
```

Le téléchargement et la première expérience doivent avoir été exécutés au préalable, comme indiqué dans le README. Le script d'import réutilise les runs et la version existants pour cette même expérience. Le serveur est accessible à `http://127.0.0.1:5055`, uniquement sur l'ordinateur local. Un seul worker est utilisé pour éviter un problème de partage de sockets constaté avec plusieurs workers sous Windows.

Les chemins absolus inscrits dans la base et les artefacts sont propres à cet ordinateur. Pour reproduire sur une autre machine, recréer le suivi avec les scripts depuis les données et les résultats référencés ; ne pas déplacer la base locale seule en supposant ses chemins portables.

## Ce qu'il reste à faire

Cette étape importe fidèlement une expérience antérieure. Elle ne constitue pas encore un suivi automatique pendant tous les futurs entraînements. L'enchaînement complet extraction, entraînement, enregistrement et déploiement en une commande reste à intégrer, ainsi que la gestion des échecs et la promotion contrôlée des versions.

La prochaine étape sera FastAPI : charger une version précise du registre, valider les entrées, retourner la prédiction et la version, puis tester les cas valides et les erreurs. Les captures correspondantes seront ajoutées au fur et à mesure. Ensuite viendront Docker, CI/CD, monitoring et dérive.
