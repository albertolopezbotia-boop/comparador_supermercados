"""Tarea semanal: ejecuta el comparador, deja un log y avisa con un toast de Windows.

`python -m comparador.semanal [--abrir] [opciones de python -m comparador]`.
El aviso y el proceso son inyectables para probarlo sin navegador ni PowerShell.
"""

import contextlib
import os
import subprocess
import sys
import traceback
import webbrowser
from datetime import date
from pathlib import Path
from typing import Callable

from comparador import proceso
from comparador.alertas import frase_bajadas, resumen_habituales
from comparador.historico import frase
from comparador.rutas import dir_datos
from comparador.web.generar import Informe

LOGS_A_CONSERVAR = 12
TITULO = "Comparador semanal"

# Los textos llegan por variables de entorno: nunca se escriben dentro del script.
_SCRIPT_TOAST = r"""
$ErrorActionPreference = 'Stop'
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
$xml = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText04)
$nodos = $xml.GetElementsByTagName('text')
$nodos.Item(0).AppendChild($xml.CreateTextNode($env:COMPARADOR_TOAST_TITULO)) | Out-Null
$lineas = $env:COMPARADOR_TOAST_TEXTO -split "`n"
$nodos.Item(1).AppendChild($xml.CreateTextNode($lineas[0])) | Out-Null
if ($lineas.Count -gt 1) { $nodos.Item(2).AppendChild($xml.CreateTextNode($lineas[1])) | Out-Null }
$aviso = [Windows.UI.Notifications.ToastNotification]::new($xml)
$id = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($id).Show($aviso)
"""


def _eur(x: float) -> str:
    return f"{x:.2f}".replace(".", ",") + " €"


def mensaje_aviso(informe: Informe, codigo: int = 0) -> tuple[str, str]:
    """(título, texto): total de la cesta combinada más sana y, en otra línea, las bajadas de tus habituales.

    Con `codigo` distinto de 0 (ninguna tienda con cesta funcionó) el total no es fiable.
    """
    if codigo != 0:
        return TITULO, "No ha funcionado ninguna tienda con cesta; revisa el log."
    combinada = informe.cestas.combinada
    modo = "saludable" if "saludable" in combinada else next(iter(combinada), None)
    cesta = combinada.get(modo) if modo else None
    total = f"Cesta combinada (más sana): {_eur(cesta.total)}" if cesta else "Sin cesta combinada"
    comparacion = informe.comparacion(f"combinada:{modo}") if cesta else None
    if comparacion:
        total += f" ({frase(comparacion)})"
    bajadas = frase_bajadas(resumen_habituales(informe))
    return TITULO, f"{total}.\n{bajadas}" if bajadas else f"{total}."


def notificar_windows(titulo: str, texto: str) -> None:
    """Toast de Windows con PowerShell y las API WinRT integradas. Lanza si falla."""
    entorno = {**os.environ, "COMPARADOR_TOAST_TITULO": titulo,
               "COMPARADOR_TOAST_TEXTO": texto}
    resultado = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _SCRIPT_TOAST],
        env=entorno, capture_output=True, text=True, timeout=60, check=False)
    if resultado.returncode != 0:
        raise OSError(f"PowerShell devolvió {resultado.returncode}: {resultado.stderr.strip()}")


def rotar_logs(directorio: Path, conservar: int = LOGS_A_CONSERVAR) -> None:
    """Borra los `semanal_*.log` más antiguos, dejando los `conservar` últimos."""
    logs = sorted(Path(directorio).glob("semanal_*.log"))
    for viejo in logs[:max(0, len(logs) - conservar)]:
        viejo.unlink(missing_ok=True)


class _Duplicado:
    """Escribe a la vez en la consola y en el log."""

    def __init__(self, *destinos):
        self.destinos = destinos

    def write(self, texto):
        for d in self.destinos:
            try:
                d.write(texto)
            except (OSError, ValueError, UnicodeError):
                pass
        return len(texto)

    def flush(self):
        for d in self.destinos:
            try:
                d.flush()
            except (OSError, ValueError):
                pass


def ejecutar_semanal(argv: list[str] | None = None, *,
                     notificador: Callable[[str, str], None] = notificar_windows,
                     principal: Callable = proceso.main,
                     dir_logs: Path | None = None, hoy: str | None = None,
                     abrir_pagina: Callable[[str], object] = webbrowser.open) -> int:
    """Devuelve el código de salida de `principal`. `--abrir` abre la página al final."""
    argv = list(sys.argv[1:] if argv is None else argv)
    abrir = "--abrir" in argv
    argv = [a for a in argv if a != "--abrir"]
    dir_logs = Path(dir_logs) if dir_logs else dir_datos() / "logs"
    capturado: list[tuple[Informe, Path]] = []
    codigo = 1
    errores_log: list[str] = []
    try:
        dir_logs.mkdir(parents=True, exist_ok=True)
        log = open(dir_logs / f"semanal_{hoy or date.today().isoformat()}.log", "a",
                   encoding="utf-8")
    except OSError as exc:
        log = None
        errores_log.append(f"No se pudo abrir el log: {exc}")
    try:
        destinos = [sys.stdout] + ([log] if log else [])
        with contextlib.redirect_stdout(_Duplicado(*destinos)):
            for e in errores_log:
                print(e)
            try:
                codigo = principal(["--sin-abrir", *argv],
                                   al_terminar=lambda i, h: capturado.append((i, h)))
            except Exception:
                print(f"Error en la tarea semanal:\n{traceback.format_exc()}")
                codigo = 1
            print(f"Código de salida: {codigo}")
            if capturado:
                informe, html = capturado[0]
                titulo, texto = mensaje_aviso(informe, codigo)
                try:
                    notificador(titulo, texto)
                except Exception as exc:
                    print(f"No se pudo mostrar el aviso de Windows: {exc}")
                if abrir:
                    try:
                        abrir_pagina(Path(html).resolve().as_uri())
                    except Exception as exc:
                        print(f"No se pudo abrir la página: {exc}")
    finally:
        if log:
            log.close()
        try:
            rotar_logs(dir_logs)
        except OSError:
            pass  # la rotación nunca cambia el código de salida
    return codigo


def main(argv: list[str] | None = None) -> int:
    return ejecutar_semanal(argv)


if __name__ == "__main__":
    sys.exit(main())
