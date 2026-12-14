# Texte oral pour une présentation de moins de cinq minutes

Auteur : Oussama Ben Abdallah.

Durée cible : 4 min 30, soit 18 secondes par diapositive. Les 490 mots du texte sont répartis sur 15 diapositives, avec une marge de 30 secondes avant la limite de cinq minutes. Cette durée est un objectif de répétition, pas un enregistrement mesuré. Répéter avec un chronomètre et lire seulement le texte oral court ; conserver les détails techniques des notes pour les questions. La vidéo de démonstration demandée par le TP a une durée distincte de trois minutes.

## Diapositive 1 de 0:00 à 0:18

Je présente mon projet individuel de détection de connexions suspectes dans un réseau IoT. Il couvre les données, les modèles et leur exploitation. Les résultats viennent d’un environnement de laboratoire.

## Diapositive 2 de 0:18 à 0:36

Le besoin est de repérer les attaques tout en limitant les fausses alertes. J’ai fixé un budget expérimental de un pour cent sur validation. Le service rend chaque décision accessible et traçable.

## Diapositive 3 de 0:36 à 0:54

J’utilise RT-IoT2022, un jeu public UCI sous licence Creative Commons. Le fichier contient 123 117 lignes. Les données sont historiques : elles ne représentent pas une capture récente d’un réseau réel.

## Diapositive 4 de 0:54 à 1:12

Une commande télécharge la source, prépare les données, entraîne quatre configurations et enregistre le modèle dans MLflow. Docker assure l’environnement d’exécution. L’API, les métriques et les journaux complètent cette chaîne.

## Diapositive 5 de 1:12 à 1:30

Je retire l’index et les ports, mets en quarantaine les contradictions et supprime les répétitions. Il reste 18 265 observations et 81 variables. La séparation précède l’ajustement des transformations sur train.

## Diapositive 6 de 1:30 à 1:48

Je compare une régression logistique et une forêt aléatoire, avec deux configurations chacune. Le seuil maximise le rappel sous la contrainte de fausses alertes. Le choix se fait uniquement sur validation.

## Diapositive 7 de 1:48 à 2:06

La forêt sans profondeur limitée est retenue. Sur validation, son rappel atteint 99,208 pour cent, avec 0,962 pour cent de fausses alertes. Ces résultats justifient le choix initial dans notre contexte expérimental.

## Diapositive 8 de 2:06 à 2:24

Le test final historique contient 3 653 observations. Le modèle détecte 1 258 attaques, en manque quatre et produit 23 fausses alertes. Ce test n’a pas été réutilisé pour améliorer les réglages.

## Diapositive 9 de 2:24 à 2:42

MLflow conserve les paramètres, métriques et modèles. Le registre historique et celui du pipeline complet sont séparés. Le service principal charge une version précise, ce qui permet d’identifier et de restaurer le modèle servi.

## Diapositive 10 de 2:42 à 3:00

GitHub Actions exécute la qualité, les tests Evidently et un déploiement de test. La suite compte 61 tests applicatifs et deux tests Evidently. La couverture mesurée est de 92,16 pour cent.

## Diapositive 11 de 3:00 à 3:18

L’API FastAPI, dans Docker, contrôle les 81 variables et expose la version du modèle. Une requête valide reçoit une prédiction. Une entrée incorrecte reçoit une erreur 422. Chaque requête possède un identifiant traçable.

## Diapositive 12 de 3:18 à 3:36

Prometheus collecte les métriques et Grafana les affiche. Alloy transmet les journaux à Loki. L’identifiant de requête relie prédiction et événement HTTP. Les compteurs montrés proviennent d’un rejeu contrôlé, sans mesurer une précision.

## Diapositive 13 de 3:36 à 3:54

Evidently compare train aux lots de contrôle, de validation et de simulation. Le scénario simulé à 90 pour cent UDP signale 49 variables sur 81. Une dérive des entrées ne prouve pas une dérive de concept.

## Diapositive 14 de 3:54 à 4:12

Le candidat réentraîné dépasse encore le budget de fausses alertes sur la simulation : il n’est pas promu. Une API isolée a vérifié le passage version un, version trois, puis retour à un, avec 60 prédictions contrôlées.

## Diapositive 15 de 4:12 à 4:30

La solution démontre une chaîne reproductible, testée et observable. Les limites concernent les données de laboratoire, la séparation non temporelle et les familles rares. La suite serait une validation sur des appareils récents, avec des données étiquetées.
