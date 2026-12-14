"""Préparer les lots traçables et produire trois comparaisons de dérive reproductibles."""

import argparse
import hashlib
import html
import importlib.metadata
import json
import logging
import os
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("DO_NOT_TRACK", "1")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pandas as pd

from cyber_iot.drift import feature_view, protocol_shift, validate_policy
from data_pipeline import download
from evidently_report import build_report


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def inputs():
    manifest = json.loads((ROOT / "reports/experimentation_01/preparation.json").read_text(encoding="utf-8"))
    paths = {name: ROOT / f"data/processed/experimentation_01/{name}.csv" for name in ["train", "validation"]}
    if not all(path.exists() for path in paths.values()):
        # Reconstituer seulement les exports train/validation depuis le CSV public.
        # Aucun modèle n'est ajusté et aucun fichier du test final n'est ouvert.
        from cyber_iot.training import partition, prepare
        raw_path = ROOT / "data/raw/RT_IOT2022.csv"
        if not raw_path.exists():
            raw_path = download(raw_path.parent)
        expected = json.loads((ROOT / "reports/experimentation_01/results.json").read_text(encoding="utf-8"))["dataset_sha256"]
        if digest(raw_path) != expected:
            raise ValueError("Le CSV public ne correspond pas à la source figée")
        clean, features, _, _ = prepare(pd.read_csv(raw_path))
        partitions = partition(clean)
        for name, path in paths.items():
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                partitions[name][features + ["target", "family", "group_id"]].to_csv(path, index=False)
    for name, path in paths.items():
        if digest(path) != manifest["partitions"][name]["csv_sha256"]:
            raise ValueError(f"Partition {name} modifiée ou versions de préparation différentes")
    return paths


