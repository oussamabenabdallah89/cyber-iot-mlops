"""Démontrer v1 → candidat → rollback sur une API Docker de test isolée."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import mlflow
import mlflow.artifacts
from mlflow.models import Model
from mlflow.tracking import MlflowClient

from cyber_iot.artifacts import digest, validate_export
from cyber_iot.deployment import normalize_export


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def request(path, payload=None):
    body = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request("http://127.0.0.1:8002" + path, data=body, headers={"Content-Type": "application/json"})
    try:
        response = urllib.request.urlopen(req, timeout=10)
    except urllib.error.HTTPError as exc:
        response = exc
    with response:
        return response.status, json.loads(response.read()), dict(response.headers)


def verify(config, reference):
    if request("/health")[0] != 200 or request("/ready")[0] != 200:
        raise RuntimeError("API de test non prête")
    status, info, _ = request("/model")
    for key in ["model_name", "model_version", "source_model_sha256", "decision_threshold"]:
        if status != 200 or info.get(key) != config[key]:
            raise RuntimeError("Identité du modèle HTTP incorrecte")
    scores, predictions, request_ids = [], [], []
    for row, score, prediction in zip(reference["inputs"], reference["scores"], reference["predictions"], strict=True):
        code, value, headers = request("/predict", {"features": row})
        if (code != 200 or value["model_version"] != config["model_version"]
                or value["decision_threshold"] != config["decision_threshold"]
                or abs(value["attack_score"] - score) > 1e-12 or value["prediction"] != prediction
                or value["request_id"] != headers.get("X-Request-ID", headers.get("x-request-id"))):
            raise RuntimeError("Prédiction HTTP différente de la référence")
        scores.append(value["attack_score"])
        predictions.append(value["prediction"])
        request_ids.append(value["request_id"])
    invalid = request("/predict", {})[0]
    if invalid != 422 or len(scores) != 20:
        raise RuntimeError("Contrôle HTTP incomplet")
    return {"verified_at_utc": datetime.now(timezone.utc).isoformat(), "model": info,
            "http_predictions_checked": len(scores), "reference_scores_and_decisions_match": True,
            "scores": scores, "predictions": predictions, "request_ids": request_ids, "invalid_request_status": invalid}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "candidate", "rollback", "all", "stop"])
    parser.add_argument("--run", default="run_01")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9_]{1,40}", args.run):
        raise ValueError("Identifiant de démonstration invalide")
    evidence = ROOT / "reports/retraining" / args.run
    result = json.loads((evidence / "results.json").read_text(encoding="utf-8"))
    if not result["success"] or result["test_partition_used"]:
        raise ValueError("Réentraînement non vérifié")
    work = ROOT / "output/lifecycle" / args.run
    proof_path = evidence / "deployment.json"
    configs = {"baseline": json.loads((ROOT / "configs/serving.json").read_text(encoding="utf-8")),
               "candidate": json.loads((evidence / "serving_candidate.json").read_text(encoding="utf-8"))}
    references = {"baseline": json.loads((ROOT / "reports/mlflow/reference_predictions.json").read_text(encoding="utf-8")),
                  "candidate": json.loads((evidence / "reference_candidate.json").read_text(encoding="utf-8"))}
    if configs["candidate"]["model_version"] != result["candidate_version"] or configs["baseline"]["model_version"] != result["baseline_version"]:
        raise ValueError("Versions différentes du réentraînement")
    mlflow.set_tracking_uri(f"sqlite:///{(ROOT / 'runtime/mlflow.db').as_posix()}")
    client = MlflowClient()
    project = "cyber-iot-lifecycle-" + args.run.replace("_", "-")
    tags = {name: f"cyber-iot-lifecycle-{name}:{args.run}" for name in configs}
    compose = ["docker", "compose", "-p", project, "-f", str(work / "compose.yml")]
    if proof_path.exists():
        proof = json.loads(proof_path.read_text(encoding="utf-8"))
    else:
        proof = {"success": False, "deployment_scope": "isolated_test_only", "base_url": "http://127.0.0.1:8002",
                 "production_model_replaced": False, "candidate_eligible_for_review": result["decision"]["eligible_for_review"],
                 "steps": [], "exports": {}, "current_phase": "not_prepared"}

    def run(command, image=None):
        env = dict(os.environ, LIFECYCLE_IMAGE=image or tags["baseline"])
        process = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True,
                                 encoding="utf-8", errors="replace", check=False, timeout=600)
        with (evidence / "deployment.log").open("a", encoding="utf-8") as log:
            log.write("\n$ " + " ".join(command) + "\n" + process.stdout + process.stderr)
        if process.returncode:
            raise RuntimeError("Commande Docker échouée, consulter deployment.log")
        return process.stdout

    def record(event, **context):
        item = {"timestamp_utc": datetime.now(timezone.utc).isoformat(), "level": "INFO",
                "component": "lifecycle", "event": event, **context}
        with (evidence / "events.jsonl").open("a", encoding="utf-8") as log:
            log.write(json.dumps(item, ensure_ascii=False) + "\n")

    def deploy(name, phase):
        run([*compose, "up", "-d", "--wait", "--wait-timeout", "120"], tags[name])
        checked = verify(configs[name], references[name])
        client.set_registered_model_alias(configs[name]["model_name"], "demo", configs[name]["model_version"])
        alias = client.get_model_version_by_alias(configs[name]["model_name"], "demo")
        if str(alias.version) != configs[name]["model_version"]:
            raise RuntimeError("Alias de démonstration incohérent")
        checked.update(phase=phase, image=tags[name], registry_demo_alias_version=str(alias.version))
        proof["steps"].append(checked)
        proof["current_phase"] = phase
        save(proof_path, proof)
        record(phase, model_version=configs[name]["model_version"], checked_predictions=20)
        print(phase, ": modèle", configs[name]["model_version"], "vérifié sur 20 requêtes", flush=True)

    if args.action in {"prepare", "all"}:
        if work.exists() or proof["steps"]:
            raise FileExistsError("Préparation déjà présente ; conserver les exports et les preuves")
        work.mkdir(parents=True)
        (work / "compose.yml").write_text('''services:
  api:
    image: ${LIFECYCLE_IMAGE:?Version de test requise}
    ports:
      - "127.0.0.1:8002:8000"
    environment:
      MODEL_ARTIFACT_DIR: /app/deployment/model
      MLFLOW_DISABLE_TELEMETRY: "true"
    volumes:
      - lifecycle-logs:/app/runtime
    read_only: true
    tmpfs:
      - /tmp:size=67108864,mode=1777
    init: true
volumes:
  lifecycle-logs:
''', encoding="utf-8")
        for name, config in configs.items():
            print("Préparer l'image de test :", name, config["model_version"], flush=True)
            context = work / name
            context.mkdir()
            for file in ["Dockerfile", ".dockerignore", "README.md", "requirements-docker-lock.txt"]:
                shutil.copyfile(ROOT / file, context / file)
            for directory in ["src", "configs", "examples"]:
                shutil.copytree(ROOT / directory, context / directory, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            save(context / "configs/serving.json", config)
            uri = f"models:/{config['model_name']}/{config['model_version']}"
            version = client.get_model_version(config["model_name"], config["model_version"])
            if version.status != "READY" or version.tags.get("source_model_sha256") != config["source_model_sha256"]:
                raise ValueError("Version du registre incorrecte")
            source = Path(mlflow.artifacts.download_artifacts(artifact_uri=uri))
            destination = context / "deployment/model"
            shutil.copytree(source, destination, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            normalize_export(destination, uri)
            description = Model.load(str(destination / "MLmodel"))
            bundle = (destination / description.flavors["python_function"]["artifacts"]["bundle"]["path"]).resolve()
            if not bundle.is_relative_to(destination.resolve()) or digest(bundle) != config["source_model_sha256"]:
                raise ValueError("Binaire exporté différent de la version attendue")
            manifest = {"source_model_name": config["model_name"], "source_model_version": config["model_version"],
                        "source_model_uri": uri, "source_model_sha256": config["source_model_sha256"],
                        "decision_threshold": config["decision_threshold"], "feature_count": len(config["features"]),
                        "files_sha256": {p.relative_to(destination).as_posix(): digest(p) for p in sorted(destination.rglob("*")) if p.is_file()}}
            save(context / "deployment/manifest.json", manifest)
            validate_export(context / "deployment", config)
            save(evidence / f"export_{name}.json", manifest)
            run(["docker", "build", "--target", "runtime", "-t", tags[name], str(context)])
            proof["exports"][name] = {"model_version": config["model_version"], "model_sha256": config["source_model_sha256"],
                                       "image_id": run(["docker", "image", "inspect", tags[name], "--format", "{{.Id}}"]).strip()}
        save(proof_path, proof)
        deploy("baseline", "baseline_ready")
    if args.action in {"candidate", "all"}:
        if proof["current_phase"] != "baseline_ready":
            raise ValueError("Démarrer par prepare, une seule fois par démonstration")
        record("candidate_test_requested", eligible_for_review=proof["candidate_eligible_for_review"], production_promotion=False)
        try:
            deploy("candidate", "candidate_ready")
        except Exception as exc:
            record("candidate_failed", error_type=type(exc).__name__)
            deploy("baseline", "failure_rollback_complete")
            raise
    if args.action in {"rollback", "all"}:
        if proof["current_phase"] != "candidate_ready":
            raise ValueError("Le candidat doit être vérifié avant le rollback")
        deploy("baseline", "rollback_complete")
        before, after = proof["steps"][0], proof["steps"][-1]
        if before["scores"] != after["scores"] or before["predictions"] != after["predictions"] or before["model"] != after["model"]:
            raise RuntimeError("Rollback différent de l'état initial")
        proof.update(success=True, rollback_scores_and_decisions_identical=True,
                     completed_at_utc=datetime.now(timezone.utc).isoformat())
        save(proof_path, proof)
    if args.action == "stop":
        run([*compose, "down"])
        record("isolated_test_stopped")


if __name__ == "__main__":
    main()
