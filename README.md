# Détection de connexions suspectes dans un réseau IoT

Projet individuel MLOps. Sujet validé par l'enseignant, selon confirmation de l'étudiante.

Dépôt : [oussamabenabdallah89/cyber-iot-mlops](https://github.com/oussamabenabdallah89/cyber-iot-mlops).

## Objectif

Classifier un flux réseau en normal ou suspect, comparer deux modèles, puis déployer et surveiller le service. L'analyse des fausses alertes et de la dérive constitue l'angle métier retenu.

## État réel

Étapes réalisées : téléchargement traçable, audit, préparation, séparation et comparaison de deux familles de modèles (quatre configurations). Voir [l'audit brut](reports/01_audit_donnees.md), [les résultats mesurés](reports/experimentation_01/rapport.md) et [les précautions d'interprétation](reports/experimentation_01/interpretation.md). Le modèle retenu et son prétraitement sont sauvegardés ensemble et leur rechargement a été vérifié.

La Random Forest retenue détecte 1 258 attaques sur 1 262 et produit 23 fausses alertes sur 2 391 connexions normales du test dédupliqué. Ces résultats expérimentaux ne constituent pas une validation en réseau réel.

MLflow conserve les quatre runs historiques et deux réentraînements réellement suivis. L'API principale charge la version 1 et valide les requêtes. La barrière de qualité comprend 61 tests applicatifs sans saut, avec 92,16 % de couverture combinée sous Linux ; deux tests Evidently supplémentaires s'exécutent séparément. La CI/CD GitHub Actions, Docker et la supervision Prometheus/Grafana/Loki/Alloy sont démontrés. Evidently détecte la dérive simulée de 49 variables sur 81, contre zéro sur la validation historique. Un candidat version 3 est comparé, servi sur une API de test puis remplacé par la version 1 avec vérification des mêmes scores. Il reste non promu : son FPR simulé de 2,043 % dépasse le budget de 1 %. Le pipeline global depuis le téléchargement public jusqu'au registre isolé fonctionne maintenant en une commande, avec quatre entraînements et vérification du modèle rechargé.

Consulter [le journal explicatif](reports/journal_avancement.md), [le bilan MLflow](reports/mlflow/etape_mlflow.md), [le bilan API](reports/api/etape_api.md), [le bilan Docker](reports/docker/etape_docker.md) et [les captures et figures du rapport](reports/captures/README.md).

## Données brutes vers MLflow en une commande

Depuis un clone propre, avec Docker Desktop démarré, PowerShell et un accès réseau :

```powershell
.\scripts\run_pipeline.ps1 -Run run_01
```

La commande construit l'environnement Python verrouillé dans Docker, télécharge et vérifie la source UCI, audite/prépare les données, entraîne quatre configurations, les compare sur validation puis enregistre et recharge le modèle retenu dans MLflow. Aucun Python local, modèle ou registre préexistants ne sont requis pour cette voie. Le test final historique n'est pas réévalué. Le registre est isolé du service principal.

Les résultats conservés sur cet ordinateur sont ceux de `run_02` ; les identifiants existants sont protégés contre l'écrasement. Pour une nouvelle réalisation locale : `.\scripts\run_pipeline.ps1 -Run run_03 -UiPort 5057` (identifiant et port libres). Artefacts et base : `output/full-pipeline/<identifiant>/`. Preuves publiables : `reports/pipeline/<identifiant>/`. Consultation conservée : http://127.0.0.1:5056. Voir [le bilan, les limites et la reprise](reports/pipeline/etape_pipeline.md).

## Servir la version de référence depuis un dépôt neuf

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

## Observabilité locale

Après restauration du modèle depuis la release :

```powershell
.\scripts\start_monitoring.ps1
.\.venv-mlflow\Scripts\python.exe scripts/check_monitoring.py
```

Le premier script démarre les cinq services. Le second nécessite l'environnement MLflow/API complet et ajoute un rejeu de démonstration sur des références de train. Il vérifie les compteurs, les sources Grafana, les requêtes des panneaux et la corrélation des logs dans Loki.

Ouvrir [Grafana](http://127.0.0.1:3000/d/cyber-iot) ou [les cibles Prometheus](http://127.0.0.1:9090/targets). Grafana utilise le compte `admin` et le mot de passe aléatoire du fichier local `runtime/grafana_admin_password.txt`, créé au premier lancement et exclu de Git. Conserver ce fichier avec le volume Grafana ; les journaux, métriques et positions du collecteur disposent de volumes persistants.

Le dashboard présente disponibilité, erreurs, latence, CPU/mémoire du processus, décisions, scores, protocoles et version du modèle. Le filtre d'identifiant permet de retrouver une requête dans les journaux JSON centralisés. Les quatre règles Prometheus sont validées avec Promtool ; aucun envoi externe de notification n'est configuré. Voir [le bilan d'observabilité](reports/monitoring/etape_monitoring.md) et ses limites d'interprétation.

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

## Dérive des données

Les rapports Evidently comparent les entrées de train avec un contrôle identique, la validation historique et un rééchantillonnage à 90 % UDP. Les seuils ont été fixés avant calcul. Le test final reste à l'écart ; l'alerte n'établit pas une baisse de performance. Voir [la méthode, les résultats et les commandes](reports/drift/etape_drift.md), [la synthèse HTML](reports/drift/run_01/index.html) et [l'alerte structurée](reports/drift/run_01/alert.json).

Evidently utilise `.venv-drift` et `requirements-drift-lock.txt`. La CI dispose d'un job séparé et le déploiement de test attend les contrôles applicatifs et Evidently. Le pipeline local `scripts/ci_local.py` vérifie également les deux environnements depuis une copie propre. Il ne remplace pas la génération du rapport métier.

## Réentraînement et rollback

La politique du candidat et les critères sont fixés dans `configs/retraining.json`. `scripts/run_retraining.py` ajuste le modèle sur train pondéré, choisit son seuil sur validation et enregistre automatiquement métriques, provenance et modèle dans MLflow. `scripts/demo_lifecycle.py` démontre le cycle sur une API Docker isolée, port 8002. Le service principal reste sur 8001 avec la version 1. Voir [le bilan, les commandes et les limites](reports/retraining/etape_retraining.md), [la comparaison](reports/retraining/run_02/results.json) et [la preuve du rollback](reports/retraining/run_02/deployment.json).

Le premier essai a aussi démontré un retour automatique après une incompatibilité de signature MLflow. Les preuves de cet échec sont conservées, la correction est testée et les critères de comparaison sont inchangés. L'alias `candidate` désigne maintenant la version 3, tandis que l'alias de démonstration `demo` est revenu sur 1. Le service charge une version précise et ne suit pas automatiquement un alias. Les conteneurs de test sont arrêtés après vérification ; les modèles et la base MLflow sont conservés localement.

## Livrables et préparation de la soutenance

Le [rapport Word de 16 pages](livrables/Rapport_technique_Cyber_IoT_Oussama_Ben_Abdallah_corrige.docx) et sa [version PDF](livrables/Rapport_technique_Cyber_IoT_Oussama_Ben_Abdallah_corrige.pdf) expliquent la solution, ses résultats et ses limites. Ils comportent les captures réelles de l'application et des outils.

Le [guide de démonstration](livrables/Guide_demonstration.md) fournit les commandes, les résultats attendus et un déroulé vidéo de trois minutes. Le [contrôle des livrables](livrables/Controle_des_livrables.md) relie chaque exigence aux preuves et composants du dépôt.

La présentation de 15 diapositives est disponible dans le lecteur de présentation de la conversation Codex ; télécharger son export `.pptx` pour la remise. Répéter la démonstration et enregistrer la vidéo avec la narration de l'auteur restent à faire.

Architecture cible : CSV UCI → ingestion → validation/préparation → entraînement → MLflow → API Docker → métriques/logs et analyse de dérive.
