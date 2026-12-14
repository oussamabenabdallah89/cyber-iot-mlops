"""Contrats, effets de distribution et conservation des lignes de la simulation."""

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cyber_iot.drift import compare_batches, feature_view, protocol_shift, validate_policy

POLICY = {"numeric_method": "wasserstein", "categorical_method": "jensenshannon", "numeric_threshold": 0.1,
          "categorical_threshold": 0.1, "dataset_drift_share": 0.5}


class DriftTests(unittest.TestCase):
    def frame(self):
        return pd.DataFrame({"duration": np.arange(100, dtype=float), "proto": ["tcp"] * 50 + ["udp"] * 50,
                             "group_id": [f"row-{i}" for i in range(100)]})

    def compare(self, first, second, policy=None):
        return compare_batches(first, second, ["duration", "proto"], ["proto"], policy or POLICY)

    def test_identical_data_has_zero_distance_and_no_alert(self):
        result = self.compare(self.frame(), self.frame())
        self.assertEqual(result["drifted_count"], 0)
        self.assertFalse(result["dataset_drift"])
        self.assertTrue(all(row["score"] == 0 for row in result["columns"]))

    def test_numeric_shift_and_new_category_trigger_alert(self):
        current = self.frame()
        current["duration"] += 100
        current["proto"] = "icmp"
        result = self.compare(self.frame(), current)
        self.assertEqual(result["drifted_count"], 2)
        self.assertTrue(result["dataset_drift"])
        self.assertAlmostEqual(result["columns"][0]["score"], 100 / np.std(np.arange(100)))
        self.assertAlmostEqual(result["columns"][1]["score"], np.sqrt(np.log(2)))

    def test_constant_numeric_reference_uses_finite_scale(self):
        first, second = self.frame(), self.frame()
        first["duration"], second["duration"] = 0.0, 1.0
        result = self.compare(first, second)
        self.assertEqual(result["columns"][0]["score"], 1000)

    def test_contract_errors_are_not_reported_as_drift(self):
        for value in [np.nan, np.inf, -1, "wrong", True]:
            current = self.frame()
            current["duration"] = current.duration.astype(object)
            current.loc[0, "duration"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.compare(self.frame(), current)
        current = self.frame()
        current.loc[0, "proto"] = " "
        with self.assertRaises(ValueError):
            self.compare(self.frame(), current)
        for columns in [["target"], ["duration", "duration"], ["absent"], []]:
            with self.assertRaises(ValueError):
                feature_view(self.frame(), columns, [])
        with self.assertRaises(ValueError):
            self.compare(self.frame().iloc[:10], self.frame())

    def test_policy_rejects_non_finite_or_invalid_thresholds(self):
        for name, value in [("numeric_threshold", 0), ("numeric_threshold", np.nan),
                            ("categorical_threshold", True), ("dataset_drift_share", 1.1),
                            ("numeric_method", "unknown")]:
            with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                validate_policy(dict(POLICY, **{name: value}))

    def test_simulation_reweights_whole_rows_reproducibly_without_modifying_source(self):
        frame = self.frame()
        original = frame.copy(deep=True)
        shifted = protocol_shift(frame, "udp", 0.9, 42)
        pd.testing.assert_frame_equal(frame, original)
        pd.testing.assert_frame_equal(shifted, protocol_shift(frame, "udp", 0.9, 42))
        self.assertEqual(len(shifted), len(frame))
        self.assertEqual((shifted.proto == "udp").sum(), 90)
        source = frame.set_index("group_id")
        for _, row in shifted.iterrows():
            self.assertEqual(row.duration, source.loc[row.group_id, "duration"])
            self.assertEqual(row.proto, source.loc[row.group_id, "proto"])
        self.assertTrue(self.compare(frame, shifted)["dataset_drift"])

    def test_simulation_rejects_impossible_scenarios(self):
        for protocol, share in [("absent", 0.9), ("udp", 0), ("udp", 1), ("udp", 0.0001)]:
            with self.subTest(protocol=protocol, share=share), self.assertRaises(ValueError):
                protocol_shift(self.frame(), protocol, share, 42)


if __name__ == "__main__":
    unittest.main()
