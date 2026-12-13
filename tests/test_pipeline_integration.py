"""Chaîne d'entraînement sur fixture isolée et erreurs d'ingestion contrôlées."""

import io
import json
import sys
import tempfile
import unittest
import urllib.error
import zipfile
from pathlib import Path
from unittest.mock import patch

import joblib
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import data_pipeline
from cyber_iot import training


class PipelineIntegrationTests(unittest.TestCase):
    def test_training_writes_consistent_artifacts_and_refuses_overwrite(self):
        # Ces données artificielles servent uniquement aux tests du logiciel.
        sample = pd.DataFrame({"flow_duration": range(1, 101), "proto": ["tcp", "udp"] * 50,
                               "Attack_type": ["MQTT_Publish"] * 50 + ["DOS_SYN_Hping"] * 50})
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            raw = root / "data/raw/RT_IOT2022.csv"
            raw.parent.mkdir(parents=True)
            sample.to_csv(raw, index=False)
            output = root / "reports/fixture_experiment"
            with patch.object(training, "ROOT", root):
                training.run(output)
                with self.assertRaises(FileExistsError):
                    training.run(output)
            result = json.loads((output / "results.json").read_text(encoding="utf-8"))
            self.assertEqual(len(result["candidates"]), 4)
            self.assertIn(result["selected_candidate"], [c["name"] for c in result["candidates"]])
            bundle = joblib.load(root / result["model_path"])
            self.assertEqual(bundle["selected_candidate"], result["selected_candidate"])
            self.assertEqual(bundle["threshold"], result["test"]["threshold"])
            self.assertEqual(training.digest_file(root / result["model_path"]), result["model_sha256"])
            manifest = json.loads((output / "preparation.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["overlapping_groups"], 0)
            self.assertEqual(sum(p["rows"] for p in manifest["partitions"].values()), 100)
            predictions = pd.read_csv(root / "data/processed/fixture_experiment/test_predictions.csv")
            self.assertEqual(len(predictions), result["test"]["rows"])
            self.assertEqual((predictions.target != predictions.prediction).sum(),
                             result["test"]["confusion_matrix"][0][1] + result["test"]["confusion_matrix"][1][0])
            self.assertTrue((output / "rapport.md").is_file())

    def archive(self, members):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            for name in members:
                archive.writestr(name, "duration,Attack_type\n1,MQTT_Publish\n")
        return buffer.getvalue()

    def test_transient_download_failure_retries_and_records_provenance(self):
        response = io.BytesIO(self.archive(["sample.csv"]))
        with tempfile.TemporaryDirectory() as directory, \
                patch("data_pipeline.urllib.request.urlopen", side_effect=[urllib.error.URLError("temporary"), response]) as fetch, \
                patch("data_pipeline.time.sleep") as sleep:
            result = data_pipeline.download(Path(directory))
            self.assertTrue(result.is_file())
            self.assertEqual(fetch.call_count, 2)
            sleep.assert_called_once_with(1)
            manifest = json.loads((Path(directory) / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["csv_sha256"], data_pipeline.sha256(result.read_bytes()))

    def test_permanent_failure_stops_after_three_attempts_without_saving_archive(self):
        with tempfile.TemporaryDirectory() as directory, \
                patch("data_pipeline.urllib.request.urlopen", side_effect=TimeoutError) as fetch, \
                patch("data_pipeline.time.sleep") as sleep:
            with self.assertRaises(TimeoutError):
                data_pipeline.download(Path(directory))
            self.assertEqual(fetch.call_count, 3)
            self.assertEqual(sleep.call_count, 2)
            self.assertFalse((Path(directory) / "rt-iot2022.zip").exists())

    def test_ambiguous_or_corrupt_archives_are_rejected(self):
        for contents in [self.archive(["a.csv", "b.csv"]), b"invalid zip"]:
            with self.subTest(size=len(contents)), tempfile.TemporaryDirectory() as directory:
                (Path(directory) / "rt-iot2022.zip").write_bytes(contents)
                with self.assertRaises((ValueError, zipfile.BadZipFile)):
                    data_pipeline.download(Path(directory))

    def test_invalid_training_contracts_are_rejected(self):
        for frame in [pd.DataFrame(), pd.DataFrame({"Attack_type": ["MQTT_Publish"]}),
                      pd.DataFrame({"target": [1], "Attack_type": ["MQTT_Publish"]}),
                      pd.DataFrame({"duration": [1], "Attack_type": ["MQTT_Publish"]})]:
            with self.subTest(columns=list(frame)), self.assertRaises(ValueError):
                training.prepare(frame)
        for budget, labels in [(-1, [0, 1]), (2, [0, 1]), (0.01, [1, 1])]:
            with self.assertRaises(ValueError):
                training.choose_threshold(labels, [0.1, 0.9], budget)
        with self.assertRaises(ValueError):
            training.build_model(["duration"], pd.DataFrame({"duration": [1]}), "unknown", None)


if __name__ == "__main__":
    unittest.main()
