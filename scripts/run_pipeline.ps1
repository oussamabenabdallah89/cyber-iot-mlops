param(
    [ValidatePattern('^[a-z0-9_]{1,40}$')][string]$Run = 'run_01',
    [ValidateRange(1024,65535)][int]$UiPort = 5056
)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$workRoot = Join-Path $projectRoot 'output/full-pipeline'
$proofRoot = Join-Path $projectRoot 'reports/pipeline'
if ((Test-Path (Join-Path $workRoot $Run)) -or (Test-Path (Join-Path $proofRoot $Run))) {
    throw 'Cette réalisation existe déjà. Choisir un nouvel identifiant avec -Run.'
}
New-Item -ItemType Directory -Force $workRoot, $proofRoot | Out-Null
$pipelineImage = 'cyber-iot-full-pipeline:0.1.0'
docker build --target pipeline -t $pipelineImage .
if ($LASTEXITCODE -ne 0) { throw 'Construction du pipeline échouée' }
$workMount = "type=bind,source=$workRoot,target=/app/output/full-pipeline"
$proofMount = "type=bind,source=$proofRoot,target=/app/reports/pipeline"
docker run --rm --mount $workMount --mount $proofMount $pipelineImage python scripts/run_full_pipeline.py --run $Run
if ($LASTEXITCODE -ne 0) { throw 'Pipeline échoué. Conserver ses preuves ; choisir un nouvel identifiant après correction.' }
$status = Get-Content -LiteralPath (Join-Path $proofRoot "$Run/status.json") -Raw | ConvertFrom-Json
if (-not $status.success) { throw 'Résultat du pipeline non vérifié' }
$uiName = 'cyber-iot-pipeline-ui-' + $Run.Replace('_','-')
$backendUri = "sqlite:////app/output/full-pipeline/$Run/mlflow.db"
docker run --detach --name $uiName --mount $workMount -p "127.0.0.1:${UiPort}:5056" $pipelineImage python -m mlflow server --host 0.0.0.0 --port 5056 --workers 1 --backend-store-uri $backendUri --no-serve-artifacts
if ($LASTEXITCODE -ne 0) { throw 'Entraînement terminé, mais lancement de la consultation MLflow échoué. Résultats conservés.' }
$uiReady = $false
for ($attempt = 0; $attempt -lt 30; $attempt++) {
    try {
        $response = Invoke-WebRequest -Uri "http://127.0.0.1:$UiPort/health" -TimeoutSec 2
        if ($response.StatusCode -eq 200) { $uiReady = $true; break }
    } catch { Start-Sleep -Seconds 1 }
}
@{recorded_at_utc=[DateTime]::UtcNow.ToString('o'); training_success=$true; ui_ready=$uiReady; ui_url="http://127.0.0.1:$UiPort"; container=$uiName} |
    ConvertTo-Json | Set-Content -Encoding utf8 -LiteralPath (Join-Path $proofRoot "$Run/launch.json")
if (-not $uiReady) { throw 'Modèle enregistré, mais interface MLflow non prête. Consulter les logs du conteneur de consultation.' }
Write-Output "Pipeline terminé et modèle enregistré. MLflow isolé : http://127.0.0.1:$UiPort"
Write-Output "Preuves : reports/pipeline/$Run ; artefacts : output/full-pipeline/$Run"
