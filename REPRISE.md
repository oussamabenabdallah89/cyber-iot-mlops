# Point de reprise : réentraînement et rollback vérifiés

Mis à jour le 13 décembre 2026 après le redémarrage. Projet individuel : détection de connexions suspectes dans un réseau IoT. Sujet validé par l'enseignant.

## État conservé

- Données RT-IoT2022 : 123 117 lignes brutes, 18 265 observations distinctes retenues, séparation sans doublons communs.
- Quatre configurations comparées ; Random Forest sélectionnée sur validation.
- Test final conservé : 1 258 attaques détectées, quatre attaques manquées, 23 fausses alertes.
- MLflow : quatre runs historiques et deux réentraînements ; versions 1, 2 et 3 conservées. `candidate` pointe sur 3, `demo` sur 1. Le service principal reste figé sur 1.
- API FastAPI : validation stricte de 81 variables, version précise, empreinte et logs JSON.
- Docker : image construite, conteneur healthy, port local 8001, modèle exporté autonome.
- Barrière de qualité : 58 tests applicatifs sans saut, 91,30 % de couverture sous Linux ; deux tests Evidently séparés. Pipeline local en copie propre réussi. Preuves : `reports/ci/checks.json`, `evidently_checks.json`, `local_pipeline.json`.
- Evidently 0.7.23 : contrôle identique 0/81, validation 0/81, simulation à 90 % UDP 49/81 (alerte). Trois rapports réels, distances contrôlées indépendamment, test final non utilisé.
- Réentraînement sur train pondéré, candidat version 3 non promu (FPR simulé 2,043 % > 1 %). Démonstration Docker isolée 1 → 3 → 1 réussie, 60 références HTTP et retour aux scores initiaux. Premier échec de signature avec retour automatique conservé dans run_01.
- Vingt-cinq captures réelles et deux figures, avec légendes et manifeste.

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

Relier les étapes depuis la donnée brute jusqu'au modèle enregistré dans un pipeline global en une commande, puis finaliser rapport Word/PDF, PowerPoint et vidéo de trois minutes. Ne pas réutiliser le test final pour régler les choix. Aucun candidat ne doit être présenté comme supérieur en production sur la base de ces validations historiques.

Consulter [le bilan d'observabilité](reports/monitoring/etape_monitoring.md), [le journal](reports/journal_avancement.md) et [les captures](reports/captures/README.md). Continuer à expliquer chaque étape et enregistrer les captures réelles.

Vérification finale : `reports/monitoring/github_execution.json`, `github_checks.json`, `github_deployment.json` et `final_health.json`. Les preuves du dernier run sont enregistrées localement après le commit qu’elles valident, pour la prochaine synchronisation. Les quatre captures de supervision et la configuration sont déjà publiées.

Validation finale de la dérive : commit publié `8ef009a`, [run GitHub n° 7](https://github.com/oussamabenabdallah89/cyber-iot-mlops/actions/runs/49185004211) réussi sur les trois jobs (qualité, Evidently, déploiement de test). Les artefacts confirment 52 tests, 90,83 % de couverture et deux tests Evidently supplémentaires sans saut. Les preuves sont enregistrées localement dans `reports/drift/github_execution.json`, `github_qualite_checks.json`, `github_evidently_checks.json` et `github_deployment.json`, après le commit qu'elles valident, pour la prochaine synchronisation. Les archives téléchargées ont leurs empreintes vérifiées. `reports/drift/final_health.json` confirme le modèle local version 1 prêt après l'étape. Prochaine étape : réentraînement et rollback.

Étape 9 : bilan `reports/retraining/etape_retraining.md`, incident `incident_signature.md`, résultat final `run_02/results.json`, preuve de rollback `run_02/deployment.json` (`success: true`). Conserver aussi `run_01`, dont le déploiement reste incomplet après échec et retour automatique. Modèles locaux : `models/retraining_run_01.joblib` et `retraining_run_02.joblib`. Contextes/images figés sous `output/lifecycle/`, journaux dans les volumes des projets `cyber-iot-lifecycle-run-01` et `cyber-iot-lifecycle-run-02`. Les deux projets sont arrêtés ; port 8002 libre. Le serveur MLflow a été relancé en arrière-plan sur 5055. Le service principal est prêt sur 8001 ; preuve `reports/retraining/final_health.json`.

Reproduction de cette étape : choisir un nouveau dossier, par exemple `scripts/run_retraining.py --output reports/retraining/run_03`, puis `scripts/demo_lifecycle.py all --run run_03`, et `stop --run run_03`, avec `.venv-mlflow/Scripts/python.exe`. Prérequis décrits dans le bilan. Ne pas écraser les versions, résultats et images historiques. Aucun réentraînement n'est déclenché automatiquement par la CI GitHub.
