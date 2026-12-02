# DEV-06: propuesta de versión de Python (PROPUESTA, no fijada)

Fecha: 2-dic-2026. Estado: **PROPUESTA** para decisión de arquitectura. No se ha tocado `pyproject.toml` (hoy `requires-python = ">=3.14"`, heredado del equipo local).

## 1. Evidencia en este equipo

| Intérprete | Detectado | Construye (wheel + sdist) | Instala | Tests del dominio |
|---|---|---|---|---|
| 3.14.7 (`py -0p`: único) | sí | sí | sí | 228 pasan (`python scripts/verificar_instalacion.py --python 3.14`) |
| 3.13, 3.12, 3.11 | **no** (`py -3.13`/`-3.12`/`-3.11`: «No suitable Python runtime found») | no probado | no probado | no probado |

Solo 3.14 está demostrado. No se instalaron intérpretes nuevos (restricción de la tarea). Para verificar otra versión basta instalarla y ejecutar `python scripts/verificar_instalacion.py --python 3.13` (acepta versión del lanzador o ruta a `python.exe`). Suite completa en 3.14: 1201 passed, 3 deselected.

## 2. Requisitos de las dependencias (PyPI, consulta del 2-dic-2026)

| Paquete | Versión usada | `Requires-Python` |
|---|---|---|
| rapidfuzz | 3.14.7 | >=3.11 |
| PyYAML | 6.0.4 | >=3.10 |
| Jinja2 / MarkupSafe | 3.1.6 / 3.0.4 | >=3.7 / >=3.9 |
| playwright (+ greenlet) | 1.65.3 (3.5.6) | >=3.10 |
| pytest / build / setuptools | 9.2.0 / 1.6.1 / 84.2.1 | >=3.10 |

El suelo de dependencias es **3.11** (rapidfuzz), que usa el dominio (`emparejar`).

## 3. Sintaxis y librería usadas (análisis con vermin)

- `src/smart_shopping` (dominio y personal): sintaxis compatible desde 3.9 en el análisis estático (no usa `match`); en la práctica el suelo lo marca rapidfuzz (3.11).
- `comparador/` (prototipo): **3.11**, por `tomllib` en `proceso.py`; los tests también (`test_empaquetado.py` usa `tomllib`).
- No se usa nada de 3.12–3.14 (ni `type X =`, ni f-strings anidadas nuevas, ni `itertools.batched`, ni plantillas t-strings). Nada obliga a 3.14.
- Fin de soporte (calendario oficial de CPython): 3.11 oct-2027, 3.12 oct-2028, 3.13 oct-2029, 3.14 oct-2030.

## 4. Propuesta

- **Mínima (PROPUESTA): 3.11.** Es el suelo técnico real (rapidfuzz, `tomllib`). Pendiente de confirmar ejecutando el script con un 3.11 (no instalado aquí).
- **Recomendada (PROPUESTA): 3.14 mientras sea la única verificada** (construye, instala y pasa los tests; entorno local actual; soporte hasta 2030). Si el despliegue servidor prefiere imágenes más extendidas, 3.12 o 3.13 son candidatas razonables: el código no exige 3.14, pero hay que **verificarlas con el script antes de recomendarlas**; con evidencia actual no se justifica fijar ninguna.
- Reproducibilidad: faltan lockfile y límites superiores/inferiores en `dependencies` (hoy sin versión). Recomendable congelar `pip list --format=freeze` del entorno verificado (ver `evidencia_instalacion.md`) o usar un fichero de restricciones, y ejecutar la matriz del script en CI cuando exista.
- Pasos si se aprueba: (1) instalar 3.11–3.13 y ejecutar la matriz; (2) bajar `requires-python` a `>=3.11` solo si todas pasan; (3) añadir clasificadores y CI.
