# DEV-05: evidencia de instalación limpia

Fecha: 2-dic-2026. Rama `nucleo-dominio`. Script reutilizable: `scripts/verificar_instalacion.py` (`python scripts/verificar_instalacion.py [--python RUTA|VERSION] [--informe FICHERO]`).

Qué hace: copia el repo a un temporal, crea un venv nuevo, construye wheel y sdist con `python -m build`, crea un segundo venv aislado, instala solo el wheel (con sus dependencias desde PyPI), importa `smart_shopping.domain.*`, `smart_shopping.personal` y `comparador` con `python -I` comprobando que se cargan desde `site-packages`, y ejecuta tests desde una copia temporal (`tests/` + `config/` + `tests/fixtures/nucleo`) sin el repo en `sys.path`.

Resultado: **CORRECTO** (wheel y sdist construidos; 13 módulos importados; 228 tests pasan).

Tests del subconjunto: `test_formatos`, `test_nucleo_regresion`, `test_cantidad_unidades`, `test_normalizadores`, `test_costes`.

Hallazgo: `test_emparejar.py` y `test_lista.py` NO funcionan fuera del repo (185 fallos en la prueba): leen `config/sinonimos.yaml`, `lista.csv` y otros ficheros por ruta relativa al repo, y el wheel no empaqueta `config/`. Es coherente con el inventario (módulos «casi puros» con config global) y queda para la extracción de la config como datos inyectados.

## Registro (rutas sustituidas por `<REPO>` y `<TEMP>`)

```
$ <REPO>\.venv\Scripts\python.exe -m venv <TEMP>\venv
$ <TEMP>\venv\Scripts\python.exe -c import sys; print(sys.version)
  3.14.7 (tags/v3.14.7:823f032, Aug  5 2026, 10:51:32) [MSC v.1944 64 bit (AMD64)]
$ <TEMP>\venv\Scripts\python.exe -m pip install -q build pytest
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
$ <TEMP>\venv_instalado\Scripts\python.exe -m pytest -q -p no:cacheprovider tests
  ........................................................................ [ 31%]
  ........................................................................ [ 63%]
  ........................................................................ [ 94%]
  ............                                                             [100%]
  228 passed in 0.70s
RESULTADO: CORRECTO
```
