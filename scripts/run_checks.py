"""Même barrière de qualité en local et dans GitHub Actions, sans données réelles."""

import importlib.metadata
import io
import json
import platform
import subprocess
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

import coverage

ROOT = Path(__file__).resolve().parents[1]


def main():
    destination = ROOT / "reports/ci"
    destination.mkdir(parents=True, exist_ok=True)
    status_file = destination / "checks.json"
    # Une erreur ne doit pas laisser un ancien succès comme état courant.
    status = {"recorded_at_utc": datetime.now(timezone.utc).isoformat(), "success": False,
              "python": platform.python_version(), "system": platform.system(),
              "tools": {name: importlib.metadata.version(name) for name in ["coverage", "ruff"]}}
    status_file.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    lint = subprocess.run([sys.executable, "-m", "ruff", "check", "src", "scripts", "tests"],
                          cwd=ROOT, capture_output=True, text=True, check=False)
    (destination / "lint.log").write_text(lint.stdout + lint.stderr, encoding="utf-8")
    print(lint.stdout + lint.stderr, end="")
    if lint.returncode:
        return lint.returncode
    measurement = coverage.Coverage(config_file=str(ROOT / ".coveragerc"))
    measurement.erase()
    measurement.start()
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
    output = io.StringIO()
    result = unittest.TextTestRunner(stream=output, verbosity=2).run(suite)
    measurement.stop()
    measurement.save()
    # Combiner dans le fichier canonique, distinct du fichier suffixé du parent.
    combined = coverage.Coverage(config_file=str(ROOT / ".coveragerc"))
    combined.combine(strict=True)
    combined.save()
    measurement = combined
    (destination / "tests.log").write_text(output.getvalue(), encoding="utf-8")
    print(output.getvalue(), end="")
    table = io.StringIO()
    percent = measurement.report(file=table)
    (destination / "coverage.txt").write_text(table.getvalue(), encoding="utf-8")
    print(table.getvalue(), end="")
    measurement.html_report()
    measurement.xml_report()
    measurement.json_report()
    threshold = measurement.get_option("report:fail_under")
    success = result.wasSuccessful() and not result.skipped and result.testsRun > 0 and percent >= threshold
    status.update(success=success, tests_run=result.testsRun, skipped=len(result.skipped),
                  failures=len(result.failures), errors=len(result.errors),
                  coverage_percent=percent, coverage_minimum=threshold, lint_passed=True,
                  coverage_scope=["src/cyber_iot/*.py", "scripts/data_pipeline.py"])
    status_file.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    print("Barrière de qualité :", "RÉUSSIE" if success else "ÉCHEC")
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
