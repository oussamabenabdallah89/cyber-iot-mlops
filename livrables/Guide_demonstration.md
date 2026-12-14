# Démonstration fonctionnelle du projet Cyber IoT

Auteur : Oussama Ben Abdallah. Réalisation de référence du 13 décembre 2026.

Ce guide permet de présenter les composants réellement réalisés et de répondre aux demandes de l’enseignant. Les résultats conservés sont ceux des rapports du dépôt. Une nouvelle exécution crée de nouveaux identifiants MLflow ; elle ne doit pas écraser une réalisation ni réévaluer le test final pour modifier les choix.

## Préparation de la séance

Ouvrir PowerShell 7 dans le dossier `cyber-iot-mlops`. Docker Desktop doit être démarré. Préparer les onglets suivants :

| Élément | Adresse ou preuve |
| --- | --- |
| Dépôt | https://github.com/oussamabenabdallah89/cyber-iot-mlops |
| Dernière CI validée | https://github.com/oussamabenabdallah89/cyber-iot-mlops/actions/runs/49191128785 |
| API principale | http://127.0.0.1:8001/docs |
| MLflow historique | http://127.0.0.1:5055 |
| MLflow du pipeline complet | http://127.0.0.1:5056 |
| Grafana | http://127.0.0.1:3000/d/cyber-iot |
| Prometheus | http://127.0.0.1:9090/targets |
| Dérive | `reports/drift/run_01/index.html` et `simulation.html` |
| Rollback conservé | `reports/retraining/run_02/deployment.json` |

Vérifier l’API avec `Invoke-RestMethod http://127.0.0.1:8001/ready`. Réponse attendue : ready, cyber-iot-detector version 1. Le mot de passe Grafana est conservé dans `runtime/grafana_admin_password.txt`, hors Git. Ne pas l’afficher dans une vidéo ou un partage d’écran.

Si nécessaire, relancer la pile existante avec `scripts/start_monitoring.ps1`. Pour le MLflow isolé conservé : `docker start cyber-iot-pipeline-ui-run-02`. Pour le suivi historique : `scripts/start_mlflow.ps1` dans un terminal distinct. Les deux bases et leurs artefacts doivent rester ensemble.

## Parcours complet et résultats attendus

### 1 Source extraction et préparation

Montrer le manifeste `reports/pipeline/run_02/source_manifest.json`, l’URL UCI, la licence CC BY 4.0 et le SHA-256 du CSV. Présenter les 123 117 lignes brutes, les 503 lignes mises en quarantaine et les 104 349 répétitions supprimées après exclusion des ports. Il reste 18 265 observations distinctes.

Pour exécuter la chaîne réelle depuis la source publique avec un identifiant et un port encore libres :

```powershell
.\scripts\run_pipeline.ps1 -Run demo_01 -UiPort 5057
```

Cette commande télécharge, audite, prépare, entraîne quatre configurations, les évalue sur validation et enregistre le modèle retenu dans un registre isolé. Elle vérifie vingt scores après rechargement. Les six étapes doivent afficher success et `reports/pipeline/demo_01/status.json` doit contenir `success: true`. Le test final n’est ni exporté ni évalué dans cette démonstration.

Le premier lancement peut être plus long à cause des téléchargements. Pour une nouvelle répétition, choisir un autre identifiant et un port libre, ou arrêter l’ancienne interface pour libérer son port. Ne pas supprimer les preuves pour masquer une erreur.

### 2 Expériences et registre MLflow

Dans l’interface du pipeline, ouvrir l’expérience puis développer le run parent. Montrer les quatre enfants, leurs paramètres, métriques de validation et le modèle retenu. Sur la réalisation conservée run_02, la forêt sans profondeur limitée est sélectionnée avec un seuil de 0,46004213097780233.

Expliquer la différence entre le registre historique `cyber-iot-detector`, dont la version 1 sert l’API, et le registre isolé `cyber-iot-detector-pipeline`. La version 1 de ce second registre ne remplace pas le service principal.

### 3 Tests et pipeline CI CD

Montrer le run GitHub n° 9 : qualité, Evidently et déploiement de test réussis. Les preuves téléchargées confirment 61 tests applicatifs, deux tests Evidently séparés et 92,16 % de couverture combinée sous Linux.

Si l’enseignant demande d’exécuter un test rapidement :

```powershell
.\.venv-mlflow\Scripts\python.exe -m unittest discover -s tests -p test_lifecycle.py -v
```

Pour la barrière complète depuis une copie propre, avec les dépendances locales prévues :

```powershell
.\.venv-mlflow\Scripts\python.exe scripts/ci_local.py
```

La suite complète peut dépasser le temps de la vidéo. Présenter une exécution validée comme telle, sans la faire passer pour une nouvelle exécution en direct. Une modification du code suivie d’un push doit déclencher un nouveau run. Aucune nouvelle publication n’est nécessaire pour expliquer les preuves conservées.

### 4 API et nouvelle entrée

Dans Swagger, montrer /ready, /model et /predict. Pour envoyer une référence publique :

```powershell
$payload = Get-Content examples/predict_request.json -Raw
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8001/predict `
  -ContentType 'application/json' -Body $payload
```

Résultat attendu : HTTP 200 avec score, décision, libellé, seuil, version 1 et request_id. Pour modifier une entrée sans changer les fichiers de référence :

```powershell
$changed = $payload | ConvertFrom-Json
$changed.features.flow_duration = [double]$changed.features.flow_duration + 0.1
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8001/predict `
  -ContentType 'application/json' -Body ($changed | ConvertTo-Json -Depth 8)
```

