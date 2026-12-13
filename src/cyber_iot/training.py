"""Séparation sans doublons communs, sélection sur validation et test final."""

import argparse
import hashlib
import importlib.metadata
import json
import logging
import platform
import time
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.exceptions import ConvergenceWarning
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score, confusion_matrix, f1_score, precision_score,
    recall_score, roc_auc_score, roc_curve,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parents[2]
NORMAL = {"MQTT_Publish", "Thing_Speak", "Wipro_bulb"}
ATTACKS = {
    "DOS_SYN_Hping", "ARP_poisioning", "NMAP_UDP_SCAN", "NMAP_XMAS_TREE_SCAN",
    "NMAP_OS_DETECTION", "NMAP_TCP_scan", "DDOS_Slowloris",
    "Metasploit_Brute_Force_SSH", "NMAP_FIN_SCAN",
}
SEED = 42
MAX_FPR = 0.01  # Objectif expérimental : au plus 1 % de fausses alertes en validation.
LOG = logging.getLogger("cyber_iot.training")


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def digest_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(raw):
    """Retirer les groupes contradictoires puis dédupliquer les entrées retenues."""
    raw = raw.copy()
    if "Attack_type" not in raw or raw.empty:
        raise ValueError("Données vides ou cible absente")
    unknown = set(raw.Attack_type.unique()) - NORMAL - ATTACKS
    if unknown:
        raise ValueError(f"Classes non documentées : {unknown}")
    excluded = [c for c in raw if str(c).startswith("Unnamed:") or c in {"", "Attack_type", "id.orig_p", "id.resp_p"}]
    features = [c for c in raw if c not in excluded]
    if not features or set(features) & {"target", "group_id", "family"}:
        raise ValueError("Variables absentes ou noms réservés")
    numeric = raw[features].select_dtypes(include="number")
    if not np.isfinite(numeric.to_numpy()).all() or raw[features].isna().any().any():
        raise ValueError("Valeurs manquantes ou non finies : réviser le contrat de données")
    if (numeric < 0).any().any():
        raise ValueError("Les variables numériques doivent être positives ou nulles pour log1p")
    raw["target"] = (~raw.Attack_type.isin(NORMAL)).astype(int)
    # Empreintes numériques stables dans l'environnement verrouillé ; calcul après retrait des ports.
    raw["group_id"] = pd.util.hash_pandas_object(raw[features], index=False).astype(str)
    # Vérifier que les empreintes regroupent uniquement des lignes réellement égales.
    if raw.drop_duplicates(features).shape[0] != raw.group_id.nunique():
        raise ValueError("Collision d'empreinte détectée")
    groups = raw.groupby("group_id").target.nunique()
    conflicts = set(groups[groups > 1].index)
    rejected = raw[raw.group_id.isin(conflicts)].copy()
    valid = raw[~raw.group_id.isin(conflicts)].copy()
    families = valid.groupby("group_id").Attack_type.nunique()
    valid["family"] = valid.Attack_type
    valid.loc[valid.group_id.isin(families[families > 1].index), "family"] = "MULTIPLE_ATTACK_FAMILIES"
    clean = valid.drop_duplicates("group_id").reset_index(drop=True)
    if clean.target.nunique() != 2 or clean.target.value_counts().min() < 10:
        raise ValueError("Deux classes avec au moins dix exemples sont requises")
    summary = {
        "raw_rows": len(raw), "feature_count": len(features), "excluded_columns": excluded,
        "binary_conflict_groups_removed": len(conflicts),
        "binary_conflict_rows_removed": len(rejected),
        "duplicate_rows_removed_after_conflicts": len(valid) - len(clean),
        "clean_rows": len(clean),
        "clean_binary_counts": {str(k): int(v) for k, v in clean.target.value_counts().items()},
        "mixed_attack_family_groups": int((families > 1).sum()),
    }
    return clean, features, rejected, summary


def partition(clean):
    train, rest = train_test_split(clean, test_size=0.4, stratify=clean.target, random_state=SEED)
    validation, test = train_test_split(rest, test_size=0.5, stratify=rest.target, random_state=SEED)
    parts = {name: part.reset_index(drop=True) for name, part in [("train", train), ("validation", validation), ("test", test)]}
    names = list(parts)
    for i, name in enumerate(names):
        for other in names[i + 1:]:
            if set(parts[name].group_id) & set(parts[other].group_id):
                raise ValueError("Chevauchement entre partitions")
    return parts


