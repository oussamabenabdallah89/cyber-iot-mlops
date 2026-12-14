"""Distances de dérive et simulation par recomposition de lignes réelles."""

import math

import numpy as np
import pandas as pd
from scipy.spatial.distance import jensenshannon
from scipy.stats import wasserstein_distance

RESERVED = {"target", "group_id", "family", "Attack_type", "id.orig_p", "id.resp_p", "Unnamed: 0", ""}


def validate_policy(policy):
    if policy["numeric_method"] != "wasserstein" or policy["categorical_method"] != "jensenshannon":
        raise ValueError("Méthodes non prises en charge")
    for name in ["numeric_threshold", "categorical_threshold", "dataset_drift_share"]:
        value = policy[name]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
            raise ValueError("Seuil de dérive invalide")
    if policy["dataset_drift_share"] > 1:
        raise ValueError("La part de variables doit être dans ]0,1]")


def feature_view(frame, features, categorical):
    if len(frame) < 20 or not features or len(set(features)) != len(features) or set(features) & RESERVED:
        raise ValueError("Lot trop petit ou variables invalides")
    if set(features) - set(frame.columns) or set(categorical) - set(features) or frame.columns.duplicated().any():
        raise ValueError("Schéma de variables invalide")
    result = frame.loc[:, features].copy()
    if result.isna().any().any():
        raise ValueError("Valeurs manquantes : erreur de contrat, distincte d'une dérive")
    for column in features:
        if column in categorical:
            if not result[column].map(lambda value: isinstance(value, str) and bool(value.strip())).all():
                raise ValueError("Catégorie invalide")
        elif (not pd.api.types.is_numeric_dtype(result[column]) or pd.api.types.is_bool_dtype(result[column])
              or not np.isfinite(result[column].to_numpy()).all() or (result[column] < 0).any()):
            raise ValueError("Variable numérique invalide")
    return result


def compare_batches(reference, current, features, categorical, policy):
    validate_policy(policy)
    reference = feature_view(reference, features, categorical)
    current = feature_view(current, features, categorical)
    records = []
    for column in features:
        if column in categorical:
            categories = sorted(set(reference[column]) | set(current[column]))
            first = reference[column].value_counts().reindex(categories, fill_value=0).to_numpy(dtype=float)
            second = current[column].value_counts().reindex(categories, fill_value=0).to_numpy(dtype=float)
            score = float(jensenshannon(first, second))
            method, threshold = policy["categorical_method"], policy["categorical_threshold"]
        else:
            # Même définition que le test Wasserstein normalisé d'Evidently 0.7.23.
            scale = max(float(np.std(reference[column])), 0.001)
            score = float(wasserstein_distance(reference[column], current[column]) / scale)
            method, threshold = policy["numeric_method"], policy["numeric_threshold"]
        if not math.isfinite(score):
            raise ValueError("Distance non finie")
        records.append({"feature": column, "method": method, "score": score, "threshold": threshold,
                        "drift_detected": bool(score >= threshold)})
    count = sum(item["drift_detected"] for item in records)
    share = count / len(features)
    return {"reference_rows": len(reference), "current_rows": len(current), "feature_count": len(features),
            "drifted_count": count, "drifted_share": share,
            "dataset_drift": bool(share >= policy["dataset_drift_share"]), "columns": records}


def protocol_shift(frame, protocol, target_share, seed):
    if not 0 < target_share < 1 or len(frame) < 20 or "proto" not in frame:
        raise ValueError("Scénario de protocole invalide")
    chosen = frame[frame.proto == protocol]
    remaining = frame[frame.proto != protocol]
    if chosen.empty or remaining.empty:
        raise ValueError("Les deux groupes du scénario doivent exister dans le lot réel")
    count = round(len(frame) * target_share)
    if count == 0 or count == len(frame):
        raise ValueError("Effectifs insuffisants pour la proportion demandée")
    selected = pd.concat([chosen.sample(n=count, replace=True, random_state=seed),
                          remaining.sample(n=len(frame) - count, replace=True, random_state=seed + 1)])
    return selected.sample(frac=1, random_state=seed + 2).reset_index(drop=True)