Une modification valide ne garantit pas un changement de décision ; le résultat dépend du modèle et du seuil. Pour démontrer le refus d’une entrée invalide, depuis PowerShell 7 :

```powershell
Invoke-WebRequest -Method Post -Uri http://127.0.0.1:8001/predict `
  -ContentType 'application/json' -Body '{}' -SkipHttpErrorCheck |
  Select-Object StatusCode, Content
```

Le code attendu est 422. Ne pas confondre ce refus contrôlé avec une panne de service.

### 5 Dashboard et journaux

Ouvrir Grafana. Montrer disponibilité, requêtes, erreurs, latence, ressources du processus et décisions. Les compteurs peuvent évoluer ; les 120 prédictions et 30 % de décisions suspectes des captures proviennent d’un rejeu précis, pas d’une fréquence d’attaques en exploitation.

Copier un request_id de la nouvelle prédiction et l’utiliser dans le filtre de journaux du dashboard. Montrer les événements prediction et http_request dans Loki. Les identifiants servent à la corrélation et ne deviennent pas des labels à cardinalité non bornée. Aucun corps brut de requête ni secret n’est journalisé.

### 6 Simulation et détection de dérive

Ouvrir la synthèse HTML puis le rapport Evidently. Expliquer les trois comparaisons : contrôle identique 0/81, validation historique 0/81, simulation à 90 % UDP 49/81. Les seuils ont été fixés avant calcul. Le scénario rééchantillonne des lignes entières avec remise et contient 1 973 répétitions supplémentaires de groupes.

Pour recalculer dans un nouveau dossier, si demandé :

```powershell
.\.venv-drift\Scripts\python.exe scripts/run_drift.py --output reports/drift/demo_01
```

Cette commande conserve les rapports existants. Une alerte sur les entrées ne prouve pas un changement de relation avec la cible ni une dégradation récente sur un réseau réel.

### 7 Réentraînement et rollback

La preuve conservée `reports/retraining/run_02/deployment.json` montre la succession 1, 3, 1 et soixante prédictions conformes. Le candidat n’est pas promu : son FPR simulé de 2,043 % dépasse le budget de 1 %, même s’il améliore légèrement les 2,192 % de la référence sur ce scénario.

Pour une nouvelle démonstration réelle, choisir un identifiant neuf ; les versions seront attribuées par MLflow et ne seront pas nécessairement 3 :

```powershell
.\.venv-mlflow\Scripts\python.exe scripts/run_retraining.py --output reports/retraining/demo_01
.\.venv-mlflow\Scripts\python.exe scripts/demo_lifecycle.py prepare --run demo_01
.\.venv-mlflow\Scripts\python.exe scripts/demo_lifecycle.py candidate --run demo_01
.\.venv-mlflow\Scripts\python.exe scripts/demo_lifecycle.py rollback --run demo_01
.\.venv-mlflow\Scripts\python.exe scripts/demo_lifecycle.py stop --run demo_01
```

Le port de test 8002 doit être libre. L’API principale reste sur 8001. Pendant candidate et rollback, montrer /model sur 8002 et les vingt contrôles par phase. Le script refuse de rejouer hors séquence la réalisation historique terminée. Une candidature refusée peut être servie temporairement dans cet environnement pour un exercice technique explicite, sans promotion métier.

## Déroulé proposé pour la vidéo de trois minutes

| Temps | Écran et message principal |
| --- | --- |
| 0:00 à 0:15 | Sujet, besoin métier, source UCI et limite de laboratoire |
| 0:15 à 0:55 | Commande unique et progression du pipeline, préparation et séparation |
| 0:55 à 1:15 | MLflow, quatre candidats, modèle retenu et seuil |
| 1:15 à 1:35 | Dernière CI validée, 61 tests, puis prédiction API et refus 422 |
| 1:35 à 1:55 | Grafana, métriques et corrélation d’un request_id dans Loki |
| 1:55 à 2:20 | Evidently, 49 variables signalées sur 81 et interprétation |
| 2:20 à 2:45 | Candidat non promu et preuve du retour à la version précédente |
| 2:45 à 3:00 | Limites, reproductibilité, accès au dépôt et conclusion |

Préparer les onglets et fichiers avant l’enregistrement. Si un montage raccourcit les attentes, le signaler visuellement ou oralement. Ne jamais présenter une capture ancienne comme une nouvelle mesure. Ce guide prépare la vidéo ; il ne constitue pas un fichier vidéo enregistré.

## Questions à savoir expliquer

- Pourquoi retirer les ports et dédupliquer avant la séparation ?
- Pourquoi le fichier passe-t-il de 123 117 à 18 265 observations ?
- Pourquoi sélectionner sur validation et préserver le test final ?
- Comment distinguer FPR, précision et proportion de décisions suspectes ?
- Que contient le modèle sauvegardé en plus de la forêt ?
- Comment retrouver la version et le seuil servis par l’API ?
- Que vérifie réellement la CI et que signifie son déploiement de test ?
- Pourquoi une dérive des entrées ne suffit-elle pas à prouver une dégradation ?
- Pourquoi refuser le candidat malgré une légère amélioration simulée ?
- Que restaure le rollback et quelle indisponibilité peut-il provoquer ?

L’extension LLM/RAG/agent est facultative et n’a pas été réalisée. Les parties montrées sont la chaîne de classification et son exploitation MLOps.
