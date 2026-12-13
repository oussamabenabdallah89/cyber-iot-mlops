# Étape réalisée : API FastAPI

## Ce que nous avons construit

L'API charge au démarrage la version 1 de `cyber-iot-detector` depuis le Model Registry local. La configuration de service indique une version précise : déplacer l'alias `candidate` ne change donc pas silencieusement le modèle d'une API déjà lancée.

Avant de charger le modèle, le service vérifie sa disponibilité dans le registre et la provenance configurée. Il contrôle également l'empreinte SHA-256 du fichier de modèle réellement téléchargé, puis la correspondance des variables et du seuil de décision. Il n'utilise pas de modèle de secours silencieux si ces contrôles échouent.

La requête de prédiction contient un objet `features` avec les 81 variables attendues. Les noms sont conservés, y compris ceux contenant des points. Les nombres doivent être positifs ou nuls, finis et représentables pour l'inférence de la forêt. Les chaînes numériques et les booléens sont refusés à la place de nombres. Les deux catégories, `proto` et `service`, doivent être des chaînes non vides de 64 caractères au maximum. Les catégories nouvelles restent acceptées par l'encodeur du modèle.

Les champs absents ou supplémentaires sont refusés. En particulier, la cible `Attack_type` ne peut pas être fournie au modèle comme variable d'entrée. Les contrôles actuels ne constituent pas encore une validation physique exhaustive des unités, des compteurs et des relations entre toutes les mesures ; ce point reste une limite du contrat initial.

## Endpoints disponibles

| Méthode et route | Fonction |
| --- | --- |
| `GET /health` | Vérifie que le processus répond |
| `GET /ready` | Vérifie que le modèle a été chargé ; sinon HTTP 503 |
| `GET /model` | Identifie la version, le seuil, les 81 variables et l'empreinte du modèle |
| `POST /predict` | Valide une connexion et retourne son score et sa classification |
| `GET /docs` | Documentation Swagger interactive |
| `GET /openapi.json` | Contrat OpenAPI, avec les 81 champs requis |

La réponse de prédiction contient `request_id`, `model_name`, `model_version`, `decision_threshold`, `attack_score`, `prediction` et `label`. Le score n'est pas présenté comme une probabilité calibrée. Le seuil de 0,46004213097780233 reste celui sélectionné auparavant sur validation.

## Erreurs et traçabilité

- HTTP 422 : requête non conforme ; les erreurs précisent le champ et le type de problème sans recopier la valeur fournie.
- HTTP 503 : modèle non chargé ; le processus peut répondre à `/health` tout en restant indisponible pour les prédictions.
- HTTP 500 : erreur interne de prédiction ; les chemins et détails techniques ne sont pas renvoyés au client.

Chaque réponse porte un en-tête `X-Request-ID`. Le même identifiant figure dans la réponse de prédiction et les événements du journal JSON `runtime/api.jsonl`. Les événements incluent date UTC, niveau, composant, statut HTTP, durée, version du modèle et, pour une prédiction réussie, score et décision. Les requêtes complètes et leurs 81 valeurs ne sont pas écrites dans ces logs. Une rotation limite la taille des fichiers.

## Vérifications effectuées

27 tests locaux réussissent dans l'environnement MLflow/API, dont douze tests HTTP supplémentaires : version retournée, seuil conservé, état du service, schéma OpenAPI, champs manquants et supplémentaires, types incorrects, valeurs négatives, NaN, JSON invalide, modèle absent, erreurs d'inférence et absence de données brutes dans les événements de test.

Un contrôle d'intégration séparé charge la vraie version MLflow et appelle `/predict` sur les 20 exemples d'entraînement de référence. Les scores correspondent à ceux de l'environnement initial à une tolérance absolue de 1e-12, et les décisions sont identiques. `/health` et `/ready` répondent 200 ; une requête privée du champ `proto` répond 422. Ce contrôle ne mesure pas à nouveau les performances du test final.

Le serveur Uvicorn a ensuite été lancé localement et les requêtes ont été exécutées depuis Swagger UI : une vraie prédiction HTTP 200, une requête vide refusée en HTTP 422 et une consultation HTTP 200 de la version du modèle. Quatre nouvelles captures sont conservées avec leurs légendes dans [l'index des visuels](../captures/README.md).

La preuve structurée du contrôle ASGI est conservée dans `verification.json`. Les identifiants des requêtes visibles sur les captures du navigateur peuvent être retrouvés dans `runtime/api.jsonl`. Ils diffèrent naturellement de ceux du contrôle ASGI, car il s'agit de requêtes distinctes.

## Lancer et utiliser l'API

Depuis le dossier du projet, une fois les étapes de données, entraînement et enregistrement MLflow terminées :

```powershell
.\.venv-mlflow\Scripts\python.exe -m pip install -r requirements-mlflow-lock.txt
.\scripts\start_api.ps1
```

Le service est accessible à `http://127.0.0.1:8000`, et sa documentation à `http://127.0.0.1:8000/docs`. Le serveur d'interface MLflow n'a pas besoin d'être lancé : l'API utilise directement la base et les artefacts locaux du registre. La base et les artefacts doivent toutefois exister.

Dans un autre terminal :

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/ready'
$requestBody = Get-Content -LiteralPath examples/predict_request.json -Raw
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/predict' -Method Post -ContentType 'application/json' -Body $requestBody
```

L'exemple contient de vraies caractéristiques publiques issues de train. Son étiquette de référence n'est pas fournie au modèle.

Pour les contrôles sans serveur HTTP :

```powershell
.\.venv-mlflow\Scripts\python.exe -m unittest discover -s tests -v
.\.venv-mlflow\Scripts\python.exe scripts/check_api.py
.\.venv-mlflow\Scripts\python.exe -m pip check
```

La documentation FastAPI décrit les tests avec TestClient et leur séparation du code applicatif : [référence officielle](https://fastapi.tiangolo.com/tutorial/testing/).

## Ce qu'il reste à faire

L'API fonctionne sur l'ordinateur local. Elle n'est pas encore conteneurisée ni déployée automatiquement. Le contrat de prédiction est testable, mais la mesure de couverture et son exécution en CI restent à ajouter. La centralisation des logs, les métriques Prometheus et les tableaux de bord seront réalisés dans l'étape d'observabilité.

Prochaine étape : créer l'image Docker et la configuration de lancement reproductible, vérifier les services conteneurisés et conserver les captures correspondantes. Ensuite, intégrer les tests et le déploiement au pipeline CI/CD.
