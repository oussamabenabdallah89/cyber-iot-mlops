# Étape 8 — Détection de dérive avec Evidently

Réalisation du 13 décembre 2026, heure de Toronto. Les horodatages des preuves sont en UTC. Cette étape démontre une détection par lots sur le jeu public RT-IoT2022 ; elle n'observe pas un réseau en direct.

## Ce qui a été réalisé

Evidently 0.7.23 est installé dans un environnement Python distinct de celui de l'API. Les dépendances sont verrouillées dans `requirements-drift-lock.txt` et un conteneur Linux séparé vérifie son intégration. Le service et son modèle version 1 restent disponibles pendant l'analyse.

Les 10 959 lignes de train servent de référence. Les 3 653 lignes de validation constituent un lot historique de comparaison, avec zéro groupe commun à la référence. Les empreintes des deux CSV sont contrôlées avant utilisation. Les 81 entrées du modèle sont analysées ; cible, famille d'attaque, identifiants et ports exclus du modèle ne participent pas aux distances. Le test final n'est pas lu ni réévalué par cette analyse.

Trois rapports HTML et JSON Evidently sont produits : référence comparée à elle-même, validation historique et scénario simulé. Les 81 distances de chaque rapport, leur nombre de variables signalées et leur proportion sont vérifiés par un calcul indépendant avec SciPy. Les exports JSON refusent les valeurs non finies. Des événements JSON structurés et une alerte de lot sont conservés ; aucune notification externe n'est configurée.

## Politique et scénario

La politique `drift-policy-01` a été fixée avant le calcul dans `configs/drift.json`. Son empreinte est conservée dans `run_01/summary.json`. Elle n'a pas été ajustée après observation des résultats.

- Numérique : distance de Wasserstein divisée par l'écart-type de la référence (ddof=0), avec un plancher de 0,001 au dénominateur.
- Catégories : distance de Jensen–Shannon entre fréquences, avec logarithme naturel et catégories alignées.
- Une variable est signalée si sa distance est au moins 0,1. Ce sont des distances, pas des p-values.
- Alerte globale si au moins 10 % des 81 variables sont signalées, soit au moins neuf variables.

Ces seuils sont des choix expérimentaux du projet, à calibrer pour un usage réel. L'absence d'alerte ne prouve pas l'identité des distributions. Les méthodes sont univariées et peuvent manquer un changement des dépendances entre variables.

Le scénario rééchantillonne avec remise des **lignes entières** de validation, avec une graine de 42, pour obtenir environ 90 % de flux UDP. Cela conserve les mesures cohérentes d'une même ligne tout en changeant les fréquences. Aucun poids d'échantillonnage ne dépend de l'étiquette. Le lot simulé contient 1 973 répétitions de groupes au-delà de leur première occurrence ; il n'apporte donc pas 3 653 observations indépendantes nouvelles. Il ne représente ni une période récente ni une nouvelle collecte.

| Lot | Lignes comparées | UDP | Variables signalées | Alerte globale |
| --- | ---: | ---: | ---: | --- |
| Contrôle identique | 10 959 | 4 483 (40,91 %) | 0 / 81 | Non |
| Validation historique | 3 653 | 1 578 (43,20 %) | 0 / 81 | Non |
| Simulation | 3 653 | 3 288 (90,01 %) | 49 / 81 (60,49 %) | Oui |

Source des chiffres : [summary.json](run_01/summary.json). La distance du protocole est de 0,3794 ; celle du service est de 0,3699. Le changement touche aussi des mesures réseau corrélées à la composition du trafic. Le contrôle identique valide le cas stable, la validation donne un point de comparaison historique, et la simulation démontre le déclenchement de l'alerte.

## Réaction à l'alerte et limites

L'alerte indique un changement de distribution des entrées. Elle ne démontre pas une dérive de concept ni une dégradation de précision, rappel ou taux de fausses alertes. Aucun entraînement ni remplacement automatique du modèle n'est déclenché à cette étape.

