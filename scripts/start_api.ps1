$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$env:MLFLOW_DISABLE_TELEMETRY = 'true'
& "$projectRoot/.venv-mlflow/Scripts/python.exe" -m uvicorn cyber_iot.api:app --app-dir src --host 127.0.0.1 --port 8000 --workers 1
exit $LASTEXITCODE
