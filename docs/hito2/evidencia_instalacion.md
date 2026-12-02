# Hito 2: evidencia de instalación limpia (decisión 3.3)

Fecha: 2-dic-2026. Rama `hito2-preparacion`. Python 3.14.7. Commit base: `7467c18` más el commit de esta evidencia (la verificación se ejecutó sobre la copia del árbol de trabajo con esos cambios).

Comando: `.venv\Scripts\python scriptserificar_instalacion.py --demostrar-prototipo --informe FICHERO` (el registro completo está al final; rutas sustituidas por `<REPO>` y `<TEMP>`).

## Resultado

- Wheel y sdist construidos; 13 módulos importados desde `site-packages` con `python -I`.
- Subconjunto instalable (venv aislado, sin el repo y **sin `config/`**): **249 passed, 13 deselected** con `-m "not prototipo"`.
- Ficheros del subconjunto: `test_formatos`, `test_nucleo_regresion`, `test_cantidad_unidades`, `test_normalizadores`, `test_costes`, `test_dominio_emparejar`, `test_dominio_lista`. No se copia `config/`; solo `tests/fixtures/nucleo` (incluye `reglas/`, copia congelada de `sinonimos.yaml`, `pesos_medios.csv` y `vida_util.csv` que el test lee y pasa como datos).
- Los 13 deseleccionados son las pruebas `prototipo` de `test_costes.py` que leen `config/vida_util.csv` real.

## Qué fue de los 185 fallos anteriores

En la verificación del Hito 1, `test_emparejar.py` y `test_lista.py` (204 pruebas) daban 185 fallos fuera del repo. No eran fallos del dominio:

1. `smart_shopping.domain.emparejar` y `smart_shopping.domain.lista` no tienen rutas ni leen configuración (comprobado con pruebas `ast` en `test_dominio_emparejar.py` y `test_dominio_lista.py`: no importan `pathlib`, `os`, `yaml`, `csv`, `sqlite3` ni `comparador`, y no llaman a `open`). Reciben `ReglasEmparejamiento` (vía `construir_reglas(dict)`) y filas/pesos como datos.
2. Los fallos venían de las pruebas del prototipo: `test_emparejar.py` usa `comparador.emparejar`, que carga `config/sinonimos.yaml` por ruta relativa al repo, y `test_lista.py` lee `config/pesos_medios.csv` y `lista.ejemplo.csv`. Ahora ambos ficheros llevan `pytestmark = pytest.mark.prototipo` y NO están en el subconjunto instalable.
3. Demostración reproducible (`--demostrar-prototipo`, bloque informativo del registro): ejecutadas sin el repo, esas dos suites dan **186 failed, 18 passed** (una más que antes porque ahora tampoco se copia `config/`). Las mismas pruebas pasan en el repo: `204 passed`.
4. Cobertura del dominio sin el repo: 35 pruebas nuevas (`test_dominio_emparejar.py`: 17 y `test_dominio_lista.py`: 18) construyen las reglas y filas desde datos embebidos y pasan en el venv aislado.

Además, la comprobación sin `config/` destapó 4 pruebas más que dependían de ella: dos de `test_costes.py` (vida útil real, ahora `prototipo`) y las dos de `test_nucleo_regresion.py` (ahora leen la copia congelada `tests/fixtures/nucleo/reglas/`, con los mismos totales).

## Qué pruebas son de cada tipo

| Tipo | Pruebas | Dónde se ejecutan |
|---|---|---|
| Dominio instalable | `test_dominio_emparejar`, `test_dominio_lista`, `test_formatos`, `test_cantidad_unidades`, `test_normalizadores`, `test_nucleo_regresion`, `test_costes` (salvo 2 `prototipo`) | repo y venv aislado |
| Prototipo (`-m prototipo`, 220 pruebas) | `test_emparejar`, `test_lista` (completos), `test_prototipo_cantidad_envase`, 2 de `test_costes` (`vida_util` real) | solo en el repo |

Suite completa en el repo: `1238 passed, 3 deselected` (las 3 `en_vivo`).

## Registro

