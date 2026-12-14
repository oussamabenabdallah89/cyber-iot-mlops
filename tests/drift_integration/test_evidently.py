"""Tests Evidently exécutés séparément, sans installer ses dépendances dans l'API."""

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from evidently_report import build_report


class EvidentlyIntegrationTests(unittest.TestCase):
    def policy(self):
        return {"policy_id": "fixture", "numeric_method": "wasserstein", "categorical_method": "jensenshannon",
                "numeric_threshold": 0.1, "categorical_threshold": 0.1, "dataset_drift_share": 0.5}

    def reference(self):
        return pd.DataFrame({"duration": np.arange(100, dtype=float), "proto": ["tcp"] * 50 + ["udp"] * 50})

    def test_identical_data_is_stable_and_exports_real_evidently_html(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            result = build_report(self.reference(), self.reference(), ["duration", "proto"], ["proto"], self.policy(), path, "control")
            self.assertFalse(result["dataset_drift"])
            self.assertEqual(result["drifted_count"], 0)
            self.assertTrue(result["evidently_matches_independent_check"])
            self.assertGreater((path / "control.html").stat().st_size, 1000)
            self.assertIn("DriftedColumnsCount", (path / "control.json").read_text(encoding="utf-8"))

    def test_known_changes_match_evidently_and_trigger_alert(self):
        shifted = self.reference()
        shifted["duration"] += 100
        shifted["proto"] = "icmp"
        with tempfile.TemporaryDirectory() as directory:
            result = build_report(self.reference(), shifted, ["duration", "proto"], ["proto"], self.policy(), Path(directory), "shift")
            self.assertTrue(result["dataset_drift"])
            self.assertEqual(result["drifted_count"], 2)
            self.assertAlmostEqual(result["columns"][0]["score"], 100 / np.std(np.arange(100)))
            self.assertAlmostEqual(result["columns"][1]["score"], np.sqrt(np.log(2)))


if __name__ == "__main__":
    unittest.main()
