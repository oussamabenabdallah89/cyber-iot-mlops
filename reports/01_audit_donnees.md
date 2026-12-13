# Première vérification des données

Audit réalisé le 13 décembre 2026 sur l'archive officielle UCI RT-IoT2022. Résultats détaillés : `data_audit.json`. Commande : `python scripts/data_pipeline.py`.

## Résultats mesurés

| Contrôle | Résultat |
| --- | --- |
| Observations | 123 117 |
| Colonnes | 85 : un index, 83 variables et la cible |
| Étiquettes originales | 12 : trois comportements normaux et neuf familles d'attaque |
| Connexions normales | 12 507 |
| Connexions d'attaque | 110 610 |
| Valeurs manquantes selon le contrôle du script | 0 |
| Valeurs numériques infinies détectées | 0 |
| Doublons supplémentaires après exclusion de l'index | 5 195 |
| Groupes de variables identiques avec des étiquettes originales différentes | 6 |

Empreinte SHA-256 du CSV : `956956c09c1764584fa08acd0f6876475626bcedcd6a6b1f8c492c2e9a2089ea`.

## Conséquences pour notre projet

Les attaques représentent près de 90 % du jeu brut. Un modèle qui répond toujours « attaque » obtiendrait donc une accuracy élevée tout en signalant toutes les connexions normales. L'accuracy seule ne sera pas un critère de sélection suffisant. Nous suivrons notamment la PR-AUC, le rappel des attaques, la précision des alertes et le taux de fausses alertes sur les connexions normales, avec comparaison à une référence triviale.

L'index sans nom et `Attack_type` seront exclus des entrées du modèle. `Attack_type` servira uniquement à construire la cible binaire et à analyser les résultats par famille. Le mapping des classes normales observées est : `MQTT_Publish`, `Thing_Speak`, `Wipro_bulb`. Une étiquette inconnue provoque une erreur.

Les doublons seront traités avant de construire les partitions : des entrées identiques ne devront pas apparaître des deux côtés d'une évaluation. Les six groupes présentant des étiquettes originales différentes devront être examinés pour déterminer s'il s'agit également de contradictions entre normal et attaque, ou seulement entre familles d'attaque.

Le CSV ne contient pas de date/heure explicite. Nous ne pouvons donc pas présenter son ordre de lignes comme une chronologie vérifiée. La stratégie de séparation devra être justifiée et ses limites documentées. Un découpage aléatoire, même sans doublons, ne démontrera pas à lui seul une généralisation à de nouveaux appareils ou à de nouvelles campagnes d'attaque.

Le rejeu de données sera présenté comme une simulation de production. L'analyse des flux utilise des statistiques calculées sur les échanges ; elle ne démontre pas une détection avant la fin d'une connexion.

## Provenance et licence

Source : [UCI RT-IoT2022](https://archive.ics.uci.edu/dataset/942/rt-iot2022), licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

S., B. & Nagapadma, R. (2023). RT-IoT2022 [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C5P338.

Le fichier téléchargé est prioritaire pour les volumes réellement utilisés : certains comptes et noms affichés sur la fiche UCI diffèrent de son contenu. Les données sont expérimentales, avec des objets réels et des scénarios d'attaque simulés. Leur utilisation pour ce projet ne permet pas de revendiquer une validation opérationnelle sur un réseau d'entreprise.

## Environnement vérifié

Python 3.12.3 est disponible. Le programme Docker est installé mais le moteur Docker n'était pas joignable lors de la vérification. MLflow n'est pas installé dans l'environnement Python courant. Aucun de ces deux éléments n'est nécessaire pour exécuter cette première étape, qui utilise la bibliothèque standard.

## Prochaine étape

Préparer une séparation reproductible sans doublons communs, examiner les conflits d'étiquettes, puis entraîner les deux premiers modèles dans un environnement Python isolé. La suite du TP reste à construire ; cet audit n'est pas une preuve de fonctionnement de la chaîne MLOps complète.
