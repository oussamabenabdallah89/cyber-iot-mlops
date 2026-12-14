"""Une dégradation doit bloquer la candidature même si les autres scores progressent."""

import copy
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cyber_iot.lifecycle import assess_candidate, protocol_weights, serving_sample


class LifecycleTests(unittest.TestCase):
    def test_serving_signature_uses_api_numeric_types_without_target(self):
        frame = pd.DataFrame({"proto": ["udp", "tcp"], "packets": [1, 2], "target": [0, 1]})
        sample = serving_sample(frame, ["proto", "packets"], ["proto"])
        self.assertEqual(sample.columns.tolist(), ["proto", "packets"])
        self.assertEqual(sample.packets.dtype, np.dtype("float64"))
        self.assertEqual(frame.packets.dtype, np.dtype("int64"))
        np.testing.assert_array_equal(sample.packets, [1.0, 2.0])

    def records(self):
        metric = {"recall": 0.98, "average_precision": 0.99, "false_positive_rate": 0.005}
        return {"validation": metric.copy(), "simulation": metric.copy()}

    def gate(self):
        return {"max_fpr": 0.01, "recall_tolerance": 0.002, "average_precision_tolerance": 0.005}

    def test_weights_change_protocol_mass_without_changing_rows_or_labels(self):
        frame = pd.DataFrame({"proto": ["tcp"] * 8 + ["udp"] * 2, "target": [0, 1] * 5})
        original = frame.copy(deep=True)
        weights = protocol_weights(frame, "udp", 0.9)
        self.assertAlmostEqual(weights.sum(), len(frame))
        self.assertAlmostEqual(weights[frame.proto == "udp"].sum() / weights.sum(), 0.9)
        pd.testing.assert_frame_equal(frame, original)
        np.testing.assert_array_equal(weights, protocol_weights(frame.drop(columns="target"), "udp", 0.9))

    def test_invalid_weighting_is_rejected(self):
        for frame, share in [(pd.DataFrame({"proto": ["udp"]}), 0.9), (pd.DataFrame({"x": [1]}), 0.9),
                             (pd.DataFrame({"proto": ["udp", "tcp"]}), 1)]:
            with self.assertRaises(ValueError):
                protocol_weights(frame, "udp", share)

    def test_pass_is_review_only_and_all_scenarios_are_checked(self):
        result = assess_candidate(self.records(), self.records(), self.gate())
        self.assertTrue(result["eligible_for_review"])
        self.assertFalse(result["automatic_production_promotion"])
        self.assertEqual(len(result["checks"]), 6)

    def test_each_regression_blocks_even_with_other_metrics_preserved(self):
        for scenario in ["validation", "simulation"]:
            for metric, value in [("recall", 0.97), ("average_precision", 0.98), ("false_positive_rate", 0.02)]:
                candidate = copy.deepcopy(self.records())
                candidate[scenario][metric] = value
                self.assertFalse(assess_candidate(self.records(), candidate, self.gate())["eligible_for_review"])

    def test_missing_scenario_nonfinite_metrics_and_invalid_gate_are_rejected(self):
        with self.assertRaises(ValueError):
            assess_candidate({}, self.records(), self.gate())
        for value in [float("nan"), float("inf"), -0.1, 1.1]:
            candidate = self.records()
            candidate["validation"]["recall"] = value
            with self.assertRaises(ValueError):
                assess_candidate(self.records(), candidate, self.gate())
        for value in [True, float("nan"), -1, 2]:
            gate = self.gate() | {"max_fpr": value}
            with self.assertRaises(ValueError):
                assess_candidate(self.records(), self.records(), gate)
