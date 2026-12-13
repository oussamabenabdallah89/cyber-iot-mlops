"""Vérifier le vrai service HTTP conteneurisé, uniquement après son démarrage."""

import argparse
import json
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--base-url", default="http://127.0.0.1:8001")
args = parser.parse_args()
base = args.base_url.rstrip("/")


def request(path, payload=None):
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(base + path, data=body, headers={"Content-Type": "application/json"})
    try:
        response = urllib.request.urlopen(req, timeout=10)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        return response.status, json.loads(response.read()), dict(response.headers)


assert request("/health")[0] == request("/ready")[0] == 200
status, model, _ = request("/model")
assert status == 200 and model["model_origin"] == "mlflow_registry_export"
config = json.loads((ROOT / "configs/serving.json").read_text(encoding="utf-8"))
assert model["model_version"] == config["model_version"]
assert model["source_model_sha256"] == config["source_model_sha256"]
reference = json.loads((ROOT / "reports/mlflow/reference_predictions.json").read_text(encoding="utf-8"))
request_ids = []
for features, expected_score, expected_prediction in zip(reference["inputs"], reference["scores"], reference["predictions"], strict=True):
    code, result, headers = request("/predict", {"features": features})
    assert code == 200, result
    assert abs(result["attack_score"] - expected_score) <= 1e-12
    assert result["prediction"] == expected_prediction
    assert result["request_id"] == headers.get("X-Request-ID", headers.get("x-request-id"))
    request_ids.append(result["request_id"])
assert request("/predict", {})[0] == 422
proof = {
    "verified_at_utc": datetime.now(timezone.utc).isoformat(), "base_url": base,
    "model": model, "http_predictions_checked": len(request_ids),
    "reference_scores_and_decisions_match": True, "invalid_request_status": 422,
    "request_ids": request_ids,
}
destination = ROOT / "reports/docker/container_verification.json"
destination.parent.mkdir(parents=True, exist_ok=True)
destination.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("Vérification du service exporté réussie :", destination)