```
## Verificación de instalación limpia (<TEMP>)
$ <REPO>\.venv\Scripts\python.exe -m venv <TEMP>\venv
$ <TEMP>\venv\Scripts\python.exe -c import sys; print(sys.version)
  3.14.7 (tags/v3.14.7:823f032, Aug  5 2026, 10:51:32) [MSC v.1944 64 bit (AMD64)]
$ <TEMP>\venv\Scripts\python.exe -m pip install -q build pytest
  [notice] A new release of pip is available: 26.2.1 -> 26.3
  [notice] To update, run: <TEMP>\venv\Scripts\python.exe -m pip install --upgrade pip
$ <TEMP>\venv\Scripts\python.exe -m build --outdir <TEMP>\dist <TEMP>\fuente
  ...
  * Installed build dependency versions:
    - setuptools==84.2.1
  * Building wheel...
  warning: build_py: byte-compiling is disabled, skipping.
  
  warning: install_lib: byte-compiling is disabled, skipping.
artefactos: comparador-0.1.0-py3-none-any.whl, comparador-0.1.0.tar.gz
$ <REPO>\.venv\Scripts\python.exe -m venv <TEMP>\venv_instalado
$ <TEMP>\venv_instalado\Scripts\python.exe -m pip install -q <TEMP>\dist\comparador-0.1.0-py3-none-any.whl pytest
  [notice] A new release of pip is available: 26.2.1 -> 26.3
  [notice] To update, run: <TEMP>\venv_instalado\Scripts\python.exe -m pip install --upgrade pip
$ <TEMP>\venv_instalado\Scripts\python.exe -m pip list --format=freeze
  colorama==0.4.6
  comparador==0.1.0
  greenlet==3.5.6
  iniconfig==2.3.1
  Jinja2==3.1.6
  MarkupSafe==3.0.4
  packaging==26.4
  pip==26.2.1
  playwright==1.65.3
  pluggy==1.7.0
  Pygments==2.21.0
  pytest==9.2.0
  PyYAML==6.0.4
  RapidFuzz==3.14.7
$ <TEMP>\venv_instalado\Scripts\python.exe -I -c 
import importlib, pkgutil, sys
import smart_shopping, smart_shopping.domain, smart_shopping.personal
import comparador
print("python", sys.version.split()[0])
print("smart_shopping en", smart_shopping.__file__)
assert "site-packages" in smart_shopping.__file__, "no se importa desde el paquete instalado"
n = 0
for pkg in (smart_shopping.domain, smart_shopping.personal):
    importlib.import_module(pkg.__name__)
    for m in pkgutil.iter_modules(pkg.__path__):
        importlib.import_module(f"{pkg.__name__}.{m.name}")
        n += 1
        print("  ok", f"{pkg.__name__}.{m.name}")
print("modulos importados:", n)

  python 3.14.7
  smart_shopping en <TEMP>\venv_instalado\Lib\site-packages\smart_shopping\__init__.py
    ok smart_shopping.domain.alertas
    ok smart_shopping.domain.cestas
    ok smart_shopping.domain.costes
    ok smart_shopping.domain.emparejar
    ok smart_shopping.domain.formatos
    ok smart_shopping.domain.historico
    ok smart_shopping.domain.lista
    ok smart_shopping.domain.modelo
    ok smart_shopping.domain.ofertas
    ok smart_shopping.domain.texto
    ok smart_shopping.domain.unidades
    ok smart_shopping.domain.valorar
    ok smart_shopping.personal.cupones
  modulos importados: 13
$ <TEMP>\venv_instalado\Scripts\python.exe -m pytest -q -p no:cacheprovider -m not prototipo -o markers=prototipo: pruebas del prototipo tests
  ........................................................................ [ 28%]
  ........................................................................ [ 57%]
  ........................................................................ [ 86%]
  .................................                                        [100%]
  249 passed, 13 deselected in 0.65s
-- Informativo: pruebas del prototipo sin el repo (se espera que fallen)
$ <TEMP>\venv_instalado\Scripts\python.exe -m pytest -q -p no:cacheprovider -o markers=prototipo: pruebas del prototipo tests/test_emparejar.py tests/test_lista.py
  ...
  FAILED tests/test_lista.py::test_crear_lista_si_falta_copia_el_ejemplo - Asse...
  186 failed, 18 passed in 4.55s
RESULTADO: CORRECTO
```
