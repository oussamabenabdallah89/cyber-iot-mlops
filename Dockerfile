FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MLFLOW_DISABLE_TELEMETRY=true \
    MODEL_ARTIFACT_DIR=/app/deployment/model \
    PYTHONPATH=/app/src

WORKDIR /app
COPY requirements-docker-lock.txt ./
RUN python -m pip install --no-cache-dir --only-binary=:all: -r requirements-docker-lock.txt \
    && python -m pip check

COPY src/ ./src/
COPY configs/ ./configs/
COPY examples/ ./examples/
COPY README.md ./README.md
RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid app --create-home app \
    && mkdir -p /app/runtime \
    && chown app:app /app/runtime

FROM base AS pipeline
COPY Dockerfile ./Dockerfile
COPY scripts/ ./scripts/
CMD ["python", "scripts/run_full_pipeline.py"]

FROM base AS test
COPY Dockerfile ./Dockerfile
COPY requirements-dev-lock.txt .coveragerc pyproject.toml ./
RUN python -m pip install --no-cache-dir --only-binary=:all: -r requirements-dev-lock.txt
COPY tests/ ./tests/
COPY scripts/ ./scripts/
CMD ["python", "scripts/run_checks.py"]

FROM base AS runtime
COPY deployment/model/ ./deployment/model/
COPY deployment/manifest.json ./deployment/manifest.json
USER app
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --start-period=30s --retries=6 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=3)"]
CMD ["python", "-m", "uvicorn", "cyber_iot.api:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
