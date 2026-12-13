# Point de reprise : Docker validé

Mis à jour le 13 décembre 2026 après le redémarrage. Projet individuel : détection de connexions suspectes dans un réseau IoT. Sujet validé par l'enseignant.

## État conservé

- Données RT-IoT2022 : 123 117 lignes brutes, 18 265 observations distinctes retenues, séparation sans doublons communs.
- Quatre configurations comparées ; Random Forest sélectionnée sur validation.
- Test final conservé : 1 258 attaques détectées, quatre attaques manquées, 23 fausses alertes.
- MLflow : quatre runs historiques importés, version 1 de `cyber-iot-detector`, alias `candidate`.
- API FastAPI : validation stricte de 81 variables, version précise, empreinte et logs JSON.
- Docker : image construite, conteneur healthy, port local 8001, modèle exporté autonome.
- 32 tests réussis sous Windows et sous Linux ; 20 références de train reproduites via HTTP dans Docker, entrée invalide rejetée en 422.
- Dix captures réelles et deux figures, avec légendes et manifeste.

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

## Prochaine étape

Mesurer la couverture des tests et préparer la CI/CD GitHub Actions. Prévoir une source d'artefacts versionnée pour la construction en CI ; le modèle exporté est actuellement local et exclu de Git. Puis intégrer observabilité, dérive, réentraînement et rollback.

Consulter [le bilan Docker](reports/docker/etape_docker.md), [les preuves structurées](reports/docker/deployment_evidence.json), [le journal](reports/journal_avancement.md) et [les captures et légendes](reports/captures/README.md).

Continuer à expliquer chaque étape et enregistrer les captures réelles. Ne pas réentraîner ni réévaluer le test final pour une simple reprise. L'archive créée avant le redémarrage reste une sauvegarde historique ; elle précède cette validation Docker. Les nouveaux résultats sont enregistrés dans le dossier de travail.
