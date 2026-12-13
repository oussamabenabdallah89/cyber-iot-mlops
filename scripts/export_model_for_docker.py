"""Exporter la version précise du registre et vérifier son inférence portable."""

import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import mlflow
import mlflow.artifacts
import numpy as np
import pandas as pd
from mlflow.tracking import MlflowClient
from cyber_iot.api import CONFIG, load_model_directory
from cyber_iot.deployment import normalize_export


def file_hashes(directory):
    return {path.relative_to(directory).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(directory.rglob("*")) if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc"}


def main():
    mlflow.set_tracking_uri(f"sqlite:///{(ROOT / 'runtime/mlflow.db').as_posix()}")
    client = MlflowClient()
    name, version = CONFIG["model_name"], CONFIG["model_version"]
    registered = client.get_model_version(name, version)
    if registered.status != "READY" or registered.tags.get("source_model_sha256") != CONFIG["source_model_sha256"]:
        raise ValueError("Version du registre non conforme")
    uri = f"models:/{name}/{version}"
    source = Path(mlflow.artifacts.download_artifacts(artifact_uri=uri)).resolve()
    source_detector = load_model_directory(source, "mlflow_registry")
    destination = ROOT / "deployment/model"
    manifest_path = ROOT / "deployment/manifest.json"
    if destination.exists():
        if not manifest_path.exists():
            raise ValueError("Export incomplet existant : ne pas le réutiliser")
        previous = json.loads(manifest_path.read_text(encoding="utf-8"))
        if previous["source_model_uri"] != uri or previous["files_sha256"] != file_hashes(destination):
            raise ValueError("L'export existant ne correspond pas à son manifeste")
    else:
        destination.parent.mkdir(exist_ok=True)
        shutil.copytree(source, destination, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    normalize_export(destination, uri)
    exported = load_model_directory(destination, "mlflow_registry_export")
    reference = json.loads((ROOT / "reports/mlflow/reference_predictions.json").read_text(encoding="utf-8"))
    sample = pd.DataFrame(reference["inputs"])
    predictions = exported.model.predict(sample)
    np.testing.assert_allclose(predictions.attack_score, reference["scores"], atol=1e-12, rtol=0)
    np.testing.assert_array_equal(predictions.prediction, reference["predictions"])
    assert source_detector.threshold == exported.threshold
    manifest = {
        "source_model_uri": uri, "source_model_name": name, "source_model_version": version,
        "source_model_sha256": CONFIG["source_model_sha256"],
        "decision_threshold": exported.threshold, "feature_count": len(CONFIG["features"]),
        "reference_rows_checked": len(sample), "reference_predictions_match": True,
        "metadata_adaptations": ["relative_artifact_paths_posix", "original_tracking_references_removed", "source_version_preserved_in_manifest"],
        "files_sha256": file_hashes(destination),
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    proof_dir = ROOT / "reports/docker"
    proof_dir.mkdir(exist_ok=True)
    shutil.copyfile(manifest_path, proof_dir / "model_export.json")
    print("Version exportée et vérifiée :", uri)
    print("Export portable :", destination)


if __name__ == "__main__":
    main()
