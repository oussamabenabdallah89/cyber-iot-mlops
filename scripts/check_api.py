"""Contrôle d'intégration avec la vraie version MLflow, sans serveur réseau."""

import hashlib
import argparse
import json
import os
import sys
import platform
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
from fastapi.testclient import TestClient
from cyber_iot.api import app

reference = json.loads((ROOT / "reports/mlflow/reference_predictions.json").read_text(encoding="utf-8"))
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--output", type=Path, default=ROOT / "reports/api/verification.json")
args = parser.parse_args()
with TestClient(app) as client:
    health = client.get("/health")
    ready = client.get("/ready")
    assert health.status_code == ready.status_code == 200, ready.text
    info = client.get("/model").json()
    responses = []
    for features in reference["inputs"]:
        response = client.post("/predict", json={"features": features})
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["model_version"] == "1"
        assert result["request_id"] == response.headers["X-Request-ID"]
        responses.append(result)
    np.testing.assert_allclose([row["attack_score"] for row in responses], reference["scores"], rtol=0, atol=1e-12)
    np.testing.assert_array_equal([row["prediction"] for row in responses], reference["predictions"])
    invalid = dict(reference["inputs"][0])
    del invalid["proto"]
    invalid_response = client.post("/predict", json={"features": invalid})
    assert invalid_response.status_code == 422
    assert "input" not in invalid_response.json()["detail"][0]
    proof = {
        "verified_at_utc": datetime.now(timezone.utc).isoformat(),
        "mode": "ASGI TestClient, modèle réel chargé depuis MLflow",
        "platform": platform.system(),
        "unit_tests": "Exécutés séparément ; voir le bilan de cette étape",
        "health_status": health.status_code, "ready_status": ready.status_code,
        "valid_predictions_checked": len(responses),
        "scores_match_original_environment": True, "decisions_match_original_environment": True,
        "invalid_input_status": invalid_response.status_code,
        "request_id_in_response_and_header": True, "model": info,
        "example_response": responses[0], "invalid_response": invalid_response.json(),
        "api_source_sha256": hashlib.sha256((ROOT / "src/cyber_iot/api.py").read_bytes()).hexdigest(),
    }
output = args.output.resolve()
if not output.is_relative_to(ROOT / "reports"):
    raise ValueError("La preuve doit être conservée dans reports/")
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(proof, ensure_ascii=False, indent=2))
