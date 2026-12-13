"""Créer ou restaurer une archive de modèle identifiée par SHA-256."""

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cyber_iot.artifacts import pack_export, unpack_export


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["pack", "restore"])
    parser.add_argument("--archive", type=Path, default=ROOT / "output/model-v1.zip")
    parser.add_argument("--directory", type=Path, default=ROOT / "deployment")
    args = parser.parse_args()
    config = json.loads((ROOT / "configs/serving.json").read_text(encoding="utf-8"))
    if args.mode == "pack":
        print("SHA-256 :", pack_export(args.directory, args.archive, config))
        print("Archive :", args.archive)
    else:
        unpack_export(args.archive, os.environ.get("MODEL_BUNDLE_SHA256", ""), args.directory, config)
        print("Export restauré, empreintes et contrat vérifiés.")


if __name__ == "__main__":
    main()
