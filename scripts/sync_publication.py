"""Préparer une copie du TP publiable, indépendante du dépôt parent du workspace."""

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / "output/github-repository"


def main():
    DESTINATION.mkdir(parents=True, exist_ok=True)
    files = [path for path in ROOT.iterdir() if path.is_file() and
             (path.name in {"Dockerfile", "Dockerfile.drift", ".dockerignore", ".coveragerc", ".gitignore", ".env.example"}
              or path.suffix in {".md", ".toml", ".yml"} or path.name.startswith("requirements"))]
    for name in ["src", "scripts", "tests", "configs", "examples", ".github", "reports", "monitoring", "livrables"]:
        files.extend(path for path in (ROOT / name).rglob("*") if path.is_file()
                     and (path.suffix in {".py", ".ps1", ".json", ".yml", ".yaml", ".md", ".png", ".jpg", ".txt", ".alloy", ".jsonl"}
                          or path.suffix == ".html" and path.is_relative_to(ROOT / "reports/drift")
                          or path.suffix in {".docx", ".pdf"} and path.is_relative_to(ROOT / "livrables"))
                     and not {"__pycache__", "htmlcov"}.intersection(path.parts)
                     and path.name not in {"baseline_coverage.json", "engine_diagnostic.json", "preview_pid.txt"})
    for source in files:
        relative = source.relative_to(ROOT)
        destination = DESTINATION / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
    print(f"{len(files)} fichiers de code, configuration et rapport copiés dans {DESTINATION}")
    manifest = {"destination": str(DESTINATION), "files": sorted(p.relative_to(ROOT).as_posix() for p in files),
                "excluded": ["environnements Python", "données brutes et partitions", "modèles binaires",
                             "bases et logs runtime", "archives", "dépôt Git parent", "autres projets"]}
    (ROOT / "reports/ci/publication_files.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
