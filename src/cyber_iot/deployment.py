"""Adapter uniquement les métadonnées de transport d'un export MLflow."""

from pathlib import Path

import yaml


def normalize_export(directory: Path, source_uri: str):
    description_path = directory / "MLmodel"
    description = yaml.safe_load(description_path.read_text(encoding="utf-8"))
    # L'inférence autonome ne doit pas recontacter le registre d'origine.
    for key in ["artifact_path", "model_id", "run_id"]:
        description.pop(key, None)
    for artifact in description["flavors"]["python_function"].get("artifacts", {}).values():
        artifact["path"] = artifact["path"].replace("\\", "/")
        artifact.pop("uri", None)
    description.setdefault("metadata", {})["deployment_source_model_uri"] = source_uri
    content = yaml.safe_dump(description, sort_keys=False, allow_unicode=True)
    description_path.write_text(content, encoding="utf-8")
