# Observabilité : métriques, tableau de bord et journaux centralisés

## Résultat vérifié le 13 décembre 2026

L'API instrumentée, Prometheus, Grafana, Loki et Alloy sont démarrés localement avec Docker Compose. Le modèle reste la version 1, avec le même binaire, le même prétraitement et le même seuil. Aucun entraînement ni nouveau passage sur le test final n'a été effectué.

- **45 tests réussis sous Linux**, sans saut ; Ruff réussi.
- Couverture combinée lignes et branches du paquet applicatif et de l'ingestion : **89,96 %** ; module de métriques : 100 % sur cette suite. Les autres scripts restent vérifiés séparément.
- Rejeu de **120 prédictions**, en six passages sur les 20 références de train : 84 décisions normales et 36 suspectes. Les scores et décisions sont conformes aux références, sans nouvelle évaluation métier.
- **Six requêtes invalides** sont refusées en HTTP 422 et distinguées des prédictions réussies dans les compteurs.
- La cible Prometheus est **UP**, le modèle est prêt, CPU et mémoire du processus sont collectés.
- Les deux sources Grafana sont saines et les **14 requêtes PromQL des panneaux** ont été vérifiées. Le tableau de bord comporte 16 panneaux, dont un texte explicatif et les journaux Loki.
- Loki restitue les événements `prediction` et `http_request` d'une même requête. Le filtre du tableau de bord permet de les retrouver par `request_id`.
- Quatre règles d'alerte sont chargées. Promtool valide la configuration et un scénario d'indisponibilité : pas d'alerte prématurée à 30 secondes, alerte à une minute ; aucun déclenchement lorsque la cible reste disponible.

