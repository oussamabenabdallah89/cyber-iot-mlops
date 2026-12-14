"""API locale : version de registre figée, entrées strictes et logs structurés."""

import hashlib
import json
import logging
import math
import os
import time
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Annotated, Any, Callable, Literal

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, create_model

from cyber_iot.monitoring import ServiceMetrics

ROOT = Path(__file__).resolve().parents[2]
CONFIG = json.loads((ROOT / "configs/serving.json").read_text(encoding="utf-8"))
EXAMPLE = json.loads((ROOT / "examples/predict_request.json").read_text(encoding="utf-8"))
LOG = logging.getLogger("cyber_iot.api")
NumericMeasure = Annotated[float, Field(strict=True, ge=0, le=float(np.finfo(np.float32).max), allow_inf_nan=False)]
Category = Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=64)]
# Les alias préservent les noms d'origine, notamment les points dans les noms.
ConnectionFeatures = create_model(
    "ConnectionFeatures", __config__=ConfigDict(extra="forbid"),
    **{f"feature_{index}": (Category if name in CONFIG["categorical_features"] else NumericMeasure, Field(alias=name)) for index, name in enumerate(CONFIG["features"])},
)


class PredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [EXAMPLE]})
    features: ConnectionFeatures


class PredictionResponse(BaseModel):
    request_id: str
    model_name: str
    model_version: str
    decision_threshold: float
    attack_score: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
    prediction: Literal[0, 1]
    label: Literal["normal", "suspect"]


@dataclass
class Detector:
    model: Any
    name: str
    version: str
    threshold: float
    source_sha256: str
    origin: str = "mlflow_registry"


