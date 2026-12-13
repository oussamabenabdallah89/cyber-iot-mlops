"""Téléchargement traçable et audit de RT-IoT2022, sans dépendance externe."""

import argparse
import csv
import hashlib
import io
import json
import logging
import math
import time
import urllib.error
import urllib.request
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
URL = "https://archive.ics.uci.edu/static/public/942/rt-iot2022.zip"
NORMAL = {"MQTT_Publish", "Thing_Speak", "Wipro_bulb"}
ATTACKS = {
    "DOS_SYN_Hping", "ARP_poisioning", "NMAP_UDP_SCAN", "NMAP_XMAS_TREE_SCAN",
    "NMAP_OS_DETECTION", "NMAP_TCP_scan", "DDOS_Slowloris",
    "Metasploit_Brute_Force_SSH", "NMAP_FIN_SCAN",
}
LOGGER = logging.getLogger("cyber_iot.data")


def binary_label(value):
    """Refuse une classe inconnue plutôt que de la déclarer malveillante."""
    if value in NORMAL:
        return 0
    if value in ATTACKS:
        return 1
    raise ValueError(f"Classe non documentée dans le mapping : {value!r}")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def download(raw_dir):
    raw_dir.mkdir(parents=True, exist_ok=True)
    archive_path = raw_dir / "rt-iot2022.zip"
    if archive_path.exists():
        payload = archive_path.read_bytes()
        LOGGER.info("event=archive_reutilisee path=%s", archive_path)
    else:
        for attempt in range(1, 4):
            try:
                request = urllib.request.Request(URL, headers={"User-Agent": "cyber-iot-mlops/0.1"})
                with urllib.request.urlopen(request, timeout=45) as response:
                    payload = response.read()
                break
            except (urllib.error.URLError, TimeoutError):
                LOGGER.warning("event=erreur_telechargement tentative=%s", attempt)
                if attempt == 3:
                    raise
                time.sleep(attempt)
        # Contrôle de l'archive avant de la conserver.
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            if archive.testzip() is not None:
                raise ValueError("Archive corrompue")
        archive_path.write_bytes(payload)

    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        candidates = [name for name in archive.namelist() if name.lower().endswith(".csv") or name == "RT_IOT2022"]
        if len(candidates) != 1:
            raise ValueError(f"Un CSV attendu, fichiers trouvés : {archive.namelist()}")
        csv_content = archive.read(candidates[0])
    # Lecture d'un membre et écriture vers un chemin fixe : aucune extraction de chemin ZIP.
    csv_path = raw_dir / "RT_IOT2022.csv"
    csv_path.write_bytes(csv_content)
    manifest_path = raw_dir / "manifest.json"
    previous = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    same_archive = previous.get("archive_sha256") == sha256(payload)
    manifest = {
        "source_url": URL,
        "source_page": "https://archive.ics.uci.edu/dataset/942/rt-iot2022",
        "first_recorded_utc": previous.get("first_recorded_utc") if same_archive else datetime.now(timezone.utc).isoformat(),
        "archive_sha256": sha256(payload),
        "csv_sha256": sha256(csv_content),
        "archive_member": candidates[0],
        "csv_bytes": len(csv_content),
        "license": "CC BY 4.0",
    }
    write_json(manifest_path, manifest)
    LOGGER.info("event=donnees_disponibles csv_sha256=%s", manifest["csv_sha256"])
    return csv_path


def audit(csv_path):
    classes = Counter()
    missing = Counter()
    nonfinite = Counter()
    duplicate_rows = 0
    conflicting_features = set()
    seen = set()
    feature_labels = {}
    rows = 0
    with csv_path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        columns = reader.fieldnames
        if not columns or "Attack_type" not in columns:
            raise ValueError("Colonne cible Attack_type absente")
        index_columns = [c for c in columns if c == "" or c.lower().startswith("unnamed:")]
        features = [c for c in columns if c not in index_columns + ["Attack_type"]]
        for row in reader:
            rows += 1
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"Ligne CSV mal formée : {rows + 1}")
            label = row["Attack_type"]
            binary_label(label)
            classes[label] += 1
            values = [row[c] for c in features]
            feature_digest = sha256(json.dumps(values, separators=(",", ":")).encode())
            full_digest = (feature_digest, label)
            duplicate_rows += full_digest in seen
            seen.add(full_digest)
            if feature_digest in feature_labels and feature_labels[feature_digest] != label:
                conflicting_features.add(feature_digest)
            feature_labels[feature_digest] = label
            for column, value in row.items():
                if value.strip().lower() in {"", "na", "nan", "null", "none"}:
                    missing[column] += 1
                    continue
                try:
                    if not math.isfinite(float(value)):
                        nonfinite[column] += 1
                except ValueError:
                    pass
    if not rows:
        raise ValueError("Jeu de données vide")
    normal_count = sum(count for label, count in classes.items() if binary_label(label) == 0)
    return {
        "csv_sha256": sha256(csv_path.read_bytes()),
        "rows": rows,
        "column_count": len(columns),
        "feature_count_excluding_index_and_target": len(features),
        "columns": columns,
        "index_columns_to_exclude": index_columns,
        "target": "Attack_type",
        "class_counts": dict(sorted(classes.items())),
        "binary_counts": {"normal": normal_count, "attack": rows - normal_count},
        "missing_by_column": dict(missing),
        "nonfinite_by_column": dict(nonfinite),
        "duplicate_rows_excluding_index": duplicate_rows,
        "feature_groups_with_conflicting_labels": len(conflicting_features),
        "split_warning": "Ne pas supposer l'ordre chronologique sans horodatage vérifiable. Garder les observations identiques dans une seule partition.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit-only", action="store_true", help="Utiliser le CSV local sans téléchargement")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    csv_path = ROOT / "data" / "raw" / "RT_IOT2022.csv"
    if not args.audit_only:
        csv_path = download(csv_path.parent)
    result = audit(csv_path)
    write_json(ROOT / "reports" / "data_audit.json", result)
    LOGGER.info("event=audit_termine lignes=%s classes=%s doublons=%s", result["rows"], len(result["class_counts"]), result["duplicate_rows_excluding_index"])


if __name__ == "__main__":
    main()
