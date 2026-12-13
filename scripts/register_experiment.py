"""Importer les résultats historiques dans MLflow puis vérifier le modèle enregistré."""

import hashlib
import importlib.metadata
import json
import os
import sys
from pathlib import Path

# La démonstration utilise uniquement le suivi local du projet.
os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import mlflow
import mlflow.pyfunc
import numpy as np
import pandas as pd
from mlflow.models import infer_signature
from mlflow.tracking import MlflowClient

from cyber_iot.tracking_model import IntrusionDetector

ROOT = Path(__file__).resolve().parents[1]
EXPERIMENT = "Cyber-IoT - detection et fausses alertes"
MODEL_NAME = "cyber-iot-detector"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def metric_values(record):
    return {key: value for key, value in record.items() if isinstance(value, (float, int)) and key not in {"threshold", "rows"}}


def main():
    evidence = ROOT / "reports/experimentation_01"
    result_path = evidence / "results.json"
    result = json.loads(result_path.read_text(encoding="utf-8"))
    preparation = json.loads((evidence / "preparation.json").read_text(encoding="utf-8"))
    model_path = ROOT / result["model_path"]
    if sha(model_path) != result["model_sha256"] or sha(evidence / "training_source.py.txt") != result["training_code_sha256"]:
        raise ValueError("Les empreintes du modèle ou du code d'origine ne correspondent pas")
    reference = json.loads((ROOT / "reports/mlflow/reference_predictions.json").read_text(encoding="utf-8"))
    if reference["model_sha256"] != result["model_sha256"]:
        raise ValueError("La référence d'inférence provient d'un autre modèle")
    frame = pd.DataFrame(reference["inputs"])
    runtime = ROOT / "runtime"
    runtime.mkdir(exist_ok=True)
    tracking_uri = f"sqlite:///{(runtime / 'mlflow.db').as_posix()}"
    mlflow.set_tracking_uri(tracking_uri)
    client = MlflowClient()
    experiment = client.get_experiment_by_name(EXPERIMENT)
    if experiment is None:
        experiment_id = client.create_experiment(EXPERIMENT, artifact_location=(runtime / "artifacts").as_uri())
    else:
        experiment_id = experiment.experiment_id
    import_key = sha(result_path)
    runs = {}
    selected_run = None
    model_uri = None
    for candidate in result["candidates"]:
        name = candidate["name"]
        previous = client.search_runs([experiment_id], filter_string=f"tags.import_key = '{import_key}' AND tags.candidate = '{name}' AND attributes.status = 'FINISHED'")
        if previous:
            run = previous[0]
            runs[name] = run.info.run_id
            if name == result["selected_candidate"]:
                selected_run = run.info.run_id
                model_uri = run.data.tags.get("registered_artifact_uri")
            continue
        with mlflow.start_run(experiment_id=experiment_id, run_name=name) as active:
            run_id = active.info.run_id
            runs[name] = run_id
            mlflow.set_tags({
                "import_key": import_key, "candidate": name, "origin": "historical_import",
                "original_experiment": "experimentation_01", "dataset_sha256": result["dataset_sha256"],
                "training_code_sha256": result["training_code_sha256"],
                "mlflow.note.content": "Import des résultats mesurés avant MLflow. Les dates de ces runs correspondent à l'import. Aucun réentraînement ni nouveau test final.",
            })
            mlflow.log_params({
                "family": candidate["family"], "seed": result["seed"],
                "feature_count": preparation["feature_count"], "train_rows": preparation["partitions"]["train"]["rows"],
                "validation_rows": preparation["partitions"]["validation"]["rows"],
                "class_weight": "balanced" if candidate["family"] == "logistic_regression" else "balanced_subsample",
                "C" if candidate["family"] == "logistic_regression" else "max_depth": candidate["parameter"] if candidate["parameter"] is not None else "None",
                "decision_threshold": candidate["validation"]["threshold"],
                "validation_fpr_limit": result["validation_fpr_limit"],
                "original_pandas_version": result["package_versions"]["pandas"],
            })
            if candidate["family"] == "random_forest":
                mlflow.log_params({"n_estimators": 150, "min_samples_leaf": 2})
            else:
                mlflow.log_params({"solver": "liblinear", "max_iter": 2000, "numeric_transform": "log1p_then_standard_scaler"})
            for subset in ["train", "validation"]:
                mlflow.log_metrics({f"{subset}_{key}": value for key, value in metric_values(candidate[subset]).items()})
            mlflow.log_metric("original_fit_seconds", candidate["fit_seconds"])
            mlflow.log_dict(candidate, "evidence/candidate.json")
            for filename in ["results.json", "preparation.json", "rapport.md", "interpretation.md", "training_source.py.txt"]:
                mlflow.log_artifact(str(evidence / filename), artifact_path="evidence")
            mlflow.log_artifact(str(ROOT / "requirements-lock.txt"), artifact_path="evidence/original_environment")
            if name == result["selected_candidate"]:
                selected_run = run_id
                mlflow.log_metrics({f"test_{key}": value for key, value in metric_values(result["test"]).items()})
                mlflow.set_tag("selected_on", "validation_only")
                wrapper = IntrusionDetector()
                from types import SimpleNamespace
                wrapper.load_context(SimpleNamespace(artifacts={"bundle": str(model_path)}))
                expected = wrapper.predict(None, frame)
                np.testing.assert_allclose(expected.attack_score, reference["scores"], atol=1e-12, rtol=0)
                np.testing.assert_array_equal(expected.prediction, reference["predictions"])
                signature = infer_signature(frame, expected)
                info = mlflow.pyfunc.log_model(
                    name="detector", python_model=IntrusionDetector(),
                    artifacts={"bundle": str(model_path)},
                    code_paths=[str(ROOT / "src/cyber_iot")],
                    signature=signature, input_example=frame.iloc[:3],
                    pip_requirements=[f"{package}=={importlib.metadata.version(package)}" for package in ["mlflow", "numpy", "pandas", "scipy", "scikit-learn", "joblib", "cloudpickle"]],
                    metadata={"decision_threshold": candidate["validation"]["threshold"], "source_model_sha256": result["model_sha256"]},
                )
                model_uri = info.model_uri
                mlflow.set_tag("registered_artifact_uri", model_uri)
                mlflow.log_artifact(str(ROOT / "reports/mlflow/reference_predictions.json"), artifact_path="evidence")
    if selected_run is None or model_uri is None:
        raise ValueError("Le run sélectionné ne contient pas de modèle MLflow")
    existing_versions = client.search_model_versions(f"name = '{MODEL_NAME}'")
    matching = [version for version in existing_versions if version.run_id == selected_run]
    if matching:
        version = matching[0]
    else:
        version = mlflow.register_model(model_uri, MODEL_NAME)
    version_uri = f"models:/{MODEL_NAME}/{version.version}"
    loaded = mlflow.pyfunc.load_model(version_uri)
    prediction = loaded.predict(frame)
    np.testing.assert_allclose(prediction.attack_score, reference["scores"], atol=1e-12, rtol=0)
    np.testing.assert_array_equal(prediction.prediction, reference["predictions"])
    client.set_model_version_tag(MODEL_NAME, version.version, "source_model_sha256", result["model_sha256"])
    client.set_model_version_tag(MODEL_NAME, version.version, "inference_check", "20_training_rows_identical")
    client.update_model_version(MODEL_NAME, version.version, description="Random Forest sélectionnée sur validation. Prétraitement, 81 variables et seuil de décision inclus. Prédictions vérifiées contre l'environnement initial sur 20 exemples de train. Résultats de laboratoire ; pas encore déployé comme API.")
    # Alias de candidature locale ; aucun statut de production n'est revendiqué.
    client.set_registered_model_alias(MODEL_NAME, "candidate", version.version)
    receipt = {
        "tracking_uri": tracking_uri, "ui_url": "http://127.0.0.1:5055",
        "experiment_id": experiment_id, "experiment_name": EXPERIMENT,
        "runs": runs, "run_count_for_this_import": len(runs),
        "selected_run_id": selected_run, "registered_model": MODEL_NAME,
        "version": version.version, "alias": "candidate", "model_uri": version_uri,
        "model_source_sha256": result["model_sha256"], "import_results_sha256": import_key,
        "reference_predictions_match": True, "reference_rows": len(frame),
        "origin": "historical_import_no_retraining_no_new_test",
    }
    path = ROOT / "reports/mlflow/registration.json"
    path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
