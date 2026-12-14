"""Pipeline complet sur fixture : vrai tracking, registre et échecs bloquants."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

import pandas as pd
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from cyber_iot.artifacts import digest
from cyber_iot.full_pipeline import execute
from data_pipeline import audit


class FullPipelineTests(unittest.TestCase):
    def run_isolated(self, root, source, policy):
        # Un processus séparé libère aussi les connexions SQLite mises en cache par MLflow sous Windows.
        policy_path = root / "policy.json"
        policy_path.write_text(json.dumps(policy), encoding="utf-8")
        code = '''
import sys,json
from pathlib import Path
sys.path[:0]=[str(Path.cwd()/'src'),str(Path.cwd()/'scripts')]
from cyber_iot.full_pipeline import execute
from data_pipeline import audit
from mlflow.tracking import MlflowClient
root=Path(sys.argv[1]); source=Path(sys.argv[2])
policy=json.loads((root/'policy.json').read_text())
def no_network(_): raise AssertionError('unexpected download')
try:
    result=execute(root/'work',root/'proof',policy,no_network,audit,source_csv=source)
except ValueError:
    client=MlflowClient(tracking_uri=f"sqlite:///{(root/'work/mlflow.db').as_posix()}")
    assert client.search_model_versions()==[]
    raise
client=MlflowClient(tracking_uri=f"sqlite:///{(root/'work/mlflow.db').as_posix()}")
runs=client.search_runs([result['experiment_id']])
assert len(runs)==3 and all(run.info.status=='FINISHED' for run in runs)
assert str(client.get_model_version_by_alias('fixture-detector','candidate').version)==result['model_version']
'''
        return subprocess.run([sys.executable, "-c", code, str(root), str(source)], cwd=ROOT,
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)

    def fixture(self, root):
        source = root / "fixture.csv"
        pd.DataFrame({"flow_duration": range(1, 201), "proto": ["tcp", "udp"] * 100,
                      "Attack_type": ["MQTT_Publish"] * 100 + ["DOS_SYN_Hping"] * 100}).to_csv(source, index=False)
        policy = {"policy_id": "fixture", "expected_csv_sha256": digest(source), "expected_feature_count": 2,
                  "max_validation_fpr": 0.01, "model_name": "fixture-detector",
                  "candidates": [{"family": "logistic_regression", "parameter": 1.0},
                                 {"family": "random_forest", "parameter": 3, "n_estimators": 4}]}
        return source, policy

    def test_csv_to_actual_registry_and_refusal_to_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, policy = self.fixture(root)
            work, evidence = root / "work", root / "proof"
            fetch = Mock(side_effect=AssertionError("Aucun téléchargement dans un test logiciel"))
            process = self.run_isolated(root, source, policy)
            self.assertEqual(process.returncode, 0, process.stderr)
            result = json.loads((evidence / "results.json").read_text(encoding="utf-8"))
            self.assertTrue(result["success"])
            self.assertTrue(result["registry_reload_predictions_match"])
            self.assertFalse(result["test_partition_evaluated"])
            self.assertEqual(len(result["candidates"]), 2)
            self.assertFalse((work / "data/processed/test.csv").exists())
            self.assertEqual(result["source_model_sha256"], digest(work / "models/selected.joblib"))
            status = json.loads((evidence / "status.json").read_text(encoding="utf-8"))
            self.assertEqual(len(status["steps"]), 6)
            self.assertTrue(all(step["status"] == "success" for step in status["steps"]))
            self.assertFalse(any(status["initial_state"].values()))
            before = digest(evidence / "results.json")
            with self.assertRaises(FileExistsError):
                execute(work, evidence, policy, fetch, audit, source_csv=source)
            self.assertEqual(before, digest(evidence / "results.json"))
            fetch.assert_not_called()

    def test_wrong_hash_stops_before_audit_and_registry(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, policy = self.fixture(root)
            policy["expected_csv_sha256"] = "0" * 64
            audit_data = Mock()
            with self.assertRaisesRegex(ValueError, "source figée"):
                execute(root / "work", root / "proof", policy, Mock(), audit_data, source_csv=source)
            self.assertFalse((root / "work/mlflow.db").exists())
            audit_data.assert_not_called()
            state = json.loads((root / "proof/status.json").read_text(encoding="utf-8"))
            self.assertFalse(state["success"])
            self.assertEqual(state["steps"][-1]["status"], "failed")

    def test_failed_fit_is_not_registered_or_reported_as_success(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, policy = self.fixture(root)
            policy["candidates"] = [{"family": "unsupported", "parameter": None}]
            evidence = root / "proof"
            process = self.run_isolated(root, source, policy)
            self.assertNotEqual(process.returncode, 0)
            self.assertIn("Famille inconnue", process.stderr)
            state = json.loads((evidence / "status.json").read_text(encoding="utf-8"))
            self.assertFalse(state["success"])
            self.assertEqual(state["steps"][-1]["status"], "failed")
            self.assertFalse((evidence / "results.json").exists())
