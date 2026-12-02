# Compatibilidad con versiones de Python (decisión 3.4)

`requires-python = ">=3.14"` se mantiene sin cambios. Esto documenta la evidencia de qué ocurre con 3.11, 3.12 y 3.13.

## Entorno
- Base: commit `b166d7d` (rama `hito2-preparacion`) más el cambio de `scripts/verificar_instalacion.py` de este commit.
- SO: Windows 11 Pro 10.0.26200, x86_64.
- Intérpretes: 3.14.7 (del sistema, sin tocar) y, instalados con `uv python install 3.11 3.12 3.13` a nivel de usuario (sin administrador, sin `--default`, sin cambiar el PATH): 3.11.16, 3.12.14, 3.13.15 (en `<USER>\AppData\Roaming\uv\python\`).

## Matriz (dominio: `smart_shopping.domain`, `smart_shopping.personal`, `comparador`)

| Python | Construcción (wheel + sdist) | Instalación de dependencias | Imports (13 módulos) | Pruebas del dominio | Compilación sintáctica prototipo (`comparador/`, 29 ficheros) y `src/` (19) |
|---|---|---|---|---|---|
| 3.11.16 | OK | OK (con `--ignore-requires-python`) | OK | 249 passed, 13 deselected, 0 failed | OK, 0 errores |
| 3.12.14 | OK | OK (con `--ignore-requires-python`) | OK | 249 passed, 13 deselected, 0 failed | OK, 0 errores |
| 3.13.15 | OK | OK (con `--ignore-requires-python`) | OK | 249 passed, 13 deselected, 0 failed | OK, 0 errores |
| 3.14.7 | OK | OK (sin opción) | OK | 249 passed, 13 deselected, 0 failed | OK, 0 errores |

Las 13 pruebas deseleccionadas son las marcadas `prototipo` (no se ejecutan en el venv de instalación limpia).

Dependencias resueltas (idénticas en las cuatro versiones, ver `dependencias_verificadas_py3XX.txt`): rapidfuzz 3.14.7, PyYAML 6.0.4, Jinja2 3.1.6, playwright 1.65.3, greenlet 3.5.6. Todas tienen wheel para 3.11 a 3.14 en Windows.

## Incompatibilidades encontradas
- Única bloqueante y artificial: pip rechaza el wheel en 3.11 a 3.13 por `requires-python >=3.14`. Con `--ignore-requires-python` todo funciona.
- No se ha encontrado ninguna incompatibilidad de sintaxis, de librerías ni de dependencias en 3.11 a 3.13.
- Límites de la evidencia: la compilación del prototipo es solo sintáctica (`compile()` de cada fichero; no ejecuta código). La suite completa (incluidas las pruebas `prototipo`, que dependen del repo, `config/` y de playwright con navegador) solo se ha ejecutado en 3.14 (en el `.venv`: 1349 passed, 7 skipped, 3 deselected). Playwright se instala pero no se ha lanzado un navegador en 3.11 a 3.13. Solo Windows; no se ha probado Linux ni macOS.

## PROPUESTA (no aplicada)
PROPUESTA: con esta evidencia, el mínimo defendible para el dominio (paquete, imports y 249 pruebas) sería 3.11. Para el prototipo (scraping con playwright) solo hay evidencia sintáctica, así que si se baja el mínimo conviene primero ejecutar la suite completa en 3.11 y comprobar el uso real de playwright. Mientras no se haga, se mantiene `>=3.14`. Si se decide bajarlo, habría que cambiar `requires-python` y añadir 3.11 a 3.13 a la CI.

## Cómo reproducirlo
Desde la raíz del repo (el script construye en un temporal, no ensucia el repo):

```
uv python install 3.11 3.12 3.13          # solo usuario
uv python find 3.11                        # ruta del intérprete

# 3.14 (cumple requires-python)
python scripts/verificar_instalacion.py --python 3.14 --congelar docs/hito2/dependencias_verificadas_py314.txt --informe docs/hito2/informe_verificacion_py314.txt

# 3.11 a 3.13: --ignorar-requires-python (solo verificación; pasa --ignore-requires-python a pip)
python scripts/verificar_instalacion.py --python <RUTA_PYTHON_3.11> --ignorar-requires-python --congelar docs/hito2/dependencias_verificadas_py311.txt --informe docs/hito2/informe_verificacion_py311.txt
```

Compilación sintáctica (ejecutar con cada intérprete, `-I`, desde la raíz): recorrer `src/` y `comparador/` con `compile(texto, ruta, "exec")` y contar errores.

Informes de las ejecuciones: `informe_verificacion_py311.txt` a `py314.txt`.

## Reproducir el conjunto de dependencias verificado
- `dependencias_verificadas_py311.txt` a `py314.txt`: `pip freeze` del venv aislado de instalación de cada versión (sin el paquete `comparador`, sin rutas locales). Son idénticos entre sí.
- `dependencias_verificadas_py314_venv_trabajo.txt`: `pip freeze` del `.venv` de trabajo (3.14); la línea editable se sustituye por un marcador. Difiere en playwright 1.65.2 y rapidfuzz 3.14.6 (versiones instaladas antes en el `.venv`).
- Para recrear: `python -m venv v && v\Scripts\python -m pip install -r docs/hito2/dependencias_verificadas_py314.txt && v\Scripts\python -m pip install --no-deps .` (añadir `--ignore-requires-python` solo en 3.11 a 3.13). No hay lockfile.
