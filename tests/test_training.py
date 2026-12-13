"""Contrôles de fuite, de contrat et de prédiction sur exemples locaux."""

import sys
import tempfile
import unittest
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cyber_iot.training import build_model, choose_threshold, metrics, partition, prepare


class TrainingTests(unittest.TestCase):
    def sample(self):
        return pd.DataFrame({
            "Unnamed: 0": range(80), "id.orig_p": range(1000, 1080),
            "id.resp_p": [80] * 80, "flow_duration": range(1, 81),
            "proto": ["tcp"] * 80,
            "Attack_type": ["MQTT_Publish"] * 40 + ["DOS_SYN_Hping"] * 40,
        })

    def test_ports_do_not_hide_duplicates_and_conflicts_are_quarantined(self):
        raw = self.sample()
        duplicate = raw.iloc[[0]].copy()
        duplicate["id.orig_p"] = 9999
        conflict = raw.iloc[[1]].copy()
        conflict["Attack_type"] = "DOS_SYN_Hping"
        clean, features, rejected, summary = prepare(pd.concat([raw, duplicate, conflict], ignore_index=True))
        self.assertEqual(summary["binary_conflict_rows_removed"], 2)
        self.assertEqual(summary["duplicate_rows_removed_after_conflicts"], 1)
        self.assertEqual(len(clean), 79)
        self.assertEqual(len(rejected), 2)
        self.assertEqual(features, ["flow_duration", "proto"])

    def test_split_is_reproducible_and_disjoint(self):
        clean, _, _, _ = prepare(self.sample())
        first, second = partition(clean), partition(clean)
        all_groups = set()
        for name, part in first.items():
            self.assertEqual(part.group_id.tolist(), second[name].group_id.tolist())
            self.assertFalse(all_groups & set(part.group_id))
            all_groups.update(part.group_id)
            self.assertEqual(set(part.target), {0, 1})
        self.assertEqual(len(all_groups), len(clean))

    def test_unknown_labels_and_invalid_numbers_are_rejected(self):
        raw = self.sample()
        for invalid in ["unseen_label", None]:
            sample = raw.copy()
            sample.loc[0, "Attack_type"] = invalid
            with self.assertRaises(ValueError):
                prepare(sample)
        for invalid in [np.inf, -1, np.nan]:
            sample = raw.copy()
            sample["flow_duration"] = sample.flow_duration.astype(float)
            sample.loc[0, "flow_duration"] = invalid
            with self.assertRaises(ValueError):
                prepare(sample)

    def test_threshold_honors_false_positive_budget(self):
        y = np.array([0, 0, 1, 1])
        scores = np.array([0.1, 0.8, 0.7, 0.9])
        threshold = choose_threshold(y, scores, max_fpr=0)
        result = metrics(y, scores, threshold)
        self.assertEqual(result["false_positive_rate"], 0)
        self.assertEqual(result["recall"], 0.5)
        # Aucun score ne permet une attaque détectée sans fausse alerte.
        threshold = choose_threshold(y, np.full(4, 0.5), max_fpr=0)
        self.assertGreater(threshold, 0.5)

    def test_metrics_distinguish_missed_attacks_and_false_alerts(self):
        result = metrics([0, 0, 1, 1], [0.8, 0.1, 0.4, 0.9], 0.5)
        self.assertEqual(result["confusion_matrix"], [[1, 1], [1, 1]])
        self.assertEqual(result["false_positive_rate"], 0.5)
        self.assertEqual(result["recall"], 0.5)

    def test_training_only_scaling_unknown_category_and_model_reload(self):
        clean, features, _, _ = prepare(self.sample())
        for family, parameter in [("logistic_regression", 0.1), ("random_forest", 12)]:
            with self.subTest(family=family):
                model = build_model(features, clean, family, parameter)
                model.fit(clean[features], clean.target)
                unseen = clean[features].iloc[:3].copy()
                unseen["proto"] = "new_protocol"
                scores = model.predict_proba(unseen)
                self.assertTrue(np.isfinite(scores).all())
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / "model.joblib"
                    joblib.dump(model, path)
                    np.testing.assert_array_equal(joblib.load(path).predict_proba(unseen), scores)
                if family == "logistic_regression":
                    scaler = model.named_steps["preprocess"].named_transformers_["numeric"].named_steps["scale"]
                    self.assertAlmostEqual(scaler.mean_[0], np.log1p(clean.flow_duration).mean())


if __name__ == "__main__":
    unittest.main()
