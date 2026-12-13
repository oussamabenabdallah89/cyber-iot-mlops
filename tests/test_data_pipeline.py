"""Tests locaux sur de petits exemples ; aucun accès réseau."""

import importlib.util
import tempfile
import unittest
import zipfile
from pathlib import Path

spec = importlib.util.spec_from_file_location("data_pipeline", Path(__file__).resolve().parents[1] / "scripts" / "data_pipeline.py")
pipeline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pipeline)


class DataContractTests(unittest.TestCase):
    def run_audit(self, contents):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.csv"
            path.write_text(contents, encoding="utf-8")
            return pipeline.audit(path)

    def test_unknown_label_is_rejected(self):
        with self.assertRaises(ValueError):
            pipeline.binary_label("nouvel_appareil_inconnu")

    def test_index_does_not_hide_duplicates_or_label_conflicts(self):
        result = self.run_audit(",flow_duration,Attack_type\n0,1,MQTT_Publish\n1,1,MQTT_Publish\n2,1,DOS_SYN_Hping\n")
        self.assertEqual(result["duplicate_rows_excluding_index"], 1)
        self.assertEqual(result["feature_groups_with_conflicting_labels"], 1)
        self.assertEqual(result["binary_counts"], {"normal": 2, "attack": 1})

    def test_missing_and_infinite_values_are_reported(self):
        result = self.run_audit("duration,rate,Attack_type\n,inf,MQTT_Publish\n")
        self.assertEqual(result["missing_by_column"], {"duration": 1})
        self.assertEqual(result["nonfinite_by_column"], {"rate": 1})

    def test_target_and_nonempty_data_are_required(self):
        for contents in ["duration\n1\n", "duration,Attack_type\n"]:
            with self.subTest(contents=contents), self.assertRaises(ValueError):
                self.run_audit(contents)

    def test_malformed_row_is_rejected(self):
        with self.assertRaises(ValueError):
            self.run_audit("duration,Attack_type\n1,MQTT_Publish,extra\n")

    def test_official_archive_member_without_extension_is_supported(self):
        with tempfile.TemporaryDirectory() as directory:
            raw = Path(directory)
            contents = b"duration,Attack_type\n1,MQTT_Publish\n"
            with zipfile.ZipFile(raw / "rt-iot2022.zip", "w") as archive:
                archive.writestr("RT_IOT2022", contents)
            csv_path = pipeline.download(raw)
            self.assertEqual(csv_path.read_bytes(), contents)
            manifest_before = (raw / "manifest.json").read_bytes()
            pipeline.download(raw)
            self.assertEqual((raw / "manifest.json").read_bytes(), manifest_before)


if __name__ == "__main__":
    unittest.main()
