<#
.SYNOPSIS
Registra la tarea programada «Comparador semanal» para el usuario actual.
.DESCRIPTION
Solo se ejecuta con el usuario con la sesion iniciada (hace falta el navegador visible),
sin guardar contrasena y sin permisos de administrador. Usa -WhatIf para ver que haria.
.EXAMPLE
.\scripts\registrar_tarea.ps1 -Dia Sunday -Hora 18:00 -WhatIf
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [ValidateSet('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')]
    [string]$Dia = 'Sunday',
    [ValidatePattern('^([01]\d|2[0-3]):[0-5]\d$')]
    [string]$Hora = '18:00',
    # Añade --con-coche: incluye Mercadona (tienda a la que hay que ir en coche).
    [switch]$ConCoche
)
$ErrorActionPreference = 'Stop'
$nombre = 'Comparador semanal'
$script = Join-Path $PSScriptRoot 'tarea_semanal.ps1'
$argumentos = "-NoProfile -ExecutionPolicy Bypass -File `"$script`""
if ($ConCoche) { $argumentos += ' -ConCoche' }
$accion = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $argumentos `
    -WorkingDirectory (Split-Path -Parent $PSScriptRoot)
$disparador = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $Dia -At $Hora
$usuario = "$env:USERDOMAIN\$env:USERNAME"
$principal = New-ScheduledTaskPrincipal -UserId $usuario -LogonType Interactive -RunLevel Limited
$ajustes = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 2)
if ($PSCmdlet.ShouldProcess($nombre, "Registrar tarea cada $Dia a las $Hora (usuario $usuario)")) {
    Register-ScheduledTask -TaskName $nombre -Action $accion -Trigger $disparador `
        -Principal $principal -Settings $ajustes -Force | Out-Null
    Write-Host "Tarea '$nombre' registrada: cada $Dia a las $Hora."
}
