# Journal explicatif du projet

## Étape 1 - Accès aux données et audit

**Ce qui a été fait.** Téléchargement de RT-IoT2022, conservation du brut et de son empreinte, contrôle des colonnes, des classes, des valeurs manquantes et des doublons. Six tests locaux vérifiaient ce premier composant.

**Pourquoi.** Une source publique doit être réellement accessible, documentée et contrôlée avant de développer le modèle.

**Résultat.** 123 117 lignes, 83 variables originales et plusieurs problèmes de répétition à traiter.

**Suite de cette étape.** Préparer une représentation exploitable et séparer les données sans entrées identiques communes.

## Étape 2 - Préparation et comparaison des modèles

**Ce qui a été fait.** Retrait des deux ports réseau et de l'index, mise en quarantaine de 503 lignes contradictoires, déduplication, séparation 60/20/20 et comparaison de quatre configurations appartenant à deux familles. Les traitements statistiques et poids de classes sont ajustés sur train. Les seuils et le candidat sont choisis sur validation.

**Pourquoi.** Éviter que des doublons gonflent les scores et étudier le compromis entre attaques détectées et fausses alertes.

**Résultat.** 18 265 connexions distinctes conservées. La Random Forest sélectionnée détecte 1 258 attaques sur 1 262 dans le test final, avec 23 fausses alertes sur 2 391 connexions normales. Douze tests réussissaient à ce stade. Ces résultats restent limités au découpage expérimental retenu.

**Suite de cette étape.** Centraliser la traçabilité dans MLflow et enregistrer une version exploitable du modèle.

## Étape 3 - MLflow et preuves pour le rapport

**Ce qui a été fait.** Création d'un environnement MLflow séparé, import explicite des quatre configurations historiques et enregistrement de la version 1 du détecteur, avec prétraitement et seuil inclus. Les scores et décisions rechargés ont été comparés à une référence de l'environnement initial sur 20 exemples de train.

**Pourquoi.** Rendre les résultats consultables, identifier le modèle chargé par la future API et conserver la provenance de chaque expérience.

**Résultat.** Quatre runs terminés, une version de modèle, alias candidate, 15 tests réussis et cinq visuels prêts pour le rapport : trois captures MLflow et deux figures calculées. Un second import n'a créé aucun doublon. Voir [le bilan MLflow](mlflow/etape_mlflow.md) et [l'index des visuels](captures/README.md).

**Prochaine étape.** Créer l'API FastAPI, charger la version enregistrée, valider les entrées et tester les prédictions et les erreurs. Continuer à sauvegarder des captures réelles avec leurs légendes.

## Étape 4 - API de prédiction

**Ce qui a été fait.** Création de l'API FastAPI, chargement de la version 1 depuis le registre avec contrôle de son empreinte, validation stricte des 81 variables et réponses identifiant le modèle. Les endpoints health, ready et model permettent de distinguer un processus vivant d'un modèle prêt. Les événements sont écrits en JSON avec un identifiant de requête.

**Pourquoi.** Transformer le modèle en service utilisable et testable, tout en préservant son seuil, sa version et la traçabilité des erreurs.

**Résultat.** 27 tests réussis et contrôle d'intégration sur 20 exemples de référence avec le vrai modèle MLflow. Quatre captures de l'API ont été ajoutées : documentation, prédiction 200, rejet 422 et version du modèle. Le corpus du rapport compte maintenant sept captures réelles et deux figures. Voir [le bilan API](api/etape_api.md).

**Prochaine étape.** Conteneuriser le service avec Docker, vérifier son lancement reproductible et préparer l'automatisation des tests et du déploiement en CI/CD.

## Étape 5 - Docker validé

**Ce qui a été fait.** Construction de l'image et lancement par Compose après redémarrage de l'ordinateur. Le modèle version 1 est exporté avec ses empreintes et ses chemins portables. La base Python est verrouillée par digest. Le conteneur utilise le port local 8001, un utilisateur non root, un système de fichiers en lecture seule, un contrôle de disponibilité et un volume persistant de logs.

**Pourquoi.** Exécuter le service sous Linux avec le même modèle, son prétraitement et son seuil, sans dépendre du registre local pendant les prédictions.

