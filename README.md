# Comparador de supermercados

Comparador de precios de supermercados (Dia, Lidl, Condis). Todo en español.

Diseño en `docs/diseno.md`. Los datos se guardan fuera de OneDrive, en `%LOCALAPPDATA%\comparador_super\`.

## Desarrollo

```
py -3.14 -m venv .venv
.venv\Scripts\pip install -e .[dev]
.venv\Scripts\playwright install chromium
.venv\Scripts\pytest
```
