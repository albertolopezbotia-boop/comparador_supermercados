# Lanza el comparador semanal (lo usa la tarea programada «Comparador semanal»).
$ErrorActionPreference = 'Stop'
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $raiz
$env:PYTHONIOENCODING = 'utf-8'
& (Join-Path $raiz '.venv\Scripts\python.exe') -m comparador.semanal --abrir
exit $LASTEXITCODE
