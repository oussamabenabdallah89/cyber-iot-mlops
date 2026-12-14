"""Exécuter les véritables tests Evidently dans leur environnement séparé."""

import importlib.metadata
import io
import json
import platform
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    destination = ROOT / "reports/ci"
    destination.mkdir(parents=True, exist_ok=True)
    status = {"recorded_at_utc": datetime.now(timezone.utc).isoformat(), "success": False,
              "system": platform.system(), "python": platform.python_version(),
              "evidently": importlib.metadata.version("evidently")}
    path = destination / "evidently_checks.json"
    path.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    output = io.StringIO()
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests/drift_integration"))
    result = unittest.TextTestRunner(stream=output, verbosity=2).run(suite)
    (destination / "evidently_tests.log").write_text(output.getvalue(), encoding="utf-8")
    print(output.getvalue(), end="")
    success = result.wasSuccessful() and result.testsRun == 2 and not result.skipped
    status.update(success=success, tests_run=result.testsRun, skipped=len(result.skipped),
                  failures=len(result.failures), errors=len(result.errors),
                  scope="Intégration Evidently sur données synthétiques, distincte du rapport RT-IoT2022")
    path.write_text(json.dumps(status, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