**Résultat vérifié.** Conteneur healthy ; 32 tests réussis sous Linux ; dépendances cohérentes selon pip check. Les 20 références issues de train sont reproduites via HTTP et une requête invalide reçoit 422. Aucun nouvel entraînement ni nouvelle évaluation du test final. Une première exécution de la cible test a révélé un script d'ingestion absent de cette cible ; son ajout a permis aux 32 tests de passer. Trois captures réelles ajoutées : Docker Desktop, prédiction et provenance du modèle. Total : dix captures et deux figures. Voir [le bilan Docker](docker/etape_docker.md).

**Prochaine étape.** Mesurer la couverture et préparer la CI/CD. Il faudra prévoir une source d'artefacts versionnée pour construire l'image depuis un dépôt propre, car le modèle exporté reste local et exclu de Git.

## Étape 6 - Couverture et CI/CD

**Ce qui a été fait.** Ajout de Coverage.py et Ruff, d'une barrière de couverture de 80 % et de tests d'intégration sur fixtures isolées. La cible Docker test se construit sans modèle local. Une archive du modèle avec manifeste et empreinte permet de préparer le déploiement depuis un dépôt propre. Le workflow GitHub Actions prévoit les contrôles sur push/PR et un déploiement de test sur main après succès.

**Pourquoi.** Détecter les régressions automatiquement et vérifier que la solution ne dépend pas implicitement des fichiers de cet ordinateur.

**Résultat local.** 40 tests réussis sous Linux, zéro test ignoré, Ruff réussi ; couverture combinée lignes et branches de 89,22 % sur le paquet applicatif et l'ingestion. Le seuil a aussi été vérifié avec un contrôle négatif. Une copie propre reconstruit et lance le service sur 8002, reproduit les 20 références HTTP et refuse une entrée invalide. L'environnement de test est ensuite arrêté. Les données et résultats métier initiaux sont conservés.

**Publication.** L'étudiante a choisi un dépôt public sur son compte. Le dépôt cyber-iot-mlops est créé ; le code et la release model-v1 sont publiés. Une exécution distante réussie confirme les 40 tests, la couverture et le déploiement avec le vrai modèle. Voir [le bilan CI et ses limites](ci/etape_ci.md).

**Suite.** Vérifier le nouveau push sur main après mise à jour de l'action d'archivage, puis passer à l'observabilité : métriques, Prometheus, Grafana et logs centralisés.

**Validation finale de l’étape 6.** Le push e86fe83 sur main déclenche le run GitHub n° 5 ; qualité et déploiement de test réussissent. Capture 14 et preuve structurée enregistrées. Prochaine étape : observabilité.

## Étape 7 - Observabilité locale

**Ce qui a été fait.** Instrumentation Prometheus de FastAPI, registre de métriques propre à chaque application et labels bornés. Déploiement des quatre services Prometheus, Grafana, Loki et Alloy, avec configuration versionnée et images verrouillées par digest. Les métriques et les journaux disposent d'un stockage persistant ; le tableau de bord comporte 16 panneaux et un filtre d'identifiant de requête.

**Pourquoi.** Observer la disponibilité, les erreurs, la latence, les ressources du processus et les décisions du modèle, puis retrouver une requête dans les logs centralisés.

**Résultat.** 45 tests réussis sous Linux, zéro saut, Ruff réussi et 89,96 % de couverture combinée. Un rejeu de 120 prédictions sur les 20 références de train produit 84 décisions normales et 36 suspectes ; six requêtes invalides sont refusées en 422. Les compteurs et les 14 requêtes PromQL des panneaux sont vérifiés. Loki retrouve deux événements d'une même requête. Promtool valide les quatre règles et le délai d'alerte d'indisponibilité sur séries de test, sans interrompre l'API réelle. Quatre captures réelles sont ajoutées ; total : 18 captures et deux figures.

**Interprétation.** Les 30 % de décisions suspectes de la démonstration ne sont ni une précision ni une fréquence réelle d'attaques. Les vraies étiquettes récentes manquent. Les seuils d'alerte sont des choix expérimentaux et aucune notification externe n'est envoyée. Voir [le bilan et les commandes](monitoring/etape_monitoring.md).

**Suite.** Publier la configuration et les preuves, vérifier la CI actualisée, puis passer à la simulation et à la détection de dérive.

