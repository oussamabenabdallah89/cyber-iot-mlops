$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
New-Item -ItemType Directory -Force runtime | Out-Null
$passwordFile = Join-Path $projectRoot 'runtime/grafana_admin_password.txt'
if (-not (Test-Path -LiteralPath $passwordFile)) {
    $randomBytes = New-Object byte[] 32
    $generator = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $generator.GetBytes($randomBytes)
    $generator.Dispose()
    [System.IO.File]::WriteAllText($passwordFile, [Convert]::ToBase64String($randomBytes))
}
docker compose -f docker-compose.yml -f compose.monitoring.yml config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Configuration de monitoring invalide' }
docker compose -f docker-compose.yml -f compose.monitoring.yml up -d --build --wait --wait-timeout 180
if ($LASTEXITCODE -ne 0) { throw 'Démarrage incomplet : consulter les logs Compose' }
Write-Output 'Grafana : http://127.0.0.1:3000 — utilisateur admin'
Write-Output 'Mot de passe conservé dans runtime/grafana_admin_password.txt (hors Git).'
Write-Output 'Prometheus : http://127.0.0.1:9090'
