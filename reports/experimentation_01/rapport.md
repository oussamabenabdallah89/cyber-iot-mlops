# Préparation et premières expériences

## Préparation mesurée

123,117 lignes brutes ; 81 variables conservées. Les deux ports réseau, l'index et la cible originale sont exclus des entrées.

503 lignes appartenant à 7 groupes contradictoires normal/attaque sont mises en quarantaine. Puis 104,349 répétitions sont retirées. Il reste 18,265 connexions distinctes pour cette représentation.

La déduplication change la distribution des classes. Ces résultats concernent les connexions distinctes retenues, pas la fréquence opérationnelle des attaques.

| Partition | Lignes | Normal | Attaque |
| --- | ---: | ---: | ---: |
| train | 10959 | 7171 | 3788 |
| validation | 3653 | 2390 | 1263 |
| test | 3653 | 2391 | 1262 |

Séparation 60/20/20, stratifiée sur la cible binaire, graine 42, zéro groupe identique commun aux partitions. Les traitements statistiques sont ajustés sur train uniquement. Les valeurs atypiques sont conservées ; log1p et standardisation sont utilisés pour la régression logistique. Les catégories inconnues sont prises en charge par l'encodeur.

## Comparaison sur validation

Le seuil de chaque candidat maximise le rappel avec au plus 1 % de fausses alertes sur validation. Ce seuil n'est pas une garantie de FPR en production. Deux valeurs de C et deux profondeurs de forêt sont comparées ; il s'agit d'une recherche initiale limitée.

| Candidat | AP train | AP validation | Rappel validation | FPR validation | F1 validation |
| --- | ---: | ---: | ---: | ---: | ---: |
| logistic_regression_0.1 | 0.97295 | 0.97382 | 92.162% | 0.962% | 0.95020 |
| logistic_regression_1.0 | 0.98350 | 0.98348 | 92.795% | 0.962% | 0.95362 |
| random_forest_12 | 0.99997 | 0.99940 | 98.892% | 0.921% | 0.98579 |
| random_forest_None | 0.99999 | 0.99943 | 99.208% | 0.962% | 0.98700 |

AP désigne l'Average Precision (résumé de la courbe précision-rappel), et non une aire trapézoïdale. Les poids de classes sont calculés à partir de train.

## Test final du candidat retenu : random_forest_None

Le candidat et son seuil sont sélectionnés avant l'évaluation du test. Le test n'est évalué que pour ce candidat et la référence triviale ; il ne sert pas à les régler.

| Modèle | AP | Précision | Rappel | F1 | FPR |
| --- | ---: | ---: | ---: | ---: | ---: |
| random_forest_None | 0.99925 | 98.205% | 99.683% | 0.98938 | 0.962% |
| Classe majoritaire systématique | 0.34547 | 0.000% | 0.000% | 0.00000 | 0.000% |

Matrice de confusion : 2368 normaux correctement reconnus, 23 fausses alertes, 4 attaques manquées et 1258 attaques détectées.

## Erreurs par famille dans le test

| Famille | Exemples | Erreurs |
| --- | ---: | ---: |
| ARP_poisioning | 1065 | 4 |
| DDOS_Slowloris | 101 | 0 |
| DOS_SYN_Hping | 11 | 0 |
| MQTT_Publish | 818 | 2 |
| Metasploit_Brute_Force_SSH | 7 | 0 |
| NMAP_OS_DETECTION | 14 | 0 |
| NMAP_TCP_scan | 8 | 0 |
| NMAP_UDP_SCAN | 44 | 0 |
| NMAP_XMAS_TREE_SCAN | 12 | 0 |
| Thing_Speak | 1528 | 21 |
| Wipro_bulb | 45 | 0 |

Les effectifs rares ne permettent pas des conclusions solides par famille. Les groupes ayant plusieurs familles d'attaque mais une même cible binaire sont signalés par MULTIPLE_ATTACK_FAMILIES.

## Reproductibilité et limites

Modèle et prétraitements sauvegardés ensemble : `models\experimentation_01.joblib`. Le rechargement reproduit exactement les scores contrôlés sur vingt exemples du test. Les empreintes du CSV, des partitions et du modèle, la graine et les versions des bibliothèques sont enregistrées dans les fichiers JSON associés.

Les mesures proviennent d'un laboratoire. Les ports ont été retirés pour limiter les raccourcis propres au scénario ; d'autres caractéristiques peuvent encore identifier l'appareil ou la capture. Aucun horodatage ou identifiant de session vérifié ne permet une séparation temporelle ou par capture. Les quasi-doublons et la dépendance entre flux restent des limites. Un bon score sur ce découpage ne démontre pas une généralisation à de nouveaux appareils, à des attaques inconnues ou à un réseau réel.

La contrainte de 1 % est un objectif expérimental de ce projet, à discuter selon le coût métier des alertes. Elle n'est pas une exigence chiffrée de l'enseignant.

## Références

- [RT-IoT2022, UCI, CC BY 4.0](https://archive.ics.uci.edu/dataset/942/rt-iot2022)
- [Scikit-learn : prévention des fuites et pipelines](https://scikit-learn.org/stable/common_pitfalls.html)
- [Scikit-learn : Average Precision](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.average_precision_score.html)

MLflow, API, conteneurisation, CI/CD, monitoring et simulation de dérive restent à réaliser.
