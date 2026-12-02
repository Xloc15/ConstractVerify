$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$repoRoot = Split-Path -Parent $PSScriptRoot
$backendRoot = Join-Path $repoRoot 'backend'
$envPath = Join-Path $repoRoot '.env'
$pythonPath = Join-Path $backendRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $envPath)) {
    throw 'Missing .env. Copy .env.example to .env and configure the provider.'
}
if (-not (Test-Path -LiteralPath $pythonPath)) {
    throw 'Missing backend virtual environment. Run uv sync in backend first.'
}
Push-Location $backendRoot
try {
    & $pythonPath -m uvicorn app.main:app --reload --port 8000 --env-file $envPath
    if ($LASTEXITCODE -ne 0) { throw "Backend exited with code $LASTEXITCODE" }
} finally {
    Pop-Location
}
