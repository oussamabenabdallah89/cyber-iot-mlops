# Point de reprise : publication et CI/CD

Mis à jour le 13 décembre 2026 après le redémarrage. Projet individuel : détection de connexions suspectes dans un réseau IoT. Sujet validé par l'enseignant.

## État conservé

- Données RT-IoT2022 : 123 117 lignes brutes, 18 265 observations distinctes retenues, séparation sans doublons communs.
- Quatre configurations comparées ; Random Forest sélectionnée sur validation.
- Test final conservé : 1 258 attaques détectées, quatre attaques manquées, 23 fausses alertes.
- MLflow : quatre runs historiques importés, version 1 de `cyber-iot-detector`, alias `candidate`.
- API FastAPI : validation stricte de 81 variables, version précise, empreinte et logs JSON.
- Docker : image construite, conteneur healthy, port local 8001, modèle exporté autonome.
- 32 tests réussis sous Windows et sous Linux ; 20 références de train reproduites via HTTP dans Docker, entrée invalide rejetée en 422.
- Treize captures réelles et deux figures, avec légendes et manifeste.

## Reprise pratique

Le service Docker a été laissé en fonctionnement. Vérifier avec `docker compose ps` depuis le dossier du projet. Documentation : http://127.0.0.1:8001/docs.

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

## Couverture et publication

La chaîne CI locale réussit depuis une copie propre : 40 tests, zéro saut, Ruff et 89,22 % de couverture combinée du paquet applicatif et de l'ingestion. Le déploiement de test sur 8002 reproduit les 20 références et refuse une entrée invalide ; l'environnement éphémère est supprimé ensuite.

L'étudiante a autorisé la création et la publication d'un dépôt public : https://github.com/oussamabenabdallah89/cyber-iot-mlops. Le code est publié depuis la copie Git indépendante `output/github-repository` ; le dossier principal reste le dossier de travail. Utiliser `scripts/sync_publication.py` pour recopier les fichiers autorisés avant un commit. Ne jamais publier le dépôt parent ni les environnements, données et bases locales.

La release model-v1 est publiée. Archive locale : `output/model-v1.zip`, SHA-256 `121b7d52cdcbb30664a6a8b11106b6468cd30d661d560624b45f97bbc8ba93fb`. Les variables GitHub de l'asset et de son empreinte sont configurées. L'asset id est 876874066.

Exécution distante suivie : https://github.com/oussamabenabdallah89/cyber-iot-mlops/actions/runs/49178686466. Les deux jobs qualité et déploiement de test sont réussis. Les artefacts téléchargés confirment les 40 tests, la couverture et les 20 références HTTP conformes. Voir `reports/ci/github_execution.json` et le bilan CI pour le dernier état.

## Prochaine étape

Vérifier le dernier push automatique si nécessaire, puis intégrer l'observabilité : métriques techniques/ML, Prometheus, Grafana et logs centralisés. La dérive, le réentraînement et le rollback suivront.

Consulter [le bilan Docker](reports/docker/etape_docker.md), [les preuves structurées](reports/docker/deployment_evidence.json), [le journal](reports/journal_avancement.md) et [les captures et légendes](reports/captures/README.md).

Continuer à expliquer chaque étape et enregistrer les captures réelles. Ne pas réentraîner ni réévaluer le test final pour une simple reprise. L'archive créée avant le redémarrage reste une sauvegarde historique ; elle précède cette validation Docker. Les nouveaux résultats sont enregistrés dans le dossier de travail.
