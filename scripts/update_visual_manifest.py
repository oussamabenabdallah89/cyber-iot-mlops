"""Conserver l'origine, les dimensions et les empreintes des visuels du rapport."""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
items = []
for folder in ["captures", "figures"]:
    for path in sorted(p for p in (ROOT / "reports" / folder).iterdir() if p.suffix.lower() in {".png", ".jpg"}):
        with Image.open(path) as image:
            size = list(image.size)
        kind = "figure calculée depuis results.json"
        if folder == "figures" and "drift" in path.name:
            kind = "figure calculée depuis reports/drift/run_01/summary.json"
        if folder == "captures":
            kind = ("capture réelle de Docker Desktop" if path.name == "08_docker_conteneur.png"
                    else "capture réelle de Coverage.py" if "couverture" in path.name
                    else "capture réelle de Grafana" if "grafana" in path.name
                    else "capture réelle de Prometheus" if "prometheus" in path.name
                    else "capture réelle de GitHub" if "github" in path.name
                    else "capture réelle de MLflow" if "mlflow" in path.name
                    else "capture réelle de la synthèse de dérive" if "drift_synthese" in path.name
                    else "capture réelle du rapport Evidently" if "evidently" in path.name
                    else "capture réelle de Swagger UI sur l'API de test du cycle de vie" if "api_test" in path.name
                    else "capture réelle de Swagger UI et de notre API")
        items.append({
            "file": path.relative_to(ROOT).as_posix(), "kind": kind,
            "size_px": size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "file_modified_utc": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(),
        })
target = ROOT / "reports/captures/manifest.json"
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(f"{len(items)} visuels référencés dans {target}")
