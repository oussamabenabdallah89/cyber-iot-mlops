"""Mesurer les événements réels, isoler les instances et borner les labels."""

import copy
import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
HAS_MONITORING = all(importlib.util.find_spec(name) for name in ["fastapi", "httpx", "mlflow", "prometheus_client"])
if HAS_MONITORING:
    from fastapi.testclient import TestClient
    from prometheus_client.parser import text_string_to_metric_families
    from cyber_iot.api import EXAMPLE, Detector, create_app


class Model:
    def predict(self, frame):
        return pd.DataFrame({"attack_score": [0.47], "prediction": [1], "label": ["suspect"]})


@unittest.skipUnless(HAS_MONITORING, "À exécuter dans l'environnement MLflow/API complet")
class MonitoringTests(unittest.TestCase):
    def setUp(self):
        patch("cyber_iot.api.configure_logging").start()
        patch("cyber_iot.api.event").start()
        self.addCleanup(patch.stopall)

    def app(self):
        return create_app(lambda: Detector(Model(), "fixture", "7", 0.46, "test"))

    def samples(self, client):
        response = client.get("/metrics")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/plain", response.headers["content-type"])
        return [sample for family in text_string_to_metric_families(response.text) for sample in family.samples]

    def value(self, samples, name, **labels):
        return sum(s.value for s in samples if s.name == name and all(s.labels.get(k) == v for k, v in labels.items()))

    def test_success_and_validation_error_are_counted_separately(self):
        with TestClient(self.app()) as client:
            client.post("/predict", json=EXAMPLE)
            client.post("/predict", json={})
            samples = self.samples(client)
        self.assertEqual(self.value(samples, "cyber_iot_http_requests_total", route="/predict", status="200"), 1)
        self.assertEqual(self.value(samples, "cyber_iot_http_requests_total", route="/predict", status="422"), 1)
        self.assertEqual(self.value(samples, "cyber_iot_predictions_total", label="suspect"), 1)
        self.assertEqual(self.value(samples, "cyber_iot_attack_score_count"), 1)
        self.assertAlmostEqual(self.value(samples, "cyber_iot_attack_score_sum"), 0.47)
        self.assertEqual(self.value(samples, "cyber_iot_flow_duration_seconds_count"), 1)
        self.assertEqual(self.value(samples, "cyber_iot_http_request_duration_seconds_count", route="/predict"), 2)

    def test_scrapes_do_not_count_themselves_and_instances_are_isolated(self):
        with TestClient(self.app()) as first, TestClient(self.app()) as second:
            first.post("/predict", json=EXAMPLE)
            for _ in range(2):
                samples = self.samples(first)
                self.assertEqual(self.value(samples, "cyber_iot_http_requests_total", route="/metrics"), 0)
                self.assertEqual(self.value(samples, "cyber_iot_predictions_total"), 1)
            self.assertEqual(self.value(self.samples(second), "cyber_iot_predictions_total"), 0)

    def test_unavailable_model_has_zero_readiness_and_no_prediction(self):
        def failed():
            raise RuntimeError("fixture")
        app = create_app(failed)
        with TestClient(app) as client:
            self.assertEqual(client.post("/predict", json=EXAMPLE).status_code, 503)
            samples = self.samples(client)
            self.assertEqual(self.value(samples, "cyber_iot_model_ready"), 0)
            self.assertEqual(self.value(samples, "cyber_iot_predictions_total"), 0)
        self.assertEqual(app.state.metrics.ready._value.get(), 0)

    def test_paths_protocols_and_request_ids_do_not_create_unbounded_labels(self):
        with TestClient(self.app()) as client:
            for suffix in ["private-one", "private-two"]:
                client.get("/unknown/" + suffix)
            payload = copy.deepcopy(EXAMPLE)
            payload["features"]["proto"] = "private-protocol"
            response = client.post("/predict", json=payload)
            text = client.get("/metrics").text
            self.assertNotIn(response.headers["X-Request-ID"], text)
            self.assertNotIn("private-", text)
            samples = self.samples(client)
            self.assertEqual(self.value(samples, "cyber_iot_http_requests_total", route="__unmatched__"), 2)
            self.assertEqual(self.value(samples, "cyber_iot_input_protocol_total", protocol="other"), 1)
            self.assertEqual(self.value(samples, "cyber_iot_model_info", version="7"), 1)

    def test_failed_inference_does_not_count_a_prediction(self):
        class Broken:
            def predict(self, frame):
                raise RuntimeError("fixture")
        app = create_app(lambda: Detector(Broken(), "fixture", "7", 0.46, "test"))
        with TestClient(app) as client:
            self.assertEqual(client.post("/predict", json=EXAMPLE).status_code, 500)
            samples = self.samples(client)
            self.assertEqual(self.value(samples, "cyber_iot_predictions_total"), 0)
            self.assertEqual(self.value(samples, "cyber_iot_http_requests_total", status="500"), 1)


if __name__ == "__main__":
    unittest.main()
