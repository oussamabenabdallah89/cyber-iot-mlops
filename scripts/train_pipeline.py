"""Préparer les données et comparer deux familles de modèles."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cyber_iot.training import main

if __name__ == "__main__":
    main()