def render_index(output, summaries, policy):
    rows = []
    titles = {"control": "Contrôle identique", "validation": "Validation historique", "simulation": "Scénario simulé · 90 % UDP"}
    for item in summaries:
        status = "ALERTE DE DÉRIVE" if item["dataset_drift"] else "Pas d'alerte globale"
        rows.append(f'<article><h2>{titles[item["label"]]}</h2><p class="count">{item["drifted_count"]} / {item["feature_count"]}</p>'
                    f'<p>variables signalées · {item["drifted_share"]:.1%}</p><strong>{status}</strong>'
                    f'<p>{item["reference_rows"]:,} références · {item["current_rows"]:,} comparaisons</p>'
                    f'<a href="{item["label"]}.html">Ouvrir le rapport Evidently</a></article>')
    simulated = summaries[-1]
    variables = ''.join(f'<tr><td>{html.escape(row["feature"])}</td><td>{row["method"]}</td><td>{row["score"]:.4g}</td>'
                        f'<td>{row["threshold"]}</td><td>{"Oui" if row["drift_detected"] else "Non"}</td></tr>'
                        for row in sorted(simulated["columns"], key=lambda r: (not r["drift_detected"], -r["score"])))
    content = '''<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Cyber-IoT · dérive des données</title><style>
body{font:16px system-ui;margin:0;background:#101827;color:#e5edf8}main{max-width:1180px;margin:auto;padding:40px 28px}h1{font-size:34px}h2{font-size:21px}p{line-height:1.6}.subtitle{color:#a9bad3}.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:18px}article{padding:24px;background:#1a2840;border:1px solid #324766;border-radius:12px}.count{font-size:48px;color:#62d5c7;margin:12px 0}strong{color:#ffc77d}a{color:#8fc3ff}section{margin:32px 0;padding:20px;background:#172238;border-radius:10px}table{border-collapse:collapse;width:100%}td,th{text-align:left;border-bottom:1px solid #324766;padding:10px}small{color:#a9bad3}@media(max-width:800px){.cards{grid-template-columns:1fr}}
</style><main><p class="subtitle">PROJET CYBER-IOT · ÉTAPE DÉRIVE · EVIDENTLY</p>
<h1>Repérer un changement de distribution</h1><p>Référence : données d'entraînement. Comparaison : validation historique du jeu public RT-IoT2022. Le test final reste à l'écart.</p>
<div class="cards">''' + ''.join(rows) + '''</div>
<section><h2>Politique fixée avant calcul</h2><p>Wasserstein normalisé pour les mesures numériques ; Jensen–Shannon pour les catégories. Seuil par variable : 0,1. Alerte globale à partir de 10 % des 81 variables (au moins 9).</p><p>La simulation rééchantillonne des lignes entières du lot de validation, avec remise, pour atteindre environ 90 % de flux UDP. Les mesures d'une ligne ne sont pas modifiées. Ce scénario n'est pas un lot récent réel.</p></section>
<section><h2>Ce que l'alerte signifie</h2><p>Un changement des entrées est détecté. Cela ne prouve ni un changement de relation entre entrées et cible, ni une baisse de performance. Aucun modèle n'est remplacé ou réentraîné automatiquement.</p><p>Action proposée : vérifier la qualité et la source, rechercher une cause métier, obtenir des étiquettes récentes puis évaluer un candidat avant tout déploiement.</p></section>
<h2>Variables du scénario simulé</h2><table><thead><tr><th>Variable</th><th>Méthode</th><th>Distance</th><th>Seuil</th><th>Dérive</th></tr></thead><tbody>''' + variables + '''</tbody></table>
<p><small>Résultats calculés, contrôlés contre les exports Evidently. Source : S., B. et Nagapadma, R. (2023), RT-IoT2022, UCI, DOI 10.24432/C5P338, CC BY 4.0. Méthodes et seuils expérimentaux du projet.</small></p></main></html>'''
    (output / "index.html").write_text(content, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "reports/drift/run_01")
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to(ROOT / "reports/drift") or output.exists():
        raise ValueError("Choisir un nouveau dossier dans reports/drift/ pour conserver les résultats")
    policy_path = ROOT / "configs/drift.json"
    policy = json.loads(policy_path.read_text(encoding="utf-8"))
    validate_policy(policy)
    serving = json.loads((ROOT / "configs/serving.json").read_text(encoding="utf-8"))
    features, categories = serving["features"], serving["categorical_features"]
    paths = inputs()
    reference, current = [pd.read_csv(paths[name], dtype={"group_id": str}) for name in ["train", "validation"]]
    if set(reference.group_id) & set(current.group_id):
        raise ValueError("Groupes communs entre référence et comparaison")
    feature_view(reference, features, categories)
    feature_view(current, features, categories)
    scenario = policy["simulation"]
    shifted = protocol_shift(current, scenario["protocol"], scenario["target_share"], scenario["seed"])
    output.mkdir(parents=True)
    save(output / "policy.json", policy)
    log = logging.getLogger("cyber_iot.drift")
    log.setLevel(logging.INFO)
    handler = logging.FileHandler(output / "events.jsonl", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(message)s"))
    log.addHandler(handler)
    summaries = []
    for label, batch in [("control", reference.copy()), ("validation", current), ("simulation", shifted)]:
        print("Rapport :", label, flush=True)
        result = build_report(reference, batch, features, categories, policy, output, label)
        summaries.append(result)
        log.info(json.dumps({"timestamp_utc": datetime.now(timezone.utc).isoformat(), "level": "WARNING" if result["dataset_drift"] else "INFO",
                             "component": "drift", "event": "batch_drift_detected" if result["dataset_drift"] else "batch_compared",
                             "batch": label, "drifted_count": result["drifted_count"], "feature_count": len(features), "policy_id": policy["policy_id"]}))
    handler.close()
    log.removeHandler(handler)
    if summaries[0]["drifted_count"] != 0 or not summaries[-1]["dataset_drift"]:
        raise RuntimeError("Contrôles du scénario non satisfaits ; conserver les résultats et analyser la politique")
    data_dir = ROOT / "data/drift" / output.name
    data_dir.mkdir(parents=True, exist_ok=False)
    shifted.to_csv(data_dir / "simulation.csv", index=False)
    result = {"completed_at_utc": datetime.now(timezone.utc).isoformat(), "success": True,
              "policy_sha256": digest(policy_path), "serving_schema_sha256": digest(ROOT / "configs/serving.json"),
              "input_files": {name: {"path": path.relative_to(ROOT).as_posix(), "sha256": digest(path)} for name, path in paths.items()},
              "simulation_file": {"path": (data_dir / "simulation.csv").relative_to(ROOT).as_posix(), "sha256": digest(data_dir / "simulation.csv")},
              "overlapping_reference_comparison_groups": 0, "test_partition_used": False,
              "simulation_duplicate_rows": int(shifted.duplicated("group_id").sum()),
              "protocol_counts": {name: frame.proto.value_counts().to_dict() for name, frame in [("reference", reference), ("validation", current), ("simulation", shifted)]},
              "python": platform.python_version(), "packages": {p: importlib.metadata.version(p) for p in ["evidently", "pandas", "numpy", "scipy"]},
              "reports": summaries, "action": "Investigation et collecte d'étiquettes ; aucun réentraînement ni remplacement automatique"}
    save(output / "summary.json", result)
    save(output / "alert.json", {"policy_id": policy["policy_id"], "batch": "simulation", "data_drift": summaries[-1]["dataset_drift"],
                                  "drifted_share": summaries[-1]["drifted_share"], "model_performance_degradation_proven": False,
                                  "automatic_retraining": False, "action": result["action"]})
    render_index(output, summaries, policy)
    print(json.dumps({r["label"]: {"drifted": r["drifted_count"], "total": r["feature_count"], "alert": r["dataset_drift"]} for r in summaries}, indent=2))


if __name__ == "__main__":
    main()
