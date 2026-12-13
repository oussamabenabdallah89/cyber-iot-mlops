"""Modèle MLflow conservant le seuil de décision choisi en validation."""

import joblib
import mlflow.pyfunc
import numpy as np
import pandas as pd


class IntrusionDetector(mlflow.pyfunc.PythonModel):
    def load_context(self, context):
        self.bundle = joblib.load(context.artifacts["bundle"])

    def predict(self, context, model_input, params=None):
        if not isinstance(model_input, pd.DataFrame) or model_input.empty:
            raise ValueError("Un tableau non vide de connexions est requis")
        features = self.bundle["features"]
        missing = set(features) - set(model_input.columns)
        extra = set(model_input.columns) - set(features)
        if missing or extra:
            raise ValueError(f"Schéma invalide : absentes={sorted(missing)}, supplémentaires={sorted(extra)}")
        frame = model_input.loc[:, features].copy()
        categorical = self.bundle["pipeline"].named_steps["preprocess"].transformers_[1][2]
        numeric = [column for column in features if column not in categorical]
        for column in numeric:
            frame[column] = pd.to_numeric(frame[column], errors="raise")
        if frame.isna().any().any() or not np.isfinite(frame[numeric].to_numpy()).all():
            raise ValueError("Valeurs manquantes ou non finies")
        if (frame[numeric] < 0).any().any():
            raise ValueError("Les mesures numériques doivent être positives ou nulles")
        for column in categorical:
            if not frame[column].map(lambda value: isinstance(value, str) and bool(value.strip())).all():
                raise ValueError(f"Catégorie invalide : {column}")
        scores = self.bundle["pipeline"].predict_proba(frame)[:, 1]
        predictions = (scores >= self.bundle["threshold"]).astype("int64")
        return pd.DataFrame({
            "attack_score": scores,
            "prediction": predictions,
            "label": np.where(predictions == 1, "suspect", "normal"),
        }, index=model_input.index)
