"""Contrat HTTP et gestion des erreurs, sans réseau ni registre externe."""

import copy
import importlib.util
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
HAS_API = all(importlib.util.find_spec(name) for name in ["fastapi", "httpx", "mlflow"])
if HAS_API:
    from fastapi.testclient import TestClient
    from cyber_iot.api import CONFIG, EXAMPLE, Detector, create_app


class StubModel:
    def predict(self, frame):
        if len(frame.columns) != 81:
            raise ValueError("Schéma inattendu")
        return pd.DataFrame({"attack_score": [0.47], "prediction": [1], "label": ["suspect"]})


@unittest.skipUnless(HAS_API, "À exécuter dans .venv-mlflow")
class APITests(unittest.TestCase):
    def setUp(self):
        # Les tests avec un faux modèle ne produisent pas de faux logs de service.
        self.events = patch("cyber_iot.api.event").start()
        patch("cyber_iot.api.configure_logging").start()
        self.addCleanup(patch.stopall)

    def application(self, model=None):
        return create_app(loader=lambda: Detector(model or StubModel(), "fixture-detector", "7", 0.46, "test-sha"))

    def test_prediction_version_threshold_and_request_id(self):
        with TestClient(self.application()) as client:
            response = client.post("/predict", json=EXAMPLE)
            self.assertEqual(response.status_code, 200)
            result = response.json()
            self.assertEqual(result["model_version"], "7")
            self.assertEqual(result["prediction"], 1)
            self.assertEqual(result["decision_threshold"], 0.46)
            self.assertEqual(result["request_id"], response.headers["X-Request-ID"])
            self.assertEqual(len(result["request_id"]), 32)

    def test_health_readiness_and_model_identity(self):
        with TestClient(self.application()) as client:
            self.assertEqual(client.get("/health").json(), {"status": "alive"})
            self.assertEqual(client.get("/ready").json()["model_version"], "7")
            info = client.get("/model").json()
            self.assertEqual(info["feature_count"], 81)
            self.assertEqual(info["model_uri"], "models:/fixture-detector/7")

    def test_missing_and_extra_features_or_body_fields_are_rejected(self):
        variants = []
        missing = copy.deepcopy(EXAMPLE)
        del missing["features"]["proto"]
        variants.append(missing)
        extra = copy.deepcopy(EXAMPLE)
        extra["features"]["Attack_type"] = "SECRET_INPUT"
        variants.append(extra)
        extra_body = copy.deepcopy(EXAMPLE)
        extra_body["target"] = "SECRET_INPUT"
        variants.append(extra_body)
        variants += [{}, {"features": {}}, {"features": []}]
        with TestClient(self.application()) as client:
            for payload in variants:
                with self.subTest(payload_fields=list(payload)):
                    response = client.post("/predict", json=payload)
                    self.assertEqual(response.status_code, 422)
                    self.assertNotIn("SECRET_INPUT", response.text)

    def test_numeric_strings_booleans_negative_and_oversize_numbers_are_rejected(self):
        with TestClient(self.application()) as client:
            for value in ["123", True, -1, 1e100, None]:
                with self.subTest(value=value):
                    payload = copy.deepcopy(EXAMPLE)
                    payload["features"]["flow_duration"] = value
                    self.assertEqual(client.post("/predict", json=payload).status_code, 422)

    def test_empty_or_nonstring_categories_are_rejected(self):
        with TestClient(self.application()) as client:
            for value in ["", "   ", 123, None, "x" * 65]:
                payload = copy.deepcopy(EXAMPLE)
                payload["features"]["proto"] = value
                self.assertEqual(client.post("/predict", json=payload).status_code, 422)

    def test_invalid_json_is_rejected(self):
        with TestClient(self.application()) as client:
            response = client.post("/predict", content='{"features":', headers={"Content-Type": "application/json"})
            self.assertEqual(response.status_code, 422)

    def test_nan_is_rejected_without_serialization_failure(self):
        payload = copy.deepcopy(EXAMPLE)
        payload["features"]["flow_duration"] = float("nan")
        with TestClient(self.application()) as client:
            response = client.post("/predict", content=json.dumps(payload), headers={"Content-Type": "application/json"})
            self.assertIn(response.status_code, [400, 422])

    def test_failed_model_load_is_unready_but_service_is_alive(self):
        def failing_loader():
            raise RuntimeError("SECRET_FILESYSTEM_PATH")
        with TestClient(create_app(loader=failing_loader)) as client:
            self.assertEqual(client.get("/health").status_code, 200)
            for method, path in [("GET", "/ready"), ("GET", "/model"), ("POST", "/predict")]:
                response = client.request(method, path, json=EXAMPLE if method == "POST" else None)
                self.assertEqual(response.status_code, 503)
                self.assertNotIn("SECRET_FILESYSTEM_PATH", response.text)

    def test_inference_exception_is_sanitized(self):
        class BrokenModel:
            def predict(self, frame):
                raise RuntimeError("SECRET_MODEL_PATH")
        with TestClient(self.application(BrokenModel())) as client:
            response = client.post("/predict", json=EXAMPLE)
            self.assertEqual(response.status_code, 500)
            self.assertNotIn("SECRET_MODEL_PATH", response.text)

    def test_incoherent_model_output_is_rejected(self):
        class IncoherentModel:
            def predict(self, frame):
                return pd.DataFrame({"attack_score": [0.47], "prediction": [0], "label": ["normal"]})
        with TestClient(self.application(IncoherentModel())) as client:
            self.assertEqual(client.post("/predict", json=EXAMPLE).status_code, 500)

    def test_openapi_describes_all_features_and_forbids_extra_keys(self):
        with TestClient(self.application()) as client:
            schema = client.get("/openapi.json").json()["components"]["schemas"]["ConnectionFeatures"]
            self.assertEqual(set(schema["required"]), set(CONFIG["features"]))
            self.assertFalse(schema["additionalProperties"])

    def test_request_logs_do_not_include_raw_feature_payload(self):
        with TestClient(self.application()) as client:
            client.post("/predict", json=EXAMPLE)
        for call in self.events.call_args_list:
            self.assertNotIn("features", call.kwargs)
            self.assertNotIn("body", call.kwargs)


if __name__ == "__main__":
    unittest.main()
