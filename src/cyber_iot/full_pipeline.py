"""Orchestration traçable depuis un CSV brut jusqu'au registre MLflow isolé."""

import importlib.metadata
import json
import os
import platform
import shutil
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import joblib
import mlflow
import mlflow.pyfunc
import numpy as np
import pandas as pd
from mlflow.models import infer_signature
from mlflow.tracking import MlflowClient

from cyber_iot.artifacts import digest
from cyber_iot.lifecycle import serving_sample
from cyber_iot.tracking_model import IntrusionDetector
from cyber_iot.training import build_model, choose_threshold, metrics, partition, prepare, selection_key

ROOT = Path(__file__).resolve().parents[2]


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    pending = path.with_suffix(path.suffix + ".tmp")
    pending.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    pending.replace(path)


def execute(work, evidence, policy, fetch, audit_data, source_csv=None):
    """Tous les artefacts et la base sont propres à cette exécution, sans reprise implicite."""
    if work.exists() or evidence.exists():
        raise FileExistsError("Réalisation existante : choisir un nouvel identifiant")
    work.mkdir(parents=True)
    evidence.mkdir(parents=True)
    state = {"success": False, "scope": "isolated_raw_to_registry", "steps": [],
             "test_partition_evaluated": False, "production_model_replaced": False,
             "initial_state": {"raw_data_present": False, "model_present": False, "mlflow_database_present": False}}
    save(evidence / "status.json", state)
    save(evidence / "policy.json", policy)
    os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")
    previous_tracking = mlflow.get_tracking_uri()

    @contextmanager
    def step(name):
        item = {"name": name, "started_at_utc": datetime.now(timezone.utc).isoformat(), "status": "running"}
        state["steps"].append(item)
        save(evidence / "status.json", state)
        print("Étape :", name, flush=True)
        started = time.perf_counter()
        try:
            yield
            item["status"] = "success"
        except Exception as exc:
            item.update(status="failed", error_type=type(exc).__name__)
            raise
        finally:
            item.update(seconds=time.perf_counter() - started, completed_at_utc=datetime.now(timezone.utc).isoformat())
            with (evidence / "events.jsonl").open("a", encoding="utf-8") as stream:
                stream.write(json.dumps({"timestamp_utc": item["completed_at_utc"], "level": "INFO" if item["status"] == "success" else "ERROR",
                                         "component": "full_pipeline", "event": name, "status": item["status"]}) + "\n")
            save(evidence / "status.json", state)

    try:
        with step("source_brute_et_empreinte"):
            raw_dir = work / "data/raw"
            if source_csv is None:
                raw_path = fetch(raw_dir)
                state["source_mode"] = "public_download"
            else:
                raw_dir.mkdir(parents=True)
                raw_path = raw_dir / "RT_IOT2022.csv"
                shutil.copyfile(source_csv, raw_path)
                state["source_mode"] = "verified_local_csv"
            if digest(raw_path) != policy["expected_csv_sha256"]:
                raise ValueError("CSV différent de la source figée")
        with step("audit_et_preparation"):
            audit = audit_data(raw_path)
            save(evidence / "data_audit.json", audit)
            clean, features, _, preparation = prepare(pd.read_csv(raw_path))
            if len(features) != policy["expected_feature_count"]:
                raise ValueError("Nombre de variables différent du contrat")
            parts = partition(clean)
            split_info = {name: {"rows": len(frame), "binary_counts": {str(k): int(v) for k, v in frame.target.value_counts().items()}}
                          for name, frame in parts.items()}
            # Le test est réservé par la séparation, sans export ni prédiction.
            for name in ["train", "validation"]:
                target = work / f"data/processed/{name}.csv"
                target.parent.mkdir(parents=True, exist_ok=True)
                parts[name][features + ["target", "family", "group_id"]].to_csv(target, index=False)
                split_info[name]["csv_sha256"] = digest(target)
            save(evidence / "preparation.json", preparation | {"partitions": split_info, "overlapping_groups": 0,
                                                              "test_exported": False, "test_evaluated": False})
            train, validation = parts["train"], parts["validation"]
            del parts
        with step("initialisation_du_suivi"):
            tracking_uri = f"sqlite:///{(work / 'mlflow.db').as_posix()}"
            mlflow.set_tracking_uri(tracking_uri)
            client = MlflowClient()
            experiment_id = client.create_experiment("Cyber-IoT - pipeline complet", artifact_location=(work / "artifacts").as_uri())
            versions = {name: importlib.metadata.version(name) for name in ["mlflow", "numpy", "pandas", "scipy", "scikit-learn", "joblib", "cloudpickle"]}
            sources = [ROOT / "Dockerfile", ROOT / "requirements-docker-lock.txt", ROOT / "configs/pipeline.json",
                       ROOT / "scripts/run_full_pipeline.py", ROOT / "scripts/run_pipeline.ps1", ROOT / "scripts/data_pipeline.py",
                       *sorted((ROOT / "src/cyber_iot").glob("*.py"))]
            lineage = {"raw_csv_sha256": digest(raw_path), "python": platform.python_version(), "packages": versions,
                       "sources": {path.relative_to(ROOT).as_posix(): digest(path) for path in sources}}
            save(evidence / "provenance.json", lineage)
        with mlflow.start_run(experiment_id=experiment_id, run_name=work.name) as parent:
            mlflow.set_tags({"origin": "raw_to_registry_actual_training", "policy_id": policy["policy_id"],
                             "final_test_evaluated": "false", "deployment_scope": "isolated_registry"})
            mlflow.log_dict(policy, "evidence/policy.json")
            mlflow.log_dict(lineage, "evidence/provenance.json")
            mlflow.log_artifact(str(evidence / "preparation.json"), "evidence")
            for path in sources:
                mlflow.log_artifact(str(path), (Path("source") / path.relative_to(ROOT).parent).as_posix())
            records, models = [], {}
            with step("entrainement_et_evaluation_validation"):
                for candidate in policy["candidates"]:
                    family, parameter = candidate["family"], candidate["parameter"]
                    name = f"{family}_{parameter}"
                    with mlflow.start_run(run_name=name, nested=True, experiment_id=experiment_id) as child:
                        model = build_model(features, train, family, parameter)
                        if "n_estimators" in candidate:
                            model.set_params(model__n_estimators=candidate["n_estimators"])
                        started = time.perf_counter()
                        model.fit(train[features], train.target)
                        fit_seconds = time.perf_counter() - started
                        scores = model.predict_proba(validation[features])[:, 1]
                        threshold = choose_threshold(validation.target, scores, policy["max_validation_fpr"])
                        record = {"name": name, "family": family, "parameter": parameter, "run_id": child.info.run_id,
                                  "fit_seconds": fit_seconds, "validation": metrics(validation.target, scores, threshold),
                                  "train": metrics(train.target, model.predict_proba(train[features])[:, 1], threshold)}
                        if record["validation"]["false_positive_rate"] > policy["max_validation_fpr"]:
                            raise ValueError("Contrainte de fausses alertes non satisfaite")
                        mlflow.log_params({"family": family, "parameter": str(parameter), "seed": 42,
                                           "decision_threshold": threshold, "feature_count": len(features),
                                           "train_rows": len(train), "validation_rows": len(validation)})
                        mlflow.log_dict({key: repr(value) for key, value in model.get_params(deep=True).items()}, "evidence/estimator_parameters.json")
                        for subset in ["train", "validation"]:
                            mlflow.log_metrics({f"{subset}_{key}": value for key, value in record[subset].items() if isinstance(value, (int, float))})
                        mlflow.log_metric("fit_seconds", fit_seconds)
                        mlflow.log_dict(record, "evidence/comparison.json")
                        models[name], records = model, [*records, record]
            with step("selection_et_sauvegarde"):
                selected = max(records, key=selection_key)
                threshold = selected["validation"]["threshold"]
                model_path = work / "models/selected.joblib"
                model_path.parent.mkdir()
                bundle = {"pipeline": models[selected["name"]], "features": features, "threshold": threshold,
                          "classes": {0: "normal", 1: "suspect"}, "selected_candidate": selected["name"]}
                joblib.dump(bundle, model_path, compress=3)
                categorical = train[features].select_dtypes(exclude="number").columns.tolist()
                sample = serving_sample(train.iloc[:20], features, categorical)
                wrapper = IntrusionDetector()
                wrapper.load_context(SimpleNamespace(artifacts={"bundle": str(model_path)}))
                expected = wrapper.predict(None, sample)
                mlflow.log_param("selected_candidate", selected["name"])
                mlflow.log_param("decision_threshold", threshold)
                mlflow.log_metrics({f"selected_validation_{key}": value for key, value in selected["validation"].items() if isinstance(value, (int, float))})
            with step("enregistrement_et_rechargement_registry"):
                info = mlflow.pyfunc.log_model(name="detector", python_model=IntrusionDetector(), artifacts={"bundle": str(model_path)},
                    code_paths=[str(ROOT / "src/cyber_iot")], input_example=sample.iloc[:3], signature=infer_signature(sample, expected),
                    pip_requirements=[f"{name}=={value}" for name, value in versions.items()],
                    metadata={"source_model_sha256": digest(model_path), "decision_threshold": threshold})
                version = mlflow.register_model(info.model_uri, policy["model_name"])
                uri = f"models:/{policy['model_name']}/{version.version}"
                loaded = mlflow.pyfunc.load_model(uri)
                observed = loaded.predict(sample)
                np.testing.assert_allclose(observed.attack_score, expected.attack_score, atol=1e-12, rtol=0)
                np.testing.assert_array_equal(observed.prediction, expected.prediction)
                client.set_model_version_tag(policy["model_name"], version.version, "source_model_sha256", digest(model_path))
                client.set_registered_model_alias(policy["model_name"], "candidate", version.version)
                result = {"success": True, "completed_at_utc": datetime.now(timezone.utc).isoformat(),
                          "parent_run_id": parent.info.run_id, "experiment_id": experiment_id, "model_name": policy["model_name"],
                          "model_version": str(version.version), "model_uri": uri, "source_model_sha256": digest(model_path),
                          "selected_candidate": selected["name"], "decision_threshold": threshold, "candidates": records,
                          "registry_reload_predictions_match": True, "reference_rows": len(sample),
                          "test_partition_evaluated": False, "production_model_replaced": False,
                          "tracking_database": "mlflow.db", "artifact_directory": "artifacts/"}
                save(evidence / "results.json", result)
                mlflow.log_dict(result, "evidence/results.json")
                for filename in ["data_audit.json", "policy.json", "preparation.json", "provenance.json", "results.json"]:
                    shutil.copyfile(evidence / filename, work / filename)
        state.update(success=True, completed_at_utc=datetime.now(timezone.utc).isoformat())
        save(evidence / "status.json", state)
        print("Pipeline terminé :", uri, flush=True)
        return result
    finally:
        mlflow.set_tracking_uri(previous_tracking)
