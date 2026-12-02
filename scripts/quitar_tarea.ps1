# Elimina la tarea programada «Comparador semanal». Admite -WhatIf.
[CmdletBinding(SupportsShouldProcess = $true)]
param()
$ErrorActionPreference = 'Stop'
$nombre = 'Comparador semanal'
if (-not (Get-ScheduledTask -TaskName $nombre -ErrorAction SilentlyContinue)) {
    Write-Host "La tarea '$nombre' no existe."
    exit 0
}
if ($PSCmdlet.ShouldProcess($nombre, 'Eliminar tarea')) {
    Unregister-ScheduledTask -TaskName $nombre -Confirm:$false
    Write-Host "Tarea '$nombre' eliminada."
}
