"""Une exécution isolée : source brute → préparation → modèles → registre vérifié."""

import argparse
import json
import os
import re
import sys
from pathlib import Path

os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cyber_iot.full_pipeline import execute
from data_pipeline import audit, download


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", default="run_01")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9_]{1,40}", args.run):
        raise ValueError("Identifiant invalide")
    policy = json.loads((ROOT / "configs/pipeline.json").read_text(encoding="utf-8"))
    execute(ROOT / "output/full-pipeline" / args.run, ROOT / "reports/pipeline" / args.run,
            policy, fetch=download, audit_data=audit)


if __name__ == "__main__":
    main()