**Validation finale de l’étape 7.** Publication au commit e966d7a ; run GitHub n° 6 réussi, y compris validation Prometheus et déploiement de test. Les services locaux répondent après reprise et les preuves finales sont enregistrées. Prochaine étape : dérive des données.

## Étape 8 - Dérive avec Evidently

**Ce qui a été fait.** Environnement Evidently 0.7.23 isolé, politique de distances fixée avant calcul, trois rapports HTML/JSON et contrôle indépendant de toutes les distances avec SciPy. La simulation rééchantillonne des lignes entières de validation à 90 % UDP. Les empreintes train/validation sont vérifiées et le test final n'est pas utilisé. Deux tests réels d'intégration Evidently disposent de leur propre image et job CI ; sept tests de dérive portent le total applicatif à 52.

**Pourquoi.** Démontrer qu'un changement de composition des entrées peut être repéré et tracé, avant de décider d'un éventuel réentraînement.

**Résultat.** Contrôle identique : zéro variable signalée sur 81. Validation historique : zéro sur 81. Simulation : 49 sur 81, soit 60,49 %, avec déclenchement d'une alerte au seuil global de 10 %. La simulation comporte 1 973 répétitions de groupes au-delà de leur première occurrence. Les seuils n'ont pas été réajustés pour obtenir ces résultats. Deux captures réelles sont enregistrées ; total : vingt captures et deux figures.

**Interprétation.** Il s'agit d'une dérive des entrées sur un scénario historique simulé. Aucune baisse de performance ni dérive de concept n'est démontrée, aucun modèle n'est remplacé automatiquement. La réaction proposée commence par la qualité et la provenance du lot puis l'obtention d'étiquettes. Voir [le bilan détaillé](drift/etape_drift.md).

**Suite.** Vérifier la CI actualisée, puis réaliser réentraînement traçable, évaluation du candidat et rollback.

**Validation locale de l'étape 8.** Copie propre sous Linux : 52 tests, zéro saut, Ruff et 90,83 % de couverture combinée ; deux tests Evidently supplémentaires réussis. Promtool et déploiement de test avec 20 références conformes réussis. L'environnement éphémère est supprimé ; les services de démonstration restent disponibles.

**Validation finale de l'étape 8.** Commit publié 8ef009a ; run GitHub n° 7 réussi sur les trois jobs. Preuves structurées et artefacts vérifiés conservés dans le dossier drift. Le modèle local version 1 répond prêt. Prochaine étape : réentraînement et rollback.

## Étape 9 - Réentraînement et rollback

**Ce qui a été fait.** Politique fixée avant entraînement, train pondéré UDP, suivi MLflow pendant les nouveaux entraînements, comparaison avec la version 1 et enregistrement d'un candidat. Six tests supplémentaires vérifient pondération, signature de service et critères. Deux images Docker distinctes sont construites pour une API de test isolée.

**Résultats.** Le candidat final version 3 réduit les fausses alertes simulées de 44 à 41, mais son FPR de 2,043 % dépasse le budget de 1 %. Il n'est pas promu. La version de référence dépasse elle aussi le budget dans cette simulation. La validation déjà utilisée et ses répétitions ne sont pas des tests indépendants ; le test final reste à l'écart.

**Incident et réaction.** La première version 2 chargeait un contrat MLflow entier incompatible avec les floats de l'API. Le contrôle HTTP a détecté l'erreur et restauré automatiquement la version 1. La signature est corrigée et testée ; le second entraînement conserve la politique et toutes les métriques comparatives. Les preuves de l'échec restent présentes.

**Rollback démontré.** Version 1 → version 3 → version 1 sur le port 8002, avec vingt prédictions et un refus 422 par phase. Au retour, les scores, décisions et métadonnées sont identiques à l'état initial. Les projets de test sont arrêtés après cinq nouvelles captures. Total : 25 captures et deux figures. La pile principale sur 8001 reste prête avec la version 1.

**Validation locale.** Copie propre Linux : 58 tests applicatifs sans saut, Ruff, 91,30 % de couverture combinée, deux tests Evidently séparés, Promtool et déploiement de test avec le vrai modèle réussis. Voir [le bilan et les commandes](retraining/etape_retraining.md).

