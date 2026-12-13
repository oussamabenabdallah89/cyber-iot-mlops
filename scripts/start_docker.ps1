$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
& "$projectRoot/.venv-mlflow/Scripts/python.exe" scripts/export_model_for_docker.py
if ($LASTEXITCODE -ne 0) { throw 'Export du modèle impossible' }
docker compose config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Configuration Compose invalide' }
docker compose up --detach --build --wait --wait-timeout 120
if ($LASTEXITCODE -ne 0) { throw 'Lancement Docker non validé : consulter docker compose logs' }
Write-Output 'API conteneurisée prête : http://127.0.0.1:8001/docs (port par défaut)'
