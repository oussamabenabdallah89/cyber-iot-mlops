"""Réentraîner un candidat tracé dans MLflow, sans lire le test final."""

import argparse
import hashlib
import importlib.metadata
import json
import logging
import os
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import joblib
import mlflow
import mlflow.pyfunc
import numpy as np
import pandas as pd
from mlflow.models import infer_signature
from mlflow.tracking import MlflowClient

from cyber_iot.drift import feature_view
from cyber_iot.lifecycle import assess_candidate, protocol_weights, serving_sample
from cyber_iot.tracking_model import IntrusionDetector
from cyber_iot.training import build_model, choose_threshold, metrics


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "reports/retraining/run_01")
    args = parser.parse_args()
    output = args.output.resolve()
    model_path = ROOT / f"models/retraining_{output.name}.joblib"
    if not output.is_relative_to(ROOT / "reports/retraining") or output.exists() or model_path.exists():
        raise ValueError("Choisir un nouveau dossier dans reports/retraining, sans artefact existant")
    policy_path = ROOT / "configs/retraining.json"
    policy = json.loads(policy_path.read_text(encoding="utf-8"))
    config = json.loads((ROOT / "configs/serving.json").read_text(encoding="utf-8"))
    preparation = json.loads((ROOT / "reports/experimentation_01/preparation.json").read_text(encoding="utf-8"))
    drift = json.loads((ROOT / "reports/drift/run_01/summary.json").read_text(encoding="utf-8"))
    paths = {name: ROOT / f"data/processed/experimentation_01/{name}.csv" for name in ["train", "validation"]}
    for name, path in paths.items():
        if sha(path) != preparation["partitions"][name]["csv_sha256"]:
            raise ValueError(f"Partition {name} différente de la référence figée")
    paths["simulation"] = (ROOT / drift["simulation_file"]["path"]).resolve()
    if not paths["simulation"].is_relative_to(ROOT / "data/drift") or sha(paths["simulation"]) != drift["simulation_file"]["sha256"]:
        raise ValueError("Scénario simulé différent de celui de la dérive")
    frames = {name: pd.read_csv(path, dtype={"group_id": str}) for name, path in paths.items()}
    train, validation = frames["train"], frames["validation"]
    features, categories = config["features"], config["categorical_features"]
    for frame in frames.values():
        feature_view(frame, features, categories)
        if set(frame.target.unique()) != {0, 1}:
            raise ValueError("Étiquettes binaires invalides")
    if (not train.group_id.is_unique or not validation.group_id.is_unique
            or set(train.group_id) & set(validation.group_id)
            or not set(frames["simulation"].group_id) <= set(validation.group_id)):
        raise ValueError("Chevauchement ou origine invalide des groupes")
    baseline_path = ROOT / "models/experimentation_01.joblib"
    if sha(baseline_path) != config["source_model_sha256"]:
        raise ValueError("Modèle de référence modifié")
    baseline = joblib.load(baseline_path)
    if baseline["features"] != features or baseline["threshold"] != config["decision_threshold"]:
        raise ValueError("Contrat du modèle de référence incohérent")
    tracking_uri = f"sqlite:///{(ROOT / 'runtime/mlflow.db').as_posix()}"
    mlflow.set_tracking_uri(tracking_uri)
    client = MlflowClient()
    previous = client.get_model_version(config["model_name"], config["model_version"])
    if previous.status != "READY" or previous.tags.get("source_model_sha256") != config["source_model_sha256"]:
        raise ValueError("Version de référence absente ou différente dans le registre")
    experiment_name = "Cyber-IoT - reentrainement trace"
    experiment = client.get_experiment_by_name(experiment_name)
    experiment_id = experiment.experiment_id if experiment else client.create_experiment(
        experiment_name, artifact_location=(ROOT / "runtime/artifacts/retraining").as_uri())
    output.mkdir(parents=True)
    save(output / "policy.json", policy)
    sources = [Path(__file__), ROOT / "src/cyber_iot/lifecycle.py", ROOT / "src/cyber_iot/training.py",
               ROOT / "src/cyber_iot/tracking_model.py", ROOT / "configs/serving.json", policy_path,
               ROOT / "requirements-mlflow-lock.txt"]
    provenance = {"inputs": {name: {"path": path.relative_to(ROOT).as_posix(), "sha256": sha(path)} for name, path in paths.items()},
                  "sources": {path.relative_to(ROOT).as_posix(): sha(path) for path in sources},
                  "final_test_used": False, "train_validation_overlap": 0, "simulation_derived_from_validation": True,
                  "python": platform.python_version(),
                  "packages": {name: importlib.metadata.version(name) for name in ["mlflow", "numpy", "pandas", "scipy", "scikit-learn", "joblib", "cloudpickle"]}}
    save(output / "provenance.json", provenance)
    handler = logging.FileHandler(output / "events.jsonl", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(message)s"))
    log = logging.getLogger("cyber_iot.retraining")
    log.setLevel(logging.INFO)
    log.addHandler(handler)

    def event(name, **context):
        log.info(json.dumps({"timestamp_utc": datetime.now(timezone.utc).isoformat(), "level": "INFO",
                             "component": "retraining", "event": name, **context}))

    try:
        with mlflow.start_run(experiment_id=experiment_id, run_name=f"weighted_udp_{output.name}") as active:
            run_id = active.info.run_id
            mlflow.set_tags({"origin": "actual_retraining", "policy_id": policy["policy_id"],
                             "parent_model_version": config["model_version"], "test_partition_used": "false",
                             "mlflow.note.content": "Réentraînement réel sur train pondéré. Validation historique déjà utilisée, non indépendante. Aucun nouveau test final ni promotion automatique."})
            mlflow.log_params({**policy["candidate"], "max_depth": str(policy["candidate"]["max_depth"]),
                               "weight_protocol": policy["training_reweighting"]["protocol"],
                               "weight_target_share": policy["training_reweighting"]["target_share"],
                               "threshold_max_fpr": policy["threshold_max_fpr"], "train_rows": len(train),
                               "validation_rows": len(validation), "feature_count": len(features)})
            mlflow.log_dict(policy, "evidence/policy.json")
            mlflow.log_dict(provenance, "evidence/provenance.json")
            for source in sources:
                mlflow.log_artifact(str(source), artifact_path="evidence/source")
            weights = protocol_weights(train, **policy["training_reweighting"])
            model = build_model(features, train, "random_forest", policy["candidate"]["max_depth"])
            model.set_params(**{f"model__{key}": value for key, value in policy["candidate"].items() if key != "family"})
            event("training_started", run_id=run_id, rows=len(train))
            print("Réentraînement réel démarré :", run_id, flush=True)
            start = time.perf_counter()
            model.fit(train[features], train.target, model__sample_weight=weights)
            fit_seconds = time.perf_counter() - start
            threshold = choose_threshold(validation.target, model.predict_proba(validation[features])[:, 1], policy["threshold_max_fpr"])
            compared = {"baseline": {}, "candidate": {}}
            for scenario in ["validation", "simulation"]:
                frame = frames[scenario]
                compared["baseline"][scenario] = metrics(frame.target, baseline["pipeline"].predict_proba(frame[features])[:, 1], baseline["threshold"])
                compared["candidate"][scenario] = metrics(frame.target, model.predict_proba(frame[features])[:, 1], threshold)
            decision = assess_candidate(compared["baseline"], compared["candidate"], policy["gate"])
            train_metrics = metrics(train.target, model.predict_proba(train[features])[:, 1], threshold)
            for kind, scenarios in compared.items():
                for scenario, record in scenarios.items():
                    mlflow.log_metrics({f"{kind}_{scenario}_{key}": value for key, value in record.items() if isinstance(value, (int, float))})
            mlflow.log_metrics({f"train_{key}": value for key, value in train_metrics.items() if isinstance(value, (int, float))})
            mlflow.log_metrics({"fit_seconds": fit_seconds, "eligible_for_review": float(decision["eligible_for_review"])})
            mlflow.log_param("decision_threshold", threshold)
            model_path.parent.mkdir(exist_ok=True)
            bundle = {"pipeline": model, "threshold": threshold, "features": features,
                      "classes": {0: "normal", 1: "suspect"}, "selected_candidate": "weighted_udp_random_forest"}
            joblib.dump(bundle, model_path, compress=3)
            sample = serving_sample(train.iloc[:20], features, categories)
            wrapper = IntrusionDetector()
            wrapper.load_context(SimpleNamespace(artifacts={"bundle": str(model_path)}))
            expected = wrapper.predict(None, sample)
            info = mlflow.pyfunc.log_model(name="detector", python_model=IntrusionDetector(),
                artifacts={"bundle": str(model_path)}, code_paths=[str(ROOT / "src/cyber_iot")],
                signature=infer_signature(sample, expected), input_example=sample.iloc[:3],
                pip_requirements=[f"{key}=={value}" for key, value in provenance["packages"].items()],
                metadata={"decision_threshold": threshold, "source_model_sha256": sha(model_path)})
            mlflow.log_dict(decision, "evidence/decision.json")
            mlflow.log_dict(compared, "evidence/comparison.json")
            version = mlflow.register_model(info.model_uri, config["model_name"])
            version_uri = f"models:/{config['model_name']}/{version.version}"
            restored = mlflow.pyfunc.load_model(version_uri)
            observed = restored.predict(sample)
            np.testing.assert_allclose(observed.attack_score, expected.attack_score, atol=1e-12, rtol=0)
            np.testing.assert_array_equal(observed.prediction, expected.prediction)
            client.set_model_version_tag(config["model_name"], version.version, "source_model_sha256", sha(model_path))
            client.set_model_version_tag(config["model_name"], version.version, "eligible_for_review", str(decision["eligible_for_review"]).lower())
            client.set_model_version_tag(config["model_name"], version.version, "origin", "actual_retraining")
            client.set_registered_model_alias(config["model_name"], "candidate", version.version)
            client.update_model_version(config["model_name"], version.version, description="Candidat réentraîné sur train pondéré UDP. Évalué sur validation historique et scénario simulé, sans nouveau test indépendant. Déploiement technique de test seulement.")
            candidate_config = config | {"model_version": str(version.version), "source_model_sha256": sha(model_path), "decision_threshold": threshold}
            save(output / "serving_candidate.json", candidate_config)
            save(output / "reference_candidate.json", {"inputs": sample.to_dict(orient="records"),
                 "scores": expected.attack_score.tolist(), "predictions": expected.prediction.tolist(),
                 "source": "20 training rows, no final test", "model_sha256": sha(model_path)})
            result = {"completed_at_utc": datetime.now(timezone.utc).isoformat(), "success": True,
                      "run_id": run_id, "experiment_id": experiment_id, "experiment_name": experiment_name,
                      "model_name": config["model_name"], "baseline_version": config["model_version"],
                      "candidate_version": str(version.version), "model_uri": version_uri,
                      "model_path": model_path.relative_to(ROOT).as_posix(), "model_sha256": sha(model_path),
                      "fit_seconds": fit_seconds, "decision_threshold": threshold, "policy_sha256": sha(policy_path),
                      "comparison": compared, "train_metrics": train_metrics, "decision": decision,
                      "weighted_udp_share_before_class_weights": float(weights[train.proto == "udp"].sum() / weights.sum()),
                      "training_rows": len(train), "test_partition_used": False, "registry_reload_matches": True,
                      "production_model_replaced": False}
            save(output / "results.json", result)
            mlflow.log_artifact(str(output / "results.json"), artifact_path="evidence")
            event("candidate_registered", version=str(version.version), eligible_for_review=decision["eligible_for_review"])
            print(json.dumps({key: result[key] for key in ["run_id", "candidate_version", "decision_threshold", "decision"]}, indent=2), flush=True)
    except Exception as exc:
        event("retraining_failed", error_type=type(exc).__name__)
        raise
    finally:
        handler.close()
        log.removeHandler(handler)


if __name__ == "__main__":
    main()
