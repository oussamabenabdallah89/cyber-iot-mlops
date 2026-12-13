"""Créer une référence d'inférence dans l'environnement d'entraînement initial."""

import hashlib
import json
from pathlib import Path

import joblib
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
results_path = ROOT / "reports/experimentation_01/results.json"
results = json.loads(results_path.read_text(encoding="utf-8"))
model_path = ROOT / results["model_path"]
if hashlib.sha256(model_path.read_bytes()).hexdigest() != results["model_sha256"]:
    raise ValueError("Empreinte du modèle différente de celle de l'expérience")
bundle = joblib.load(model_path)
frame = pd.read_csv(ROOT / "data/processed/experimentation_01/train.csv").loc[:19, bundle["features"]]
# Types numériques uniformes pour la signature de l'API MLflow.
for column in frame.select_dtypes(include="number"):
    frame[column] = frame[column].astype(float)
scores = bundle["pipeline"].predict_proba(frame)[:, 1]
reference = {
    "origin": "20 premières observations de train, aucune nouvelle évaluation de test",
    "model_sha256": results["model_sha256"], "pandas_version": pd.__version__,
    "inputs": json.loads(frame.to_json(orient="records", double_precision=15)),
    "scores": scores.tolist(), "predictions": (scores >= bundle["threshold"]).astype(int).tolist(),
}
output = ROOT / "reports/mlflow/reference_predictions.json"
output.parent.mkdir(parents=True, exist_ok=True)
if output.exists():
    if json.loads(output.read_text(encoding="utf-8")) != reference:
        raise ValueError("La référence existante diffère : ne pas l'écraser")
else:
    output.write_text(json.dumps(reference, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("Référence d'inférence conservée :", output)