def build_model(features, frame, family, parameter):
    categorical = frame[features].select_dtypes(exclude="number").columns.tolist()
    numeric = [c for c in features if c not in categorical]
    numeric_steps = [("impute", SimpleImputer(strategy="median"))]
    if family == "logistic_regression":
        # Compresser les queues de distribution sans écrêter les anomalies.
        numeric_steps += [("log1p", FunctionTransformer(np.log1p, feature_names_out="one-to-one")), ("scale", StandardScaler())]
    preprocess = ColumnTransformer([
        ("numeric", Pipeline(numeric_steps), numeric),
        ("categorical", Pipeline([
            ("impute", SimpleImputer(strategy="most_frequent")),
            ("encode", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]), categorical),
    ], remainder="drop")
    if family == "logistic_regression":
        estimator = LogisticRegression(C=parameter, solver="liblinear", class_weight="balanced", max_iter=2000, random_state=SEED)
    elif family == "random_forest":
        estimator = RandomForestClassifier(n_estimators=150, max_depth=parameter, min_samples_leaf=2, class_weight="balanced_subsample", random_state=SEED, n_jobs=2)
    else:
        raise ValueError(f"Famille inconnue : {family}")
    return Pipeline([("preprocess", preprocess), ("model", estimator)])


def choose_threshold(y, scores, max_fpr=MAX_FPR):
    """Maximiser le rappel sous la contrainte FPR, exclusivement sur validation."""
    if not 0 <= max_fpr <= 1 or set(np.unique(y)) != {0, 1}:
        raise ValueError("Contrainte FPR invalide ou classes absentes")
    fpr, tpr, thresholds = roc_curve(y, scores, drop_intermediate=False)
    allowed = np.flatnonzero(fpr <= max_fpr)
    best = max(allowed, key=lambda i: (tpr[i], -fpr[i], thresholds[i]))
    # roc_curve commence avec +inf : traduire en seuil fini au-dessus des scores.
    return float(thresholds[best] if np.isfinite(thresholds[best]) else np.nextafter(max(scores), np.inf))


def metrics(y, scores, threshold):
    predicted = (np.asarray(scores) >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, predicted, labels=[0, 1]).ravel()
    return {
        "average_precision": float(average_precision_score(y, scores)),
        "roc_auc": float(roc_auc_score(y, scores)),
        "precision": float(precision_score(y, predicted, zero_division=0)),
        "recall": float(recall_score(y, predicted, zero_division=0)),
        "f1": float(f1_score(y, predicted, zero_division=0)),
        "false_positive_rate": float(fp / (tn + fp)),
        "confusion_matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
        "rows": len(y), "threshold": threshold,
    }


def selection_key(record):
    m = record["validation"]
    return (m["recall"], m["average_precision"], -m["false_positive_rate"], m["f1"])


def run(output):
    if output.exists():
        raise FileExistsError("Résultats déjà présents : conserver le test final. Utiliser un autre --output pour une expérience explicitement distincte.")
    raw_path = ROOT / "data/raw/RT_IOT2022.csv"
    raw = pd.read_csv(raw_path)
    clean, features, rejected, preparation = prepare(raw)
    parts = partition(clean)
    output.mkdir(parents=True)
    processed = ROOT / "data/processed" / output.name
    processed.mkdir(parents=True, exist_ok=True)
    for name, part in parts.items():
        part[features + ["target", "family", "group_id"]].to_csv(processed / f"{name}.csv", index=False)
    rejected.to_csv(processed / "quarantine.csv", index=False)
    split_manifest = {
        name: {"rows": len(part), "binary_counts": {str(k): int(v) for k, v in part.target.value_counts().items()},
               "csv_sha256": digest_file(processed / f"{name}.csv")}
        for name, part in parts.items()
    }
    save_json(output / "preparation.json", {**preparation, "seed": SEED, "partitions": split_manifest, "overlapping_groups": 0})
    train, val, test = parts["train"], parts["validation"], parts["test"]
    records = []
    models = {}
    configurations = [("logistic_regression", 0.1), ("logistic_regression", 1.0), ("random_forest", 12), ("random_forest", None)]
    for family, parameter in configurations:
        name = f"{family}_{parameter}"
        LOG.info("event=entrainement_debut candidat=%s", name)
        model = build_model(features, train, family, parameter)
        start = time.perf_counter()
        with warnings.catch_warnings():
            warnings.simplefilter("error", ConvergenceWarning)
            model.fit(train[features], train.target)
        val_scores = model.predict_proba(val[features])[:, 1]
        threshold = choose_threshold(val.target, val_scores)
        record = {
            "name": name, "family": family, "parameter": parameter,
            "fit_seconds": time.perf_counter() - start,
            "validation": metrics(val.target, val_scores, threshold),
            "train": metrics(train.target, model.predict_proba(train[features])[:, 1], threshold),
        }
        records.append(record)
        models[name] = model
        LOG.info("event=validation candidat=%s rappel=%.4f fpr=%.4f", name, record["validation"]["recall"], record["validation"]["false_positive_rate"])
    selected = max(records, key=selection_key)
    model = models[selected["name"]]
    threshold = selected["validation"]["threshold"]
    # Le modèle et son seuil sont figés avant toute évaluation du test.
    test_scores = model.predict_proba(test[features])[:, 1]
    test_metrics = metrics(test.target, test_scores, threshold)
    baseline = DummyClassifier(strategy="most_frequent").fit(train[features], train.target)
    baseline_scores = baseline.predict_proba(test[features])[:, 1]
    baseline_metrics = metrics(test.target, baseline_scores, 0.5)
    bundle = {"pipeline": model, "threshold": threshold, "features": features, "classes": {0: "normal", 1: "suspect"}, "selected_candidate": selected["name"]}
    model_dir = ROOT / "models"
    model_dir.mkdir(exist_ok=True)
    # Artefact associé au dossier de résultats, sans écraser un modèle d'une autre expérience.
    model_path = model_dir / f"{output.name}.joblib"
    if model_path.exists():
        raise FileExistsError(f"Artefact déjà présent : {model_path}")
    joblib.dump(bundle, model_path, compress=3)
    restored = joblib.load(model_path)
    np.testing.assert_allclose(restored["pipeline"].predict_proba(test[features].iloc[:20])[:, 1], test_scores[:20], rtol=0, atol=0)
    predictions = test[["group_id", "family", "target"]].copy()
    predictions["attack_score"] = test_scores
    predictions["prediction"] = (test_scores >= threshold).astype(int)
    predictions.to_csv(processed / "test_predictions.csv", index=False)
    family_errors = []
    for name, group in predictions.groupby("family"):
        correct = int((group.target == group.prediction).sum())
        family_errors.append({"family": name, "rows": len(group), "correct": correct, "errors": len(group) - correct})
    versions = {name: importlib.metadata.version(name) for name in ["numpy", "pandas", "scipy", "scikit-learn", "joblib"]}
    result = {
        "dataset_sha256": digest_file(raw_path), "training_code_sha256": digest_file(Path(__file__)), "seed": SEED,
        "selection_policy": "Rappel maximal sous FPR validation <= 1 %, puis AP, FPR et F1. Seuil ajusté sur validation uniquement.",
        "validation_fpr_limit": MAX_FPR, "candidates": records,
        "selected_candidate": selected["name"], "test": test_metrics,
        "test_baseline_most_frequent": baseline_metrics, "test_errors_by_family": family_errors,
        "model_path": str(model_path.relative_to(ROOT)), "model_sha256": digest_file(model_path),
        "model_reload_predictions_identical": True,
        "python_version": platform.python_version(), "package_versions": versions,
    }
    save_json(output / "results.json", result)
    save_json(output / "model_metadata.json", {k: v for k, v in result.items() if k not in {"candidates", "test_errors_by_family"}} | {"features": features, "threshold": threshold})
    write_report(output, preparation, split_manifest, result)
    LOG.info("event=test_final candidat=%s rappel=%.4f fpr=%.4f artefact=%s", selected["name"], test_metrics["recall"], test_metrics["false_positive_rate"], model_path)


def write_report(output, prep, splits, result):
    lines = [
        "# Préparation et premières expériences", "",
        "## Préparation mesurée", "",
        f"{prep['raw_rows']:,} lignes brutes ; {prep['feature_count']} variables conservées. Les deux ports réseau, l'index et la cible originale sont exclus des entrées.", "",
        f"{prep['binary_conflict_rows_removed']} lignes appartenant à {prep['binary_conflict_groups_removed']} groupes contradictoires normal/attaque sont mises en quarantaine. Puis {prep['duplicate_rows_removed_after_conflicts']:,} répétitions sont retirées. Il reste {prep['clean_rows']:,} connexions distinctes pour cette représentation.", "",
        "La déduplication change la distribution des classes. Ces résultats concernent les connexions distinctes retenues, pas la fréquence opérationnelle des attaques.", "",
        "| Partition | Lignes | Normal | Attaque |", "| --- | ---: | ---: | ---: |",
    ]
    for name, part in splits.items():
        lines.append(f"| {name} | {part['rows']} | {part['binary_counts'].get('0', 0)} | {part['binary_counts'].get('1', 0)} |")
    lines += ["", "Séparation 60/20/20, stratifiée sur la cible binaire, graine 42, zéro groupe identique commun aux partitions. Les traitements statistiques sont ajustés sur train uniquement. Les valeurs atypiques sont conservées ; log1p et standardisation sont utilisés pour la régression logistique. Les catégories inconnues sont prises en charge par l'encodeur.", "", "## Comparaison sur validation", "", "Le seuil de chaque candidat maximise le rappel avec au plus 1 % de fausses alertes sur validation. Ce seuil n'est pas une garantie de FPR en production. Deux valeurs de C et deux profondeurs de forêt sont comparées ; il s'agit d'une recherche initiale limitée.", "", "| Candidat | AP train | AP validation | Rappel validation | FPR validation | F1 validation |", "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for candidate in result["candidates"]:
        m = candidate["validation"]
        lines.append(f"| {candidate['name']} | {candidate['train']['average_precision']:.5f} | {m['average_precision']:.5f} | {m['recall']:.3%} | {m['false_positive_rate']:.3%} | {m['f1']:.5f} |")
    lines += ["", "AP désigne l'Average Precision (résumé de la courbe précision-rappel), et non une aire trapézoïdale. Les poids de classes sont calculés à partir de train.", "", f"## Test final du candidat retenu : {result['selected_candidate']}", "", "Le candidat et son seuil sont sélectionnés avant l'évaluation du test. Le test n'est évalué que pour ce candidat et la référence triviale ; il ne sert pas à les régler.", "", "| Modèle | AP | Précision | Rappel | F1 | FPR |", "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for name, m in [(result["selected_candidate"], result["test"]), ("Classe majoritaire systématique", result["test_baseline_most_frequent"])]:
        lines.append(f"| {name} | {m['average_precision']:.5f} | {m['precision']:.3%} | {m['recall']:.3%} | {m['f1']:.5f} | {m['false_positive_rate']:.3%} |")
    tnfp, fntp = result["test"]["confusion_matrix"]
    lines += ["", f"Matrice de confusion : {tnfp[0]} normaux correctement reconnus, {tnfp[1]} fausses alertes, {fntp[0]} attaques manquées et {fntp[1]} attaques détectées.", "", "## Erreurs par famille dans le test", "", "| Famille | Exemples | Erreurs |", "| --- | ---: | ---: |"]
    for family in result["test_errors_by_family"]:
        lines.append(f"| {family['family']} | {family['rows']} | {family['errors']} |")
    lines += ["", "Les effectifs rares ne permettent pas des conclusions solides par famille. Les groupes ayant plusieurs familles d'attaque mais une même cible binaire sont signalés par MULTIPLE_ATTACK_FAMILIES.", "", "## Reproductibilité et limites", "", f"Modèle et prétraitements sauvegardés ensemble : `{result['model_path']}`. Le rechargement reproduit exactement les scores contrôlés sur vingt exemples du test. Les empreintes du CSV, des partitions et du modèle, la graine et les versions des bibliothèques sont enregistrées dans les fichiers JSON associés.", "", "Les mesures proviennent d'un laboratoire. Les ports ont été retirés pour limiter les raccourcis propres au scénario ; d'autres caractéristiques peuvent encore identifier l'appareil ou la capture. Aucun horodatage ou identifiant de session vérifié ne permet une séparation temporelle ou par capture. Les quasi-doublons et la dépendance entre flux restent des limites. Un bon score sur ce découpage ne démontre pas une généralisation à de nouveaux appareils, à des attaques inconnues ou à un réseau réel.", "", "La contrainte de 1 % est un objectif expérimental de ce projet, à discuter selon le coût métier des alertes. Elle n'est pas une exigence chiffrée de l'enseignant.", "", "## Références", "", "- [RT-IoT2022, UCI, CC BY 4.0](https://archive.ics.uci.edu/dataset/942/rt-iot2022)", "- [Scikit-learn : prévention des fuites et pipelines](https://scikit-learn.org/stable/common_pitfalls.html)", "- [Scikit-learn : Average Precision](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.average_precision_score.html)", "", "MLflow, API, conteneurisation, CI/CD, monitoring et simulation de dérive restent à réaliser.", ""]
    (output / "rapport.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "reports/experimentation_01")
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to(ROOT / "reports"):
        raise ValueError("Le dossier de résultats doit se trouver dans reports/")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    run(output)


if __name__ == "__main__":
    main()
