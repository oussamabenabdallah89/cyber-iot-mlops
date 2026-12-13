"""Transport d'un export MLflow vérifié, sans charger un objet sérialisé."""

import hashlib
import json
import re
import zipfile
from pathlib import PurePosixPath

MAX_BYTES = 100_000_000


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def relative_file(name):
    path = PurePosixPath(name)
    if not name or "\\" in name or ":" in name or path.is_absolute() or ".." in path.parts:
        raise ValueError("Chemin d'artefact invalide")
    return path


def validate_export(directory, config):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    expected = {"source_model_name": config["model_name"], "source_model_version": config["model_version"],
                "source_model_uri": f"models:/{config['model_name']}/{config['model_version']}",
                "source_model_sha256": config["source_model_sha256"],
                "decision_threshold": config["decision_threshold"], "feature_count": len(config["features"])}
    if any(manifest.get(key) != value for key, value in expected.items()):
        raise ValueError("Provenance de l'export incompatible avec la configuration")
    files = manifest.get("files_sha256", {})
    if not files or "MLmodel" not in files:
        raise ValueError("Manifeste incomplet")
    model = (directory / "model").resolve()
    for name, expected_hash in files.items():
        path = model.joinpath(*relative_file(name).parts).resolve()
        if not path.is_relative_to(model) or not path.is_file() or digest(path) != expected_hash:
            raise ValueError("Fichier absent, altéré ou hors de l'export")
    actual = {p.relative_to(model).as_posix() for p in model.rglob("*") if p.is_file()}
    if actual != set(files):
        raise ValueError("Fichiers non déclarés dans le manifeste")
    return manifest


def pack_export(directory, archive, config):
    manifest = validate_export(directory, config)
    if archive.exists():
        raise FileExistsError(archive)
    archive.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as output:
        for name in ["manifest.json", *[f"model/{n}" for n in sorted(manifest["files_sha256"])]]:
            output.write(directory / name, name)
    return digest(archive)


def unpack_export(archive, expected_sha256, destination, config):
    if archive.stat().st_size > MAX_BYTES:
        raise ValueError("Archive trop volumineuse")
    if not re.fullmatch(r"[0-9a-f]{64}", expected_sha256) or digest(archive) != expected_sha256:
        raise ValueError("Empreinte de l'archive incorrecte")
    if destination.exists():
        raise FileExistsError(destination)
    with zipfile.ZipFile(archive) as source:
        entries = source.infolist()
        if sum(item.file_size for item in entries) > MAX_BYTES:
            raise ValueError("Archive trop volumineuse")
        names = [item.filename for item in entries]
        if len(set(names)) != len(names):
            raise ValueError("Entrées d'archive dupliquées")
        for item in entries:
            if item.orig_filename != item.filename:
                raise ValueError("Nom d'archive normalisé ou tronqué interdit")
            path = relative_file(item.filename)
            if item.is_dir() or (item.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError("Répertoire ou lien interdit dans l'archive")
            if str(path) != "manifest.json" and (len(path.parts) < 2 or path.parts[0] != "model"):
                raise ValueError("Contenu hors de l'export")
        # Écriture de fichiers ordinaires uniquement, après validation de tous les chemins.
        for item in entries:
            target = destination.joinpath(*relative_file(item.filename).parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read(item))
    return validate_export(destination, config)
