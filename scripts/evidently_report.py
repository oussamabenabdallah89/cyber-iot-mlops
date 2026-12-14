"""Rapport Evidently et vérification indépendante des distances exportées."""

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("DO_NOT_TRACK", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from evidently import DataDefinition, Dataset, Report
from evidently.presets import DataDriftPreset

from cyber_iot.drift import compare_batches, feature_view


def build_report(reference, current, features, categorical, policy, output, label):
    summary = compare_batches(reference, current, features, categorical, policy)
    definition = DataDefinition(numerical_columns=[c for c in features if c not in categorical],
                                categorical_columns=categorical)
    report = Report([DataDriftPreset(columns=features, num_method=policy["numeric_method"],
                                    cat_method=policy["categorical_method"], num_threshold=policy["numeric_threshold"],
                                    cat_threshold=policy["categorical_threshold"], drift_share=policy["dataset_drift_share"])],
                    include_tests=True, metadata={"scenario": label, "policy_id": policy["policy_id"]})
    result = report.run(reference_data=Dataset.from_pandas(feature_view(reference, features, categorical), data_definition=definition),
                        current_data=Dataset.from_pandas(feature_view(current, features, categorical), data_definition=definition))
    exported = result.dict()
    scores = {item["config"]["column"]: item["value"] for item in exported["metrics"]
              if item["config"]["type"].endswith(":ValueDrift")}
    overall = next(item["value"] for item in exported["metrics"] if item["config"]["type"].endswith(":DriftedColumnsCount"))
    if set(scores) != set(features) or overall["count"] != summary["drifted_count"]:
        raise RuntimeError("Désaccord entre Evidently et le contrôle indépendant")
    for item in summary["columns"]:
        if abs(scores[item["feature"]] - item["score"]) > 1e-10 * max(1, abs(item["score"])):
            raise RuntimeError("Distance Evidently incohérente")
    if abs(overall["share"] - summary["drifted_share"]) > 1e-12:
        raise RuntimeError("Part de variables Evidently incohérente")
    output.mkdir(parents=True, exist_ok=True)
    result.save_html(str(output / f"{label}.html"))
    (output / f"{label}.json").write_text(json.dumps(exported, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    summary.update(label=label, evidently_matches_independent_check=True)
    return summary
