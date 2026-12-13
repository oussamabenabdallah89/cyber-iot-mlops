$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$env:MLFLOW_DISABLE_TELEMETRY = 'true'
$databasePath = (Join-Path $projectRoot 'runtime/mlflow.db').Replace('\', '/')
$artifactPath = ([System.Uri](Join-Path $projectRoot 'runtime/artifacts')).AbsoluteUri
& "$projectRoot/.venv-mlflow/Scripts/python.exe" -m mlflow server --host 127.0.0.1 --port 5055 --workers 1 --backend-store-uri "sqlite:///$databasePath" --default-artifact-root $artifactPath --no-serve-artifacts
exit $LASTEXITCODE