Les preuves se trouvent dans [verification.json](verification.json), [versions.json](versions.json), [alert_validation.json](alert_validation.json), `api_metrics.txt` et les logs techniques du dossier. Les tests Linux et la couverture détaillée sont dans `reports/ci/`. Les captures 15 à 18 figurent dans [l'index des visuels](../captures/README.md).

## Architecture réalisée

```mermaid
flowchart LR
  A[FastAPI · modèle version 1] -->|/metrics · toutes les 5 s| P[Prometheus]
  P -->|PromQL| G[Grafana]
  A -->|JSON + request_id| F[Volume api-logs]
  F -->|lecture seule| C[Grafana Alloy]
  C --> L[Loki]
  L -->|LogQL| G
```

La collecte suit les [principes d'instrumentation Prometheus](https://prometheus.io/docs/practices/instrumentation/). Les sources et le tableau de bord sont provisionnés depuis des fichiers, suivant la [documentation Grafana](https://grafana.com/docs/grafana/latest/administration/provisioning/). Une actualisation par sondage de 30 secondes permet de prendre en compte les modifications de fichiers même lorsque les événements du système de fichiers ne traversent pas les montages Docker sous Windows.

## Métriques exposées

| Famille | Mesure et interprétation |
| --- | --- |
| Disponibilité | `up` indique que Prometheus atteint `/metrics` ; `cyber_iot_model_ready` distingue le chargement du modèle |
| HTTP | Nombre de requêtes par méthode, route connue et code de réponse ; histogramme de durée côté serveur |
| Ressources | CPU et mémoire résidente du **processus Python Linux**, pas la consommation globale de l'ordinateur ou de Docker Desktop |
| Modèle | Nom, version, origine de l'artefact et seuil de décision |
| Prédictions | Compteurs normal/suspect, histogramme des scores non calibrés |
| Entrées | Histogrammes de durée et d'octets des flux, compteurs de protocoles tcp/udp/icmp/other |

Les compteurs sont propres au processus et repartent à zéro à son redémarrage. Prometheus conserve leur historique dans son volume. Une seule instance Uvicorn est utilisée ; plusieurs workers nécessiteraient une adaptation de la collecte. Les appels à `/metrics` ne s'auto-comptent pas et ne génèrent pas de logs HTTP applicatifs.

Les labels restent bornés : les chemins inconnus sont regroupés sous `__unmatched__`, les méthodes inhabituelles et protocoles libres sous `OTHER` ou `other`. Ni identifiant de requête ni valeur brute de variable ne deviennent des labels. Les tests vérifient l'isolation de deux applications, les codes 200/422/500/503, l'absence de comptage d'une inférence échouée et la conservation de labels bornés.

La latence p95 est une estimation issue des classes de l'histogramme sur cinq minutes. Le tableau affiche des séries sur quinze minutes et les cartes retiennent le dernier point valide de la plage ; sans trafic récent, cette valeur peut représenter le dernier intervalle ayant eu des requêtes. Les mesures de la démonstration ne sont pas un engagement de performance. Le CPU est exprimé en pourcentage d'un cœur.

## Journaux et corrélation

L'API écrit du JSON dans le volume `api-logs`. Alloy monte ce volume en lecture seule, conserve sa position de lecture et transmet les lignes à Loki. Le serveur, les extractions et expériences antérieures conservent aussi leurs propres journaux ; cette centralisation porte ici sur les événements de l'API.

Alloy extrait seulement les labels contrôlés `level` et `event`, ainsi que l'horodatage d'origine. L'identifiant de requête reste dans le contenu JSON, ce qui permet la corrélation sans créer une série par requête. La chaîne suit les composants officiels [loki.source.file](https://grafana.com/docs/alloy/latest/reference/components/loki/loki.source.file/) et le [stockage local Loki](https://grafana.com/docs/loki/latest/configure/examples/configuration-examples/).

La preuve conserve l'identifiant de démonstration `2a97f66bddf441d28381a9fdcbb937bc`. Son événement de prédiction et sa réponse HTTP 200 sont consultables avec le champ « Requête à retrouver dans les logs ». Effacer ce champ rétablit l'affichage général. Le corps des requêtes et les 81 variables brutes ne sont pas journalisés. Il s'agit de corrélation applicative, sans infrastructure de tracing distribué ajoutée à cette étape.

## Alertes et limites

Les règles portent sur une collecte indisponible depuis une minute, un modèle non prêt depuis une minute, une erreur 5xx de prédiction observée sur cinq minutes et un p95 supérieur à une seconde pendant deux minutes. Ces seuils sont des choix de démonstration du projet, pas des exigences chiffrées de l'enseignant.

La configuration et le comportement temporel de l'alerte d'indisponibilité sont testés par Promtool sur des séries de test ; l'API réelle n'a pas été arrêtée pour cette simulation. Les alertes sont consultables dans Prometheus. Aucun destinataire externe ni envoi de mail n'est configuré.

Les décisions suspectes ne constituent pas une vérité terrain. La précision, le rappel et les fausses alertes opérationnels nécessitent de nouvelles étiquettes réelles. Une variation des entrées ne prouve pas à elle seule une baisse de performance. Le rapport de dérive et sa simulation seront réalisés à l'étape suivante.

Cette installation locale utilise un exemplaire de chaque service, des volumes Docker et une rétention configurée de sept jours pour Prometheus et Loki. La suppression effective dépend aussi des cycles de maintenance. La haute disponibilité, les sauvegardes externes et la durabilité en cas de panne de l'ordinateur ne sont pas garanties par cette démonstration.

## Versions et lancement

Les images officielles téléchargées ont été identifiées par leur version réelle puis verrouillées par digest dans `compose.monitoring.yml` : Prometheus 3.17.0, Grafana 13.4.0, Loki 3.7.11 et Alloy 1.22.1. Le client Python Prometheus est verrouillé en 0.26.0. Les empreintes et sorties des commandes de version sont conservées dans `versions.json`.

Depuis le dossier du projet, avec l'export du modèle disponible :

```powershell
.\scripts\start_monitoring.ps1
.\.venv-mlflow\Scripts\python.exe scripts/check_monitoring.py
```

Le script de contrôle nécessite l'environnement MLflow/API complet. Son rejeu ajoute des requêtes réelles à la démonstration ; il ne réentraîne pas le modèle. Les valeurs du tableau de bord peuvent donc évoluer après les captures.

- Grafana : http://127.0.0.1:3000/d/cyber-iot
- Prometheus : http://127.0.0.1:9090/targets et http://127.0.0.1:9090/alerts
- API : http://127.0.0.1:8001/docs ; exposition des métriques : `/metrics`

Grafana utilise le compte `admin` et un mot de passe aléatoire conservé dans `runtime/grafana_admin_password.txt`, hors Git. Le script crée ce fichier uniquement s'il est absent. Il faut conserver ce fichier avec le volume Grafana existant : le recréer ne réinitialise pas le compte déjà stocké dans la base Grafana. Les interfaces sont liées à 127.0.0.1, la connexion anonyme Grafana n'est pas activée et la collecte ne monte pas le socket Docker. Les installations automatiques de plugins supplémentaires sont désactivées.

Pour arrêter les services sans supprimer les volumes :

```powershell
docker compose -f docker-compose.yml -f compose.monitoring.yml stop
```

Après restauration de la release du modèle depuis un dépôt neuf, `start_monitoring.ps1` crée le secret local et démarre cette même configuration. Les tests d'instrumentation et la validation Prometheus/Promtool sont intégrés au workflow GitHub Actions ; le déploiement éphémère de CI reste celui de l'API seule. La pile complète est vérifiée localement par `check_monitoring.py`.


## Validation GitHub après publication

Le commit e966d7a est publié. Le [run GitHub Actions n° 6](https://github.com/oussamabenabdallah89/cyber-iot-mlops/actions/runs/49182216294) réussit ses deux jobs : qualité et déploiement de test. La validation Prometheus/Promtool réussit également. L'artefact de qualité confirme 45 tests sans saut et 89,96 % de couverture ; celui de déploiement confirme les 20 références conformes et le rejet 422. Leurs archives ont été téléchargées et leurs empreintes vérifiées. Les preuves du run final sont conservées localement dans ce dossier, après le commit qu'elles valident.