La réaction proposée est de contrôler d'abord la qualité et la provenance du lot, puis de rechercher une modification légitime du réseau ou une autre cause métier. Des étiquettes récentes représentatives permettraient de mesurer la performance et de justifier un réentraînement. Un candidat devra ensuite être comparé selon un protocole défini à l'avance, avec une possibilité de rollback vers une version vérifiée. Cette procédure reste à réaliser à l'étape suivante.

Les messages NumPy concernant les corrélations de colonnes constantes proviennent de graphiques auxiliaires d'Evidently. Les distances utilisées pour décider sont finies et vérifiées ; ces avertissements ne sont pas supprimés globalement.

## Reproduire et consulter

Depuis le dossier du projet, avec Python 3.12 :

```powershell
python -m venv .venv-drift
.\.venv-drift\Scripts\python.exe -m pip install -r requirements-drift-lock.txt
.\.venv-drift\Scripts\python.exe -m pip check
.\.venv-drift\Scripts\python.exe scripts/run_drift.py --output reports/drift/run_02
```

Le script refuse d'écraser un résultat existant. Dans un clone propre, il télécharge la source publique si nécessaire et reconstruit uniquement les CSV de train et de validation, puis vérifie leurs empreintes figées. Cette reconstruction a été vérifiée identique aux CSV originaux ; aucun modèle n'est entraîné. Les données brutes, partitions et lot simulé restent exclus de Git. Les rapports agrégés sont publiés.

Pour consulter la réalisation conservée : ouvrir [la synthèse HTML](run_01/index.html), puis les rapports Evidently liés. Si nécessaire, les servir localement :

```powershell
.\.venv-drift\Scripts\python.exe -m http.server 8012 --bind 127.0.0.1 --directory reports/drift/run_01
```

Le pipeline local a réussi depuis une copie propre : 52 tests applicatifs sans saut, couverture combinée de 90,83 % sous Linux, Ruff, deux tests d'intégration Evidently, validation des règles Prometheus et déploiement du vrai modèle avec 20 références HTTP et un refus 422. L'environnement éphémère a été arrêté. Preuves : `../ci/local_pipeline.json`, `../ci/checks.json` et `../ci/evidently_checks.json`.

Les contrôles unitaires de dérive appartiennent aux 52 tests du cœur applicatif. Deux tests d'intégration supplémentaires exécutent réellement Evidently sur des fixtures synthétiques dans son conteneur séparé. La CI n'effectue pas une nouvelle expérience sur RT-IoT2022 à chaque push : elle vérifie le logiciel et le déploiement. Les résultats métier conservés sont ceux de `run_01`.

Captures réelles : [synthèse des trois lots](../captures/19_drift_synthese.jpg) et [rapport Evidently](../captures/20_evidently_simulation.jpg). Les légendes et empreintes figurent dans le dossier des captures.

Références : [méthodes de dérive Evidently](https://docs-old.evidentlyai.com/reference/data-drift-algorithm), [API Report](https://evidentlyai.github.io/evidently/api-reference/main/evidently/core/report.html). Les méthodes effectives de la version installée ont été vérifiées dans ses sources et par les tests. Données : S., B. et Nagapadma, R. (2023), [RT-IoT2022, UCI](https://doi.org/10.24432/C5P338), licence CC BY 4.0.

## Validation distante après publication

Le commit `8ef009a` est publié. Le [run GitHub Actions n° 7](https://github.com/oussamabenabdallah89/cyber-iot-mlops/actions/runs/49185004211) a réussi les trois jobs : qualité, intégration Evidently isolée et déploiement du vrai modèle en environnement de test. Les preuves téléchargées et contrôlées par empreinte confirment 52 tests sans saut, 90,83 % de couverture combinée et les deux tests Evidently supplémentaires. Les preuves finales sont conservées localement après le commit qu'elles valident, pour la prochaine synchronisation. Les rapports de dérive et les deux captures sont déjà publiés.
