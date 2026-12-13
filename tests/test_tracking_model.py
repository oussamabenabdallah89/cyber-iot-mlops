"""Contrat d'inférence du modèle MLflow, sans serveur ni réseau."""

import importlib.util
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
HAS_MLFLOW = importlib.util.find_spec("mlflow") is not None
if HAS_MLFLOW:
    from cyber_iot.tracking_model import IntrusionDetector


class StubPipeline:
    named_steps = {"preprocess": SimpleNamespace(transformers_=[("numeric", None, ["duration"]), ("category", None, ["proto"])])}

    def predict_proba(self, frame):
        return np.tile([0.53, 0.47], (len(frame), 1))


@unittest.skipUnless(HAS_MLFLOW, "À exécuter dans .venv-mlflow")
class TrackingModelTests(unittest.TestCase):
    def model(self):
        detector = IntrusionDetector()
        detector.bundle = {"features": ["duration", "proto"], "pipeline": StubPipeline(), "threshold": 0.46}
        return detector

    def test_validation_threshold_is_preserved_instead_of_default_half(self):
        result = self.model().predict(None, pd.DataFrame({"duration": [1], "proto": ["tcp"]}))
        self.assertEqual(result.prediction.tolist(), [1])
        self.assertEqual(result.label.tolist(), ["suspect"])
        self.assertEqual(result.attack_score.tolist(), [0.47])

    def test_missing_extra_and_empty_input_are_rejected(self):
        for frame in [pd.DataFrame(), pd.DataFrame({"duration": [1]}), pd.DataFrame({"duration": [1], "proto": ["tcp"], "target": [1]})]:
            with self.subTest(columns=list(frame)), self.assertRaises(ValueError):
                self.model().predict(None, frame)

    def test_invalid_numbers_and_categories_are_rejected(self):
        for value in [np.inf, np.nan, -1, "invalide"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.model().predict(None, pd.DataFrame({"duration": [value], "proto": ["tcp"]}))
        for value in [None, "", "   ", 123]:
            with self.subTest(category=value), self.assertRaises(ValueError):
                self.model().predict(None, pd.DataFrame({"duration": [1], "proto": [value]}))


if __name__ == "__main__":
    unittest.main()
