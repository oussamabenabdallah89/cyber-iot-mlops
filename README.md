# Détection de connexions suspectes dans un réseau IoT

Projet individuel MLOps. Sujet validé par l'enseignant, selon confirmation de l'étudiante.

Dépôt : [oussamabenabdallah89/cyber-iot-mlops](https://github.com/oussamabenabdallah89/cyber-iot-mlops).

## Objectif

Classifier un flux réseau en normal ou suspect, comparer deux modèles, puis déployer et surveiller le service. L'analyse des fausses alertes et de la dérive constitue l'angle métier retenu.

## État réel

Étapes réalisées : téléchargement traçable, audit, préparation, séparation et comparaison de deux familles de modèles (quatre configurations). Voir [l'audit brut](reports/01_audit_donnees.md), [les résultats mesurés](reports/experimentation_01/rapport.md) et [les précautions d'interprétation](reports/experimentation_01/interpretation.md). Le modèle retenu et son prétraitement sont sauvegardés ensemble et leur rechargement a été vérifié.

La Random Forest retenue détecte 1 258 attaques sur 1 262 et produit 23 fausses alertes sur 2 391 connexions normales du test dédupliqué. Ces résultats expérimentaux ne constituent pas une validation en réseau réel.

MLflow est opérationnel : quatre runs historiques importés et version 1 du modèle enregistrée avec l'alias `candidate`. L'API FastAPI charge cette version précise et valide les requêtes. Trente-deux tests passent dans l'environnement MLflow/API. L'image Docker est construite et le conteneur est healthy : 32 tests passent aussi sous Linux, 20 prédictions HTTP reproduisent les références et une requête invalide est rejetée en 422. La barrière de qualité compte désormais 40 tests sans saut et 89,22 % de couverture combinée du cœur applicatif et de l'ingestion. Le pipeline GitHub Actions est préparé et sa chaîne est validée localement depuis une copie propre, avec déploiement de test. Une exécution distante GitHub Actions a réussi, avec les deux jobs qualité et déploiement de test. Les tableaux de bord et le suivi automatique de tous les futurs entraînements restent à intégrer.

Consulter [le journal explicatif](reports/journal_avancement.md), [le bilan MLflow](reports/mlflow/etape_mlflow.md), [le bilan API](reports/api/etape_api.md), [le bilan Docker](reports/docker/etape_docker.md) et [les captures et figures du rapport](reports/captures/README.md).

## Lancement depuis un dépôt neuf

Prérequis : Git, Python 3.12 ou supérieur et Docker Desktop disponible. Depuis un clone du dépôt :

```powershell
New-Item -ItemType Directory -Force output
Invoke-WebRequest -Uri 'https://github.com/oussamabenabdallah89/cyber-iot-mlops/releases/download/model-v1/model-v1.zip' -OutFile output/model-v1.zip
$env:MODEL_BUNDLE_SHA256 = '121b7d52cdcbb30664a6a8b11106b6468cd30d661d560624b45f97bbc8ba93fb'
python scripts/model_bundle.py restore
docker compose up -d --build --wait --wait-timeout 120
python scripts/check_docker_api.py
```

La [release `model-v1`](https://github.com/oussamabenabdallah89/cyber-iot-mlops/releases/tag/model-v1) fournit le modèle versionné et son empreinte. Cette voie utilise le modèle exporté et n'exige pas de base MLflow préexistante. Les 20 références de contrôle proviennent de train. Pour conserver les expériences historiques dans une interface MLflow, suivre le bilan MLflow ; ce service est distinct de l'API autonome.

## Tests et CI/CD

```powershell
docker build --target test -t cyber-iot-checks:local .
docker run --rm cyber-iot-checks:local
```

Cette cible ne nécessite ni modèle ni données brutes. Elle exécute Ruff, les tests et la barrière de couverture de 80 %. Le pourcentage inclut les lignes et branches de `src/cyber_iot` et de l'ingestion ; les scripts de lancement sont vérifiés séparément par le pipeline local. Les détails sont dans [le bilan CI](reports/ci/etape_ci.md).

Avec l'environnement MLflow/API et l'archive du modèle disponibles, `python scripts/ci_local.py` valide une copie propre du code et un déploiement temporaire sur le port 8002. Le workflow GitHub Actions déclenche les contrôles sur push et pull request ; le déploiement de test sur `main` requiert les deux variables de l'artefact décrites dans le bilan.

## Docker : lancement validé

```powershell
.\scripts\start_docker.ps1
.\.venv-mlflow\Scripts\python.exe scripts/check_docker_api.py
```

Le script prépare l'export de la version 1, valide Compose, construit l'image et attend la disponibilité de l'API. Le service est disponible sur http://127.0.0.1:8001/docs. Le lancement a été validé après redémarrage de Docker Desktop. Les identifiants de l'image, les résultats Linux et les preuves HTTP figurent dans le bilan Docker.

## API locale

```powershell
.\scripts\start_api.ps1
```

Ouvrir http://127.0.0.1:8000/docs. L'API expose `/health`, `/ready`, `/model` et `/predict`. L'exemple public est disponible dans `examples/predict_request.json`. Les logs structurés sont écrits dans `runtime/api.jsonl`.

Les dépendances de ce service se trouvent dans l'environnement `.venv-mlflow`, à installer avec `requirements-mlflow-lock.txt`. La version du registre, l'empreinte, les variables et le seuil attendus sont définis dans `configs/serving.json`.

## Prérequis et commandes

Python 3.12 ou supérieur. Cette première étape utilise uniquement la bibliothèque standard.
Depuis ce dossier :

```powershell
python scripts/data_pipeline.py
python scripts/data_pipeline.py --audit-only
python -m unittest discover -s tests -v
```

La première commande télécharge l'archive officielle (ou réutilise l'archive locale), contrôle son intégrité, écrit le CSV brut et un manifeste SHA-256, puis produit `reports/data_audit.json`. Le téléchargement dispose de trois tentatives et d'un délai maximal par requête. Les données brutes restent hors Git.

## Environnement isolé et entraînement

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe scripts/train_pipeline.py
```

La dernière commande prépare les données et compare régression logistique (`C=0.1` et `C=1.0`) et Random Forest (profondeur 12 et sans limite explicite). Le modèle et le seuil sont sélectionnés sur validation, puis seul le candidat retenu est évalué sur test, avec une référence triviale. Les prétraitements sont ajustés sur train uniquement.

Les résultats de la première expérience existent déjà : la commande refuse de les écraser pour conserver le test final. La répétition de ce test pour ajuster des choix invaliderait son rôle de test indépendant. Pour une nouvelle expérience explicitement distincte, utiliser par exemple `--output reports/experimentation_02` ; ce seul changement de dossier ne crée pas un nouveau test indépendant, puisque la graine reste identique.

Sorties locales de la première expérience :

- `data/processed/experimentation_01/` : train, validation, test, quarantaine et prédictions de test ;
- `reports/experimentation_01/` : rapport, paramètres, métriques, métadonnées et empreintes ;
- `models/experimentation_01.joblib` : pipeline retenu, liste des variables et seuil de décision.

Les fichiers de données et de modèles sont exclus du Git actuel. Leur publication dans un stockage versionné sera ajoutée avec MLflow et le mécanisme de versionnage des données.

L'audit contrôle les étiquettes, les valeurs manquantes et infinies, les doublons sans l'index et les groupes de variables identiques portant des étiquettes différentes. Une classe inconnue arrête le pipeline : elle n'est jamais automatiquement considérée comme une attaque.

## Données et limites

- Source : [RT-IoT2022, UCI](https://archive.ics.uci.edu/dataset/942/rt-iot2022).
- Archive : https://archive.ics.uci.edu/static/public/942/rt-iot2022.zip
- Citation : S., B. & Nagapadma, R. (2023). RT-IoT2022 [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5P338
- Licence : [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- Provenance : infrastructure IoT expérimentale, trafic normal et scénarios d'attaque simulés, mesures capturées avec Zeek et Flowmeter.
- Les volumes et étiquettes doivent être vérifiés dans le fichier ; la fiche UCI présente des informations de classes qui peuvent différer du contenu téléchargé.
- Jeu historique ; aucune fréquence d'actualisation garantie identifiée sur la fiche UCI. La démonstration utilisera un rejeu, pas une capture réseau en direct.
- Les performances sur ce jeu ne prouvent pas une efficacité sur un réseau réel différent.

## Suite prévue

1. Terminer la publication et vérifier une exécution GitHub Actions distante.
2. Ajouter centralisation des logs, Prometheus, Grafana et rapport de dérive Evidently.
3. Démontrer réentraînement, rollback et pipeline complet en une commande.
4. Finaliser rapport, présentation et vidéo à partir des résultats réels.

Architecture cible : CSV UCI → ingestion → validation/préparation → entraînement → MLflow → API Docker → métriques/logs et analyse de dérive.
