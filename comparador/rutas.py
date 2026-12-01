"""Rutas de datos del comparador (fuera de OneDrive)."""

import os
from pathlib import Path


def dir_datos() -> Path:
    r"""Devuelve %LOCALAPPDATA%\comparador_super, creándolo si no existe."""
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    ruta = Path(base) / "comparador_super"
    ruta.mkdir(parents=True, exist_ok=True)
    return ruta
