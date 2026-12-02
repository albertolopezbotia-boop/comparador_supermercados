# Lanza el comparador semanal (lo usa la tarea programada «Comparador semanal»).
$ErrorActionPreference = 'Stop'
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $raiz
$python = Join-Path $raiz '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    $logs = Join-Path $env:LOCALAPPDATA 'comparador_super\logs'
    New-Item -ItemType Directory -Force -Path $logs | Out-Null
    $mensaje = "$(Get-Date -Format s) No existe $python; crea el entorno (ver README, Desarrollo)."
    Add-Content -LiteralPath (Join-Path $logs 'semanal_error.log') -Value $mensaje
    Write-Host $mensaje
    exit 1
}
$env:PYTHONIOENCODING = 'utf-8'
& $python -m comparador.semanal --abrir
exit $LASTEXITCODE
