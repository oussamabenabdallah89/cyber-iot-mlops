"""Pondération de train et décision explicite sur un candidat de réentraînement."""

import math

import numpy as np


def serving_sample(frame, features, categorical):
    """Aligner la signature MLflow sur les mesures float64 reçues par FastAPI."""
    return frame.loc[:, features].astype({name: "float64" for name in features if name not in categorical})


def protocol_weights(frame, protocol, target_share):
    if "proto" not in frame or not 0 < target_share < 1:
        raise ValueError("Politique de pondération invalide")
    mask = frame.proto.eq(protocol).to_numpy()
    count = int(mask.sum())
    if count == 0 or count == len(frame):
        raise ValueError("Les deux groupes de protocoles sont requis")
    return np.where(mask, target_share * len(frame) / count,
                    (1 - target_share) * len(frame) / (len(frame) - count))


def assess_candidate(baseline, candidate, gate):
    if set(baseline) != {"validation", "simulation"} or set(candidate) != set(baseline):
        raise ValueError("Deux scénarios de comparaison sont requis")
    for name in ["max_fpr", "recall_tolerance", "average_precision_tolerance"]:
        value = gate[name]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError("Seuil de comparaison invalide")
    checks = []
    for scenario in baseline:
        old, new = baseline[scenario], candidate[scenario]
        for record in [old, new]:
            for metric in ["false_positive_rate", "recall", "average_precision"]:
                if not math.isfinite(record[metric]) or not 0 <= record[metric] <= 1:
                    raise ValueError("Métrique non finie ou hors intervalle")
        for name, accepted in [
            ("false_positive_budget", new["false_positive_rate"] <= gate["max_fpr"]),
            ("recall_preserved", new["recall"] >= old["recall"] - gate["recall_tolerance"]),
            ("average_precision_preserved", new["average_precision"] >= old["average_precision"] - gate["average_precision_tolerance"]),
        ]:
            checks.append({"scenario": scenario, "criterion": name, "passed": bool(accepted)})
    return {"eligible_for_review": all(item["passed"] for item in checks), "checks": checks,
            "automatic_production_promotion": False,
            "interpretation": "Comparaison expérimentale sur validation déjà utilisée ; aucune preuve indépendante de généralisation."}
