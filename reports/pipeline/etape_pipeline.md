# Étape 10 — De la donnée brute au registre en une commande

Réalisation du 13 décembre 2026, heure de Toronto. Commande exécutée avec succès, sans environnement Python local requis pour cette voie :

```powershell
.\scripts\run_pipeline.ps1 -Run run_02
```

Depuis le dossier du projet, les prérequis sont Docker Desktop démarré, PowerShell et un accès réseau à la source UCI et au registre des dépendances. Docker construit la cible `pipeline` avec Python 3.12 et les dépendances verrouillées dans `requirements-docker-lock.txt`. Les couches de dépendances peuvent être mises en cache ; aucun modèle ni base MLflow existants n'est chargé.

## Enchaînement automatique

```mermaid
flowchart LR
  A[Archive publique UCI] --> B[SHA-256 et audit]
  B --> C[Préparation et séparation]
  C --> D[Quatre entraînements]
  D --> E[Évaluation sur validation]
  E --> F[Sélection du candidat]
  F --> G[Modèle enregistré dans MLflow]
  G --> H[Rechargement et vérification]
```

Le script Python orchestre six étapes, chacune avec statut, date, durée et événement JSON. L'exécution démarre dans un nouveau dossier ; les données, modèles et base MLflow sont absents au départ. L'archive RT-IoT2022 est téléchargée avec les contrôles et tentatives de l'ingestion existante ; l'empreinte du CSV doit correspondre à celle de `configs/pipeline.json`. Une modification de source bloque le pipeline avant l'audit et l'entraînement.

L'audit et la préparation réutilisent les fonctions du projet : retrait des ports et de l'index, exclusion des groupes contradictoires, déduplication et séparation sans groupe commun. Les prétraitements sont ajustés sur train seulement. Deux régressions logistiques (`C=0.1` et `1.0`) et deux forêts (profondeur 12 ou non limitée, 150 arbres) sont réellement entraînées. Chaque seuil maximise le rappel sous un budget de 1 % de fausses alertes en validation. La sélection conserve la politique initiale : rappel, puis AP, FPR et F1.

Un run parent et quatre runs enfants suivent les paramètres, métriques train/validation et sources. Le prétraitement, les 81 variables et le seuil sont sauvegardés avec le modèle. Sa signature emploie les types numériques de l'API. Le modèle retenu est enregistré, puis rechargé depuis le registre : vingt références de train doivent reproduire ses scores et décisions à une tolérance absolue de 1e-12.

## Résultats réels conservés

- Source brute : 123 117 lignes ; 18 265 observations distinctes retenues et 81 variables.
- Train : 10 959 lignes ; validation : 3 653 ; test réservé : 3 653.
- Modèle retenu : `random_forest_None` ; seuil 0,46004213097780233.
- Validation du modèle retenu : rappel 99,208 %, FPR 0,962 %, AP 0,999427 ; dix attaques manquées et 23 fausses alertes.
- Registre isolé : `cyber-iot-detector-pipeline`, version 1, alias `candidate`.
- Run parent : `ae90f544e475480b89bfa7c7fb4e7eea` ; les cinq runs sont terminés.
- Rechargement du registre : vingt scores et décisions conformes.