def configure_logging():
    if LOG.handlers:
        return
    (ROOT / "runtime").mkdir(exist_ok=True)
    handler = RotatingFileHandler(ROOT / "runtime/api.jsonl", maxBytes=5_000_000, backupCount=2, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(message)s"))
    LOG.addHandler(handler)
    LOG.setLevel(logging.INFO)
    LOG.propagate = False


def event(name, level=logging.INFO, **context):
    LOG.log(level, json.dumps({"timestamp_utc": datetime.now(timezone.utc).isoformat(), "level": logging.getLevelName(level), "component": "api", "event": name, **context}, ensure_ascii=False, allow_nan=False))


def load_registry_model():
    import mlflow
    import mlflow.artifacts
    import mlflow.pyfunc
    from mlflow.tracking import MlflowClient

    os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")
    exported_path = os.environ.get("MODEL_ARTIFACT_DIR")
    if exported_path:
        return load_model_directory(Path(exported_path), "mlflow_registry_export")
    tracking_uri = os.environ.get("MLFLOW_TRACKING_URI", f"sqlite:///{(ROOT / 'runtime/mlflow.db').as_posix()}")
    mlflow.set_tracking_uri(tracking_uri)
    client = MlflowClient()
    name, version = CONFIG["model_name"], CONFIG["model_version"]
    registered = client.get_model_version(name, version)
    if registered.status != "READY" or registered.tags.get("source_model_sha256") != CONFIG["source_model_sha256"]:
        raise ValueError("Version indisponible ou provenance différente de la configuration")
    uri = f"models:/{name}/{version}"
    artifact_dir = Path(mlflow.artifacts.download_artifacts(artifact_uri=uri)).resolve()
    return load_model_directory(artifact_dir, "mlflow_registry")


def load_model_directory(artifact_dir: Path, origin: str):
    import mlflow.pyfunc
    from mlflow.models import Model

    artifact_dir = artifact_dir.resolve()
    description = Model.load(str(artifact_dir / "MLmodel"))
    bundle_path = (artifact_dir / description.flavors["python_function"]["artifacts"]["bundle"]["path"]).resolve()
    if not bundle_path.is_relative_to(artifact_dir):
        raise ValueError("Chemin de modèle hors de son artefact")
    if hashlib.sha256(bundle_path.read_bytes()).hexdigest() != CONFIG["source_model_sha256"]:
        raise ValueError("Empreinte du modèle différente de la configuration")
    if origin == "mlflow_registry_export":
        # L'inférence autonome utilise les logs du service, sans base de tracing MLflow.
        mlflow.tracing.disable()
    model = mlflow.pyfunc.load_model(str(artifact_dir))
    bundle = model.unwrap_python_model().bundle
    if bundle["features"] != CONFIG["features"] or bundle["threshold"] != CONFIG["decision_threshold"]:
        raise ValueError("Schéma ou seuil différent de la configuration de service")
    return Detector(model, CONFIG["model_name"], CONFIG["model_version"], bundle["threshold"], CONFIG["source_model_sha256"], origin)


def create_app(loader: Callable[[], Detector] = load_registry_model):
    @asynccontextmanager
    async def lifespan(app):
        configure_logging()
        app.state.detector = None
        event("service_starting")
        try:
            app.state.detector = loader()
            detector = app.state.detector
            event("model_loaded", model_name=detector.name, model_version=detector.version)
            app.state.metrics.loaded(detector)
        except Exception as exc:
            # Le diagnostic technique est local ; aucun chemin ou détail interne dans HTTP.
            event("model_load_failed", level=logging.ERROR, error_type=type(exc).__name__)
        yield
        app.state.metrics.ready.set(0)
        event("service_stopped")

    app = FastAPI(
        title="Cyber-IoT - API de détection", version="0.1.0",
        description="Détecteur expérimental de connexions suspectes. Le score d'attaque n'est pas une probabilité calibrée. Les 81 mesures décrivent un flux réseau ; aucune capture réseau en direct n'est effectuée.",
        lifespan=lifespan,
    )
    app.state.metrics = ServiceMetrics()

    @app.middleware("http")
    async def trace_request(request: Request, call_next):
        request.state.request_id = uuid.uuid4().hex
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception as exc:
            event("request_failed", level=logging.ERROR, request_id=request.state.request_id, error_type=type(exc).__name__)
            response = JSONResponse(status_code=500, content={"detail": "Erreur interne du service", "request_id": request.state.request_id})
        response.headers["X-Request-ID"] = request.state.request_id
        duration = time.perf_counter() - started
        route = getattr(request.scope.get("route"), "path", "__unmatched__")
        app.state.metrics.request(request.method, route, response.status_code, duration)
        if route != "/metrics":
            event("http_request", request_id=request.state.request_id, method=request.method, path=route, status=response.status_code, duration_ms=round(duration * 1000, 3))
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        errors = [{"loc": list(error["loc"]), "type": error["type"], "msg": error["msg"]} for error in exc.errors()]
        event("input_rejected", level=logging.WARNING, request_id=request.state.request_id, error_count=len(errors))
        return JSONResponse(status_code=422, content={"detail": errors, "request_id": request.state.request_id})

    def require_detector(request):
        detector = getattr(request.app.state, "detector", None)
        if detector is None:
            raise HTTPException(status_code=503, detail="Modèle indisponible : le service n'est pas prêt")
        return detector

    @app.get("/health", summary="Vérifier que le service répond", tags=["État"])
    def health():
        return {"status": "alive"}

    @app.get("/metrics", include_in_schema=False)
    def metrics():
        return Response(content=app.state.metrics.render(), headers={"Content-Type": CONTENT_TYPE_LATEST})

    @app.get("/ready", summary="Vérifier que le modèle est chargé", tags=["État"])
    def ready(request: Request):
        detector = require_detector(request)
        return {"status": "ready", "model_name": detector.name, "model_version": detector.version}

    @app.get("/model", summary="Identifier le modèle et son contrat", tags=["Modèle"])
    def model_info(request: Request):
        detector = require_detector(request)
        return {
            "model_name": detector.name, "model_version": detector.version,
            "model_uri": f"models:/{detector.name}/{detector.version}",
            "model_origin": detector.origin,
            "decision_threshold": detector.threshold, "feature_count": len(CONFIG["features"]),
            "source_model_sha256": detector.source_sha256,
            "score_description": "Score d'attaque non calibré ; 1 désigne la classe suspecte",
        }

    @app.post("/predict", response_model=PredictionResponse, summary="Analyser une connexion réseau", tags=["Prédiction"], responses={422: {"description": "Entrées invalides"}, 503: {"description": "Modèle indisponible"}, 500: {"description": "Erreur interne d'inférence"}})
    def predict(payload: PredictionRequest, request: Request):
        detector = require_detector(request)
        frame = pd.DataFrame([payload.features.model_dump(by_alias=True)], columns=CONFIG["features"])
        try:
            result = detector.model.predict(frame).iloc[0]
            score = float(result.attack_score)
            if not math.isfinite(score) or not 0 <= score <= 1:
                raise ValueError("Score produit invalide")
            prediction = int(score >= detector.threshold)
            if int(result.prediction) != prediction or result.label != ("suspect" if prediction else "normal"):
                raise ValueError("Décision du modèle incohérente avec son seuil")
        except Exception as exc:
            event("prediction_failed", level=logging.ERROR, request_id=request.state.request_id, model_version=detector.version, error_type=type(exc).__name__)
            raise HTTPException(status_code=500, detail="La prédiction a échoué") from exc
        event("prediction", request_id=request.state.request_id, model_version=detector.version, prediction=prediction, attack_score=score)
        app.state.metrics.prediction(score, "suspect" if prediction else "normal", payload.features.model_dump(by_alias=True))
        return PredictionResponse(request_id=request.state.request_id, model_name=detector.name, model_version=detector.version, decision_threshold=detector.threshold, attack_score=score, prediction=prediction, label="suspect" if prediction else "normal")

    return app


app = create_app()
