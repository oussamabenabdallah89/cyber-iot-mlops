# Point de reprise : dérive des données

Mis à jour le 13 décembre 2026 après le redémarrage. Projet individuel : détection de connexions suspectes dans un réseau IoT. Sujet validé par l'enseignant.

## État conservé

- Données RT-IoT2022 : 123 117 lignes brutes, 18 265 observations distinctes retenues, séparation sans doublons communs.
- Quatre configurations comparées ; Random Forest sélectionnée sur validation.
- Test final conservé : 1 258 attaques détectées, quatre attaques manquées, 23 fausses alertes.
- MLflow : quatre runs historiques importés, version 1 de `cyber-iot-detector`, alias `candidate`.
- API FastAPI : validation stricte de 81 variables, version précise, empreinte et logs JSON.
- Docker : image construite, conteneur healthy, port local 8001, modèle exporté autonome.
- Barrière de qualité portée à 52 tests applicatifs ; deux tests d'intégration Evidently séparés. Résultats mesurés : `reports/ci/checks.json` et `evidently_checks.json`.
- Evidently 0.7.23 : contrôle identique 0/81, validation 0/81, simulation à 90 % UDP 49/81 (alerte). Trois rapports réels, distances contrôlées indépendamment, test final non utilisé.
- Vingt captures réelles et deux figures, avec légendes et manifeste.

## Reprise pratique

Les cinq services API, Prometheus, Grafana, Loki et Alloy ont été laissés en fonctionnement. Vérifier avec `docker compose ps` depuis le dossier du projet. Documentation : http://127.0.0.1:8001/docs.

Pour relancer et vérifier si nécessaire :

```powershell
.\scripts\start_docker.ps1
.\.venv-mlflow\Scripts\python.exe scripts/check_docker_api.py
```

Les serveurs natifs MLflow et API s'étaient arrêtés avec le redémarrage ; ils ne sont pas nécessaires aux prédictions du conteneur. Pour les ouvrir si nécessaire, dans deux terminaux distincts :

```powershell
.\scripts\start_mlflow.ps1
.\scripts\start_api.ps1
```

MLflow : http://127.0.0.1:5055. API native : http://127.0.0.1:8000/docs.

## Observabilité disponible

Grafana : http://127.0.0.1:3000/d/cyber-iot. Compte admin ; mot de passe dans `runtime/grafana_admin_password.txt`, exclu de Git. Prometheus : http://127.0.0.1:9090/targets et /alerts. API : port 8001, métriques sur /metrics.

Lancement : `scripts/start_monitoring.ps1`. Vérification : `.venv-mlflow/Scripts/python.exe scripts/check_monitoring.py`. La vérification rejoue des références de train et ajoute du trafic réel à la démonstration. Elle ne réentraîne pas et ne réévalue pas le test final.

Preuve de cette étape : `reports/monitoring/verification.json`. 120 prédictions vérifiées (84 normales, 36 suspectes), six refus 422, métriques Prometheus, sources/panneaux Grafana et logs corrélés dans Loki. Quatre règles sont chargées et Promtool valide leur configuration ainsi que le délai d'une alerte sur séries de test. Les compteurs peuvent évoluer après les captures. La pile complète est vérifiée localement ; la CI teste l'API et valide les règles, sans lancer tout le monitoring.

Les images de supervision sont verrouillées par digest. Les configurations se trouvent dans `monitoring/` et `compose.monitoring.yml`. Le secret Grafana et ses volumes doivent être conservés ensemble ; ne pas les publier.

## Publication et provenance

Dépôt public autorisé : https://github.com/oussamabenabdallah89/cyber-iot-mlops. La copie Git indépendante est dans `output/github-repository` ; le dossier principal reste le dossier de travail. Utiliser `scripts/sync_publication.py` avant un commit pour recopier uniquement les fichiers autorisés. Ne pas publier le dépôt parent, les environnements, données et bases locales.

La release model-v1 reste inchangée : archive `output/model-v1.zip`, SHA-256 `121b7d52cdcbb30664a6a8b11106b6468cd30d661d560624b45f97bbc8ba93fb`, asset GitHub 876874066. Le binaire du modèle conserve son empreinte d'origine. L'étape d'observabilité est publiée au commit e966d7a. Le run GitHub n° 6 a réussi ses deux jobs, dont la validation Prometheus/Promtool et le déploiement de test. URL : https://github.com/oussamabenabdallah89/cyber-iot-mlops/actions/runs/49182216294.

## Dérive disponible

Environnement `.venv-drift`, dépendances verrouillées séparément de l'API. Politique fixée dans `configs/drift.json`, méthode et limites dans `reports/drift/etape_drift.md`. Résultats conservés : `reports/drift/run_01/summary.json`, trois exports HTML/JSON, alerte et événements JSONL. Lot simulé : `data/drift/run_01/simulation.csv`, exclu de Git. Aucun entraînement n'a été effectué à cette étape. Le serveur de consultation local utilise le port 8012 ; sa commande figure dans le bilan.

Le script `scripts/run_drift.py` refuse d'écraser les résultats ; pour une reproduction utiliser `--output reports/drift/run_02`. Il vérifie les empreintes train/validation et peut reconstruire ces deux partitions depuis la source figée dans un clone propre. La simulation contient des répétitions, pas de nouvelles observations indépendantes.

## Prochaine étape

Démontrer un réentraînement traçable, une évaluation de candidat et un rollback vers une version vérifiée, puis finaliser les livrables. Ne pas utiliser le test final pour régler ces choix. L'alerte de dérive n'est pas une preuve de dégradation du modèle.

Consulter [le bilan d'observabilité](reports/monitoring/etape_monitoring.md), [le journal](reports/journal_avancement.md) et [les captures](reports/captures/README.md). Continuer à expliquer chaque étape et enregistrer les captures réelles.

Vérification finale : `reports/monitoring/github_execution.json`, `github_checks.json`, `github_deployment.json` et `final_health.json`. Les preuves du dernier run sont enregistrées localement après le commit qu’elles valident, pour la prochaine synchronisation. Les quatre captures de supervision et la configuration sont déjà publiées.