Preuves : [status.json](run_02/status.json), [results.json](run_02/results.json), [préparation](run_02/preparation.json), [provenance](run_02/provenance.json) et [lancement de l'interface](run_02/launch.json). Le test est réservé par la séparation, mais n'est ni exporté ni évalué ici. Le test final historique reste conservé dans l'expérience initiale ; cette démonstration n'en constitue pas une nouvelle mesure indépendante.

La comparaison aux résultats enregistrés auparavant figure dans [reproducibility.json](run_02/reproducibility.json). Le choix, le seuil et toutes les métriques de validation du modèle retenu sont retrouvés exactement. Les contenus des CSV train/validation sont identiques après normalisation des fins de ligne Windows CRLF/Linux LF. Les deux forêts retrouvent exactement leurs métriques ; les régressions présentent de petites variations numériques entre environnements : seuils différents d'environ 3,31e-5 et 4,80e-6 et AP différente d'environ 5,20e-7 pour `C=0.1`. Ces écarts sont conservés, sans modification des critères. Les empreintes des fichiers de modèle ne sont pas présentées comme identiques entre environnements.

## Isolation et échecs

Artefacts privés à cette réalisation : `output/full-pipeline/run_02/`, avec source brute, partitions train/validation, modèle, base SQLite et artefacts MLflow. Seuls les rapports et captures sont publiés. La base historique `runtime/mlflow.db`, la configuration de service et la release `model-v1` ne sont pas remplacées. L'API principale reste prête avec le modèle version 1, port 8001. L'enregistrement dans ce registre séparé n'est pas une promotion en production.

Un premier essai `run_01` s'est arrêté au contrôle de provenance car le Dockerfile n'était pas présent dans l'image. La copie de cette source a été ajoutée et le second essai a recommencé depuis un dossier vide. Les preuves de l'échec restent conservées avec `success: false`. Aucun résultat n'est écrasé pour masquer un échec.

Le pipeline refuse un identifiant déjà présent et s'arrête sur les erreurs de source, de préparation, d'entraînement ou de rechargement. Un modèle n'est pas enregistré après un entraînement en échec. Un échec du lancement de l'interface est distingué d'un entraînement terminé : les résultats restent conservés et le lanceur renvoie une erreur.

## Consulter et reproduire

Interface de la réalisation conservée : http://127.0.0.1:5056. Elle utilise le conteneur `cyber-iot-pipeline-ui-run-02` et les mêmes chemins internes que l'entraînement. Conserver la base avec son dossier d'artefacts ; ne pas déplacer la base seule en supposant ses URI portables.

Pour une nouvelle réalisation, choisir un identifiant neuf et un port libre, par exemple :

```powershell
.\scripts\run_pipeline.ps1 -Run run_03 -UiPort 5057
```

Dans un clone propre, `-Run run_01` et le port par défaut 5056 conviennent. Pour arrêter ou relancer uniquement l'interface conservée, sans relancer les entraînements :

```powershell
docker stop cyber-iot-pipeline-ui-run-02
docker start cyber-iot-pipeline-ui-run-02
```

L'interface est liée à 127.0.0.1. Le lanceur attend son endpoint de santé avant d'annoncer le succès complet. Le conteneur est laissé disponible pour la consultation.

## Vérifications logicielles

Trois nouveaux tests couvrent une chaîne réelle sur fixture avec deux modèles et un vrai registre MLflow, le refus d'une empreinte modifiée et l'arrêt avant enregistrement après échec d'entraînement. Ils vérifient aussi le rechargement, les runs terminés et le refus d'écraser les preuves. Les processus séparés libèrent proprement les connexions SQLite sous Windows. Coverage.py instrumente ces sous-processus ; leurs mesures sont combinées dans le fichier canonique de couverture.

La CI locale en copie propre réussit : 61 tests sans saut, Ruff, couverture combinée de 92,16 % sous Linux, deux tests Evidently supplémentaires, validation Promtool et déploiement de test du modèle version 1. La barrière de couverture à 80 % et son contrôle négatif à 99 % fonctionnent après combinaison. La CI utilise les fixtures ; le téléchargement réel et les quatre entraînements sur RT-IoT2022 ont été exécutés séparément par la commande ci-dessus.

Captures réelles 26 et 27 : [liste des cinq runs](../captures/26_mlflow_pipeline_complet.jpg) et [sélection et métriques](../captures/27_mlflow_selection_pipeline.jpg). Références : [RT-IoT2022, UCI, CC BY 4.0](https://doi.org/10.24432/C5P338), [MLflow Tracking](https://mlflow.org/docs/latest/ml/tracking/), [Docker](https://docs.docker.com/), [Coverage.py](https://coverage.readthedocs.io/).

## Validation distante après publication

Commit publié `b6ad98e` ; [run GitHub n° 9](https://github.com/oussamabenabdallah89/cyber-iot-mlops/actions/runs/49191128785) réussi sur les trois jobs : qualité, Evidently et déploiement de référence. Les archives téléchargées et vérifiées par SHA-256 confirment 61 tests sans saut, 92,16 % de couverture et deux tests Evidently supplémentaires, puis vingt prédictions HTTP conformes et un refus 422 en déploiement. Le pipeline sur les données UCI reste la réalisation locale run_02 ; il n'est pas répété à chaque push. Les preuves finales `github_*.json` sont conservées localement après le commit qu'elles valident, pour la prochaine synchronisation. Les scripts, la réalisation et les captures sont déjà publiés.
