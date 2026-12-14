# Contrôle des livrables du projet intégrateur

Auteur : Oussama Ben Abdallah. Réalisation de référence : 13 décembre 2026.

## Livrable 1 Présentation

Présentation sauvegardée dans l’espace associé à cette conversation, intitulée « Cyber IoT MLOps — Projet intégrateur — Oussama Ben Abdallah ». Elle contient quinze diapositives avec tableaux, graphiques et diagrammes éditables, ainsi que des captures réelles. Les références et explications détaillées sont dans les notes du présentateur. Télécharger son export PowerPoint `.pptx` depuis le lecteur avant la remise à l’enseignant.

| Contenu demandé | Diapositive |
| --- | --- |
| Domaine, contexte, problématique, besoin et objectifs | 1 et 2 |
| Sources et caractéristiques | 3 |
| Architecture et flux | 4 |
| Extraction, préparation et qualité | 4 et 5 |
| Modèles et démarche expérimentale | 6 |
| Comparaison et modèle retenu | 7 et 8 |
| MLflow et versionnage | 9 |
| Tests et CI CD | 10 |
| Déploiement et API | 11 |
| Monitoring, observabilité et logs | 12 |
| Dérive et résultats | 13 |
| Réentraînement et rollback | 14 |
| Démonstration, limites et perspectives | 15 |

## Livrable 2 Rapport technique

Le dossier contient un rapport Word modifiable et son PDF de consultation. Les 16 pages comportent page de garde, sommaire, 22 chapitres, figures, tableaux, captures, références et instructions d’exécution. Les chapitres couvrent la structure recommandée du TP, dont analyse exploratoire, choix techniques, erreurs, limites, installation et exploitation.

Les chiffres de validation, du test historique, de rejeu, de simulation et de vérification HTTP sont distingués. Le rapport ne revendique pas de supériorité en production du candidat refusé et décrit l’incident de signature conservé avec son retour automatique.

## Livrable 3 Code source

Dépôt public : https://github.com/oussamabenabdallah89/cyber-iot-mlops. Commit logiciel validé pour les résultats actuels : b6ad98e. Dernière preuve logicielle : run GitHub n° 9, réussi sur les trois jobs, 61 tests applicatifs et deux tests Evidently séparés, couverture Linux 92,16 %.

La structure du TP est indicative et autorise l’adaptation. La réalisation utilise un paquet `src/cyber_iot` et des scripts d’entrée séparés. L’absence de notebooks ou de dossiers portant exactement les noms de l’exemple ne retire pas les fonctions réalisées.

| Fonction demandée | Emplacement réel |
| --- | --- |
| Extraction et audit | scripts/data_pipeline.py |
| Préparation, variables, séparation, entraînement, évaluation | src/cyber_iot/training.py |
| Pipeline global | src/cyber_iot/full_pipeline.py ; scripts/run_pipeline.ps1 |
| Tracking et modèle MLflow | scripts/register_experiment.py ; src/cyber_iot/tracking_model.py |
| Réentraînement | scripts/run_retraining.py ; src/cyber_iot/lifecycle.py |
| API et validation | src/cyber_iot/api.py |
| Transport et intégrité des modèles | src/cyber_iot/artifacts.py ; deployment.py |
| Déploiement et rollback | Dockerfile ; docker-compose.yml ; scripts/demo_lifecycle.py |
| Monitoring et logs | src/cyber_iot/monitoring.py ; monitoring/ ; compose.monitoring.yml |
| Dérive | src/cyber_iot/drift.py ; scripts/run_drift.py |
| Tests | tests/ ; scripts/run_checks.py |
| CI CD | .github/workflows/ci.yml |
| Configurations et dépendances | configs/ ; requirements*.txt ; .env.example |
| Résultats et captures | reports/ |
| Installation et exécution | README.md et bilans d’étape |

Les environnements Python, données brutes, partitions, modèles binaires, bases MLflow, journaux runtime et secrets sont exclus de Git. La release model-v1 fournit séparément le modèle de référence et son empreinte. Les sources publiques et licences sont documentées. La fonction facultative llm_agents n’a pas été ajoutée.

## Livrable 4 Démonstration fonctionnelle

Le guide `Guide_demonstration.md` fournit les adresses, commandes, résultats attendus, nouvelles entrées, tests et scénario vidéo de trois minutes. Les composants ont été exécutés et leurs preuves sont conservées dans reports/. La démonstration doit être répétée sur l’ordinateur de présentation avant la séance.

La vidéo de trois minutes doit encore être enregistrée avec la narration et la maîtrise du projet par l’auteur. Le guide n’est pas présenté comme une vidéo déjà réalisée. Vérifier l’accès de l’enseignant au dépôt et déposer l’export `.pptx`, le rapport Word/PDF et la vidéo selon les modalités de remise.

## Corrections de mise en page et durée orale

Le rapport corrigé compte 16 pages et conserve les 22 chapitres, les douze figures et tous les tableaux. Les sauts de page entre chapitres et les paragraphes vides inutiles sont supprimés. Le sommaire est actualisé. Chaque page finale est inspectée après export Word.

La présentation conserve les quinze diapositives demandées par le TP. Le texte oral de 490 mots et les repères visibles visent 4 min 30, avec 30 secondes de marge. La durée réelle dépend du débit et doit être vérifiée en répétition.
