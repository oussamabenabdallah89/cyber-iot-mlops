"""Chargement portable : provenance, intégrité et absence de dépendance au registre."""

import hashlib
import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
HAS_API = all(importlib.util.find_spec(name) for name in ["fastapi", "mlflow"])
if HAS_API:
    import yaml
    from cyber_iot.api import CONFIG, load_model_directory, load_registry_model
    from cyber_iot.deployment import normalize_export


@unittest.skipUnless(HAS_API, "À exécuter dans .venv-mlflow")
class PortableModelTests(unittest.TestCase):
    def test_windows_paths_and_tracking_references_are_made_portable(self):
        description = self.description("artifacts\\bundle.joblib").__dict__
        description.update({"artifact_path": "file:///C:/original", "model_id": "old-id", "run_id": "old-run", "metadata": {"source_model_sha256": "original-sha"}})
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "MLmodel").write_text(yaml.safe_dump(description), encoding="utf-8")
            normalize_export(root, "models:/detector/1")
            first = (root / "MLmodel").read_bytes()
            normalize_export(root, "models:/detector/1")
            self.assertEqual(first, (root / "MLmodel").read_bytes())
            result = yaml.safe_load(first)
            self.assertNotIn("model_id", result)
            self.assertNotIn("artifact_path", result)
            self.assertEqual(result["flavors"]["python_function"]["artifacts"]["bundle"]["path"], "artifacts/bundle.joblib")
            self.assertEqual(result["metadata"]["source_model_sha256"], "original-sha")

    def description(self, path="artifacts/bundle.joblib"):
        return SimpleNamespace(flavors={"python_function": {"artifacts": {"bundle": {"path": path}}}})

    def test_export_mode_does_not_require_registry_connection(self):
        with patch.dict(os.environ, {"MODEL_ARTIFACT_DIR": "/portable/model"}), patch("cyber_iot.api.load_model_directory", return_value="loaded") as load, patch("mlflow.tracking.MlflowClient", side_effect=AssertionError("Registry must not be contacted")):
            self.assertEqual(load_registry_model(), "loaded")
            load.assert_called_once_with(Path("/portable/model"), "mlflow_registry_export")

    def test_corrupted_model_is_rejected_before_deserialization(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "artifacts").mkdir()
            (root / "artifacts/bundle.joblib").write_bytes(b"corrupted")
            with patch("mlflow.models.Model.load", return_value=self.description()), patch("mlflow.pyfunc.load_model") as deserialize:
                with self.assertRaisesRegex(ValueError, "Empreinte"):
                    load_model_directory(root, "mlflow_registry_export")
                deserialize.assert_not_called()

    def test_path_outside_export_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory, patch("mlflow.models.Model.load", return_value=self.description("../outside.joblib")), patch("mlflow.pyfunc.load_model") as deserialize:
            with self.assertRaisesRegex(ValueError, "hors"):
                load_model_directory(Path(directory), "mlflow_registry_export")
            deserialize.assert_not_called()

    def test_schema_mismatch_is_rejected_after_integrity_check(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "artifacts").mkdir()
            contents = b"test-model-content"
            (root / "artifacts/bundle.joblib").write_bytes(contents)
            model = SimpleNamespace(unwrap_python_model=lambda: SimpleNamespace(bundle={"features": ["wrong"], "threshold": CONFIG["decision_threshold"]}))
            with patch.dict(CONFIG, {"source_model_sha256": hashlib.sha256(contents).hexdigest()}), patch("mlflow.models.Model.load", return_value=self.description()), patch("mlflow.pyfunc.load_model", return_value=model):
                with self.assertRaisesRegex(ValueError, "Schéma"):
                    load_model_directory(root, "mlflow_registry_export")


if __name__ == "__main__":
    unittest.main()
