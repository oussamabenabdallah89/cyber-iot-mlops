"""Valider la CI et le déploiement de test depuis une copie propre du code."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cyber_iot.artifacts import digest, unpack_export


def main():
    report = ROOT / "reports/ci"
    report.mkdir(parents=True, exist_ok=True)
    (ROOT / "output").mkdir(exist_ok=True)
    log = report / "local_pipeline.log"
    log.write_text("", encoding="utf-8")
    proof = {"recorded_at_utc": datetime.now(timezone.utc).isoformat(), "success": False,
             "execution": "local Docker, pas une exécution GitHub Actions"}
    status = report / "local_pipeline.json"
    status.write_text(json.dumps(proof, indent=2) + "\n", encoding="utf-8")

    def run(command, directory, env=None, required=True):
        print("Exécution :", " ".join(map(str, command)), flush=True)
        result = subprocess.run(command, cwd=directory, env=env, capture_output=True,
                                text=True, encoding="utf-8", errors="replace", check=False)
        with log.open("a", encoding="utf-8") as stream:
            stream.write("\n$ " + " ".join(map(str, command)) + "\n" + result.stdout + result.stderr)
        if required and result.returncode:
            raise RuntimeError(f"Commande échouée ({result.returncode}), voir {log}")
        return result

    with tempfile.TemporaryDirectory(prefix="ci-clean-", dir=ROOT / "output") as temporary:
        clean = Path(temporary).resolve()
        if not clean.is_relative_to((ROOT / "output").resolve()):
            raise ValueError("Dossier de test hors du projet")
        roots = ["Dockerfile", "Dockerfile.drift", "requirements-drift-lock.txt", ".dockerignore", ".coveragerc", "pyproject.toml", "README.md",
                 "docker-compose.yml", "compose.monitoring.yml", "requirements-docker-lock.txt", "requirements-dev-lock.txt"]
        files = [ROOT / name for name in roots]
        for folder in ["src", "scripts", "tests", "configs", "examples", ".github", "monitoring"]:
            files.extend(path for path in (ROOT / folder).rglob("*") if path.is_file()
                         and path.suffix in {".py", ".ps1", ".json", ".yml", ".yaml", ".alloy"}
                         and "__pycache__" not in path.parts)
        files.append(ROOT / "reports/mlflow/reference_predictions.json")
        hashes = {}
        for source in files:
            name = source.relative_to(ROOT)
            destination = clean / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
            hashes[name.as_posix()] = digest(source)
        (report / "source_snapshot.json").write_text(json.dumps(hashes, indent=2) + "\n", encoding="utf-8")
        proof["clean_context_without_model_before_tests"] = not (clean / "deployment").exists()
        run(["docker", "build", "--target", "test", "-t", "cyber-iot-checks:ci-local", "."], clean)
        run(["docker", "run", "--rm", "--mount", f"type=bind,source={report},target=/app/reports/ci",
             "cyber-iot-checks:ci-local"], clean)
        checks = json.loads((report / "checks.json").read_text(encoding="utf-8"))
        if not checks["success"]:
            raise RuntimeError("Barrière de qualité non satisfaite")
        run(["docker", "build", "-f", "Dockerfile.drift", "-t", "cyber-iot-drift:ci-local", "."], clean)
        run(["docker", "run", "--rm", "--mount", f"type=bind,source={report},target=/app/reports/ci",
             "cyber-iot-drift:ci-local"], clean)
        proof["evidently_integration"] = json.loads((report / "evidently_checks.json").read_text(encoding="utf-8"))
        prometheus = "prom/prometheus@sha256:a6f2ddb4d32d78318cb4b13444db5bc15121785be19b74599ae1067a9a20761c"
        promtool = ["docker", "run", "--rm", "--entrypoint", "/bin/promtool", "--workdir", "/etc/prometheus",
                    "--mount", f"type=bind,source={clean / 'monitoring/prometheus'},target=/etc/prometheus,readonly", prometheus]
        run([*promtool, "check", "config", "/etc/prometheus/prometheus.yml"], clean)
        run([*promtool, "test", "rules", "rules_test.yml"], clean)
        # Démontrer que la barrière rejette un seuil excessif, sans relancer les tests.
        negative = run(["docker", "run", "--rm", "--mount", f"type=bind,source={report},target=/app/reports/ci",
                        "cyber-iot-checks:ci-local", "python", "-m", "coverage", "report", "--fail-under=99"],
                       clean, required=False)
        if negative.returncode != 2:
            raise RuntimeError("La barrière de couverture n'a pas bloqué comme prévu")
        proof["coverage_gate_negative_control_exit_code"] = negative.returncode
        archive = ROOT / "output/model-v1.zip"
        config = json.loads((clean / "configs/serving.json").read_text(encoding="utf-8"))
        archive_sha = digest(archive)
        unpack_export(archive, archive_sha, clean / "deployment", config)
        proof["model_archive_sha256"] = archive_sha
        override = clean / "compose.ci.yml"
        override.write_text("services:\n  api:\n    image: cyber-iot-api:ci-local\n", encoding="utf-8")
        project = "cyber-iot-ci-" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        compose = ["docker", "compose", "-p", project, "-f", "docker-compose.yml", "-f", "compose.ci.yml"]
        env = dict(os.environ, API_PORT="8002")
        try:
            run([*compose, "up", "-d", "--build", "--wait", "--wait-timeout", "120"], clean, env)
            run([sys.executable, "scripts/check_docker_api.py", "--base-url", "http://127.0.0.1:8002"], clean)
            shutil.copyfile(clean / "reports/docker/container_verification.json", report / "test_deployment.json")
            inspect = run([*compose, "ps", "--format", "json"], clean, env)
            (report / "test_compose_ps.json").write_text(inspect.stdout, encoding="utf-8")
            identity = run(["docker", "image", "inspect", "cyber-iot-api:ci-local", "--format", "{{.Id}}"], clean)
            proof["runtime_image_id"] = identity.stdout.strip()
        finally:
            logs = run([*compose, "logs", "--no-color"], clean, env, required=False)
            (report / "test_container.log").write_text(logs.stdout + logs.stderr, encoding="utf-8")
            run([*compose, "down", "--volumes"], clean, env)
        proof.update(success=True, checks=checks, ephemeral_environment_removed=True,
                     source_snapshot_sha256=digest(report / "source_snapshot.json"))
        status.write_text(json.dumps(proof, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("CI locale et déploiement de test validés. Preuves :", status)


if __name__ == "__main__":
    main()