**Suite.** Valider la publication et la CI distante, puis assembler le pipeline global depuis la donnée brute jusqu'au modèle enregistré et finaliser les livrables.

**Validation finale de l'étape 9.** Commit publié aa93f4f ; run GitHub n° 8 réussi sur les trois jobs, avec 58 tests, 91,30 % de couverture et deux tests Evidently séparés. Les artefacts sont téléchargés, leurs empreintes vérifiées et les preuves conservées localement pour la prochaine synchronisation. La démonstration de rollback locale est distincte du déploiement de référence de la CI.

## Étape 10 - Pipeline global en une commande

**Ce qui a été fait.** Lanceur PowerShell Docker sans Python local requis, source UCI téléchargée et contrôlée, audit/préparation/séparation, quatre modèles entraînés avec suivi MLflow, sélection sur validation et vérification du modèle rechargé depuis un registre isolé. Les dossiers existants sont protégés et chaque étape conserve son statut et ses événements.

**Résultat réel.** Réalisation run_02 réussie à partir d'un dossier neuf : 123 117 lignes brutes, 18 265 observations distinctes, 81 variables, sélection random_forest_None, seuil 0,46004213097780233, registre cyber-iot-detector-pipeline version 1. Les vingt références de train sont conformes après rechargement. Le test final n'est pas réévalué et le service principal reste sur sa version 1. Les cinq runs sont consultables sur 5056.

**Traçabilité.** Un premier essai arrêté à l'initialisation du suivi reste conservé ; le Dockerfile manquant dans l'image est ajouté. Les CSV reproduisent les données après normalisation des fins de ligne. La forêt retrouve ses métriques de validation ; de faibles écarts numériques des régressions entre Windows et Linux sont consignés sans réajustement. Voir [le bilan](pipeline/etape_pipeline.md).

**Vérification.** Trois nouveaux tests sur fixtures couvrent registre réel, échec et protection des résultats. Mesures des sous-processus combinées avec Coverage.py. CI locale propre : 61 tests sans saut, Ruff, 92,16 % de couverture Linux, deux tests Evidently, Promtool, contrôle négatif à 99 % et déploiement de test réussis. Deux captures ajoutées : total 27 captures et deux figures.

**Suite.** Valider la publication et la CI distante, puis préparer le rapport final, le PowerPoint et la vidéo.

**Validation finale de l'étape 10.** Commit publié b6ad98e ; run GitHub n° 9 réussi sur les trois jobs. Les artefacts vérifiés confirment 61 tests applicatifs sans saut, 92,16 % de couverture et deux tests Evidently, ainsi que le déploiement de référence. Les preuves finales sont conservées localement après le commit validé, pour la prochaine synchronisation. Prochaine étape : livrables finaux.

## Étape 11 Rapport présentation et guide de démonstration

**Réalisation.** Rapport Word/PDF de 24 pages au nom d'Oussama Ben Abdallah ; présentation de 15 diapositives ; guide fonctionnel et scénario vidéo de trois minutes ; tableau de correspondance des exigences. Les visuels proviennent des résultats conservés et des applications réelles. La capture 28 montre le run GitHub n° 9 réussi.

**Vérification.** Inspection visuelle des 24 pages et 15 diapositives ; sommaire Word actualisé, audit d'accessibilité sans constat, graphiques comparés aux JSON de référence. Les 28 captures et deux figures ont un manifeste d'empreintes actualisé. Aucun nouveau réglage de modèle ni réemploi du test final.

**Suite.** Exporter la présentation en .pptx depuis le lecteur, relire et répéter la démonstration, puis enregistrer la vidéo de trois minutes avec la narration de l'auteur. Les guides ne constituent pas une vidéo déjà réalisée.

## Correction de la mise en page et de la durée orale

Rapport corrigé : 16 pages, contenu préservé, 21 sauts de page et 33 paragraphes vides supprimés, figures proportionnées, sommaire actualisé. Toutes les pages sont inspectées et l'audit d'accessibilité ne signale aucun constat. Présentation : quinze diapositives, repères de 18 secondes, texte oral de 490 mots, cible de 4 min 30 à vérifier en répétition. Code source confirmé dans le dépôt GitHub public. Aucun nouveau calcul de performance du modèle.
