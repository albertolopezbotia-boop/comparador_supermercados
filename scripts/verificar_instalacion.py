"""Verifica la instalación limpia del paquete (DEV-05/DEV-06).

1. Copia el código a un temporal y construye wheel y sdist con `python -m build`.
2. Crea un venv nuevo e independiente, con el intérprete indicado.
3. Instala el wheel (con sus dependencias).
4. Importa smart_shopping.domain.*, smart_shopping.personal y comparador.
5. Ejecuta tests representativos del dominio desde una copia temporal (sin el repo en sys.path ni config/).

Uso: python scripts/verificar_instalacion.py [--python RUTA_O_VERSION] [--informe FICHERO] [--conservar]
     [--ignorar-requires-python] [--congelar FICHERO]
`--ignorar-requires-python` pasa `--ignore-requires-python` a pip SOLO al instalar el wheel: sirve para
probar intérpretes anteriores al mínimo declarado (no cambia pyproject). `--congelar` guarda el pip freeze.
`--python` admite una ruta a python.exe o una versión del lanzador (p. ej. 3.14).
Las rutas del equipo se sustituyen por <REPO> y <TEMP> en lo que se imprime y se guarda.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
# Solo pruebas del DOMINIO (decisión 3.3): sin config/ ni rutas del repo ni marker `prototipo`.
TESTS = ["test_formatos.py", "test_nucleo_regresion.py", "test_cantidad_unidades.py",
         "test_normalizadores.py", "test_costes.py", "test_dominio_emparejar.py",
         "test_dominio_lista.py"]
DATOS = ["tests/fixtures/nucleo"]  # fixtures de datos; config/ NO se copia
IGNORAR = shutil.ignore_patterns(".git", ".venv", "__pycache__", "salidas", "*.egg-info", "build",
                                 "dist", ".pytest_cache", ".superpowers", "*.sqlite")

COMPROBAR_IMPORTS = r"""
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
"""


class Informe:
    def __init__(self, temp: Path):
        self.temp, self.lineas = temp, []

    def limpio(self, texto: str) -> str:
        for ruta, marca in ((str(self.temp), "<TEMP>"), (str(REPO), "<REPO>"),
                            (tempfile.gettempdir(), "<TEMP>"), (str(Path.home()), "<HOME>")):
            texto = texto.replace(ruta, marca).replace(ruta.replace("\\", "/"), marca)
        return texto

    def escribir(self, texto: str = ""):
        texto = self.limpio(texto)
        print(texto, flush=True)
        self.lineas.append(texto)


def resolver_python(valor: str | None) -> list[str]:
    if valor is None:
        return [sys.executable]
    if Path(valor).exists():
        return [valor]
    return ["py", f"-{valor}"]  # versión del lanzador de Windows


def ejecutar(inf: Informe, cmd: list[str], cwd: Path | None = None, resumir: int = 0) -> int:
    inf.escribir(f"$ {' '.join(str(c) for c in cmd)}")
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "VIRTUAL_ENV")}
    env["PYTHONUTF8"] = "1"
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, env=env, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    salida = (r.stdout + r.stderr).strip().splitlines()
    if resumir and len(salida) > resumir:
        salida = ["..."] + salida[-resumir:]
    for linea in salida:
        inf.escribir("  " + linea)
    return r.returncode


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--python", help="ruta a python.exe o versión del lanzador (3.14)")
    ap.add_argument("--informe", type=Path, help="guarda el registro (sin rutas del equipo)")
    ap.add_argument("--demostrar-prototipo", action="store_true",
                    help="ejecuta además test_emparejar y test_lista (prototipo) sin el repo, solo informativo")
    ap.add_argument("--ignorar-requires-python", action="store_true",
                    help="solo verificación: instala el wheel con pip --ignore-requires-python")
    ap.add_argument("--congelar", type=Path, help="guarda el pip freeze del venv de instalación (sin rutas)")
    ap.add_argument("--conservar", action="store_true", help="no borra el directorio temporal")
    args = ap.parse_args()

    temp = Path(tempfile.mkdtemp(prefix="verif_instalacion_"))
    inf = Informe(temp)
    ok = False
    try:
        base = resolver_python(args.python)
        inf.escribir(f"## Verificación de instalación limpia ({temp.name.replace(temp.name, '<TEMP>')})")
        # 1-2. venv nuevo (también sirve para construir sin tocar el repo ni el entorno de trabajo)
        entorno = temp / "venv"
        if ejecutar(inf, [*base, "-m", "venv", entorno]):
            return 1
        py = entorno / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        ejecutar(inf, [py, "-c", "import sys; print(sys.version)"])
        if ejecutar(inf, [py, "-m", "pip", "install", "-q", "build", "pytest"], resumir=5):
            return 1
        # 1. construir wheel y sdist desde una copia (el repo no se ensucia)
        fuente, dist = temp / "fuente", temp / "dist"
        shutil.copytree(REPO, fuente, ignore=IGNORAR)
        if ejecutar(inf, [py, "-m", "build", "--outdir", dist, fuente], resumir=6):
            return 1
        artefactos = sorted(p.name for p in dist.iterdir())
        inf.escribir("artefactos: " + ", ".join(artefactos))
        wheel = next(dist.glob("*.whl"), None)
        if wheel is None or not list(dist.glob("*.tar.gz")):
            inf.escribir("FALLO: falta wheel o sdist")
            return 1
        # 3. instalar el artefacto en un venv aislado distinto del de construcción
        limpio = temp / "venv_instalado"
        if ejecutar(inf, [*base, "-m", "venv", limpio]):
            return 1
        pyl = limpio / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        extra = ["--ignore-requires-python"] if args.ignorar_requires_python else []
        if ejecutar(inf, [pyl, "-m", "pip", "install", "-q", *extra, wheel, "pytest"], resumir=8):
            return 1
        ejecutar(inf, [pyl, "-m", "pip", "list", "--format=freeze"], resumir=30)
        if args.congelar:
            r = subprocess.run([str(pyl), "-m", "pip", "freeze", "--exclude", "comparador"],
                               capture_output=True, text=True)
            lineas = [l for l in r.stdout.splitlines() if l and not l.startswith("-e") and " @ " not in l]
            args.congelar.parent.mkdir(parents=True, exist_ok=True)
            args.congelar.write_text(chr(10).join(lineas) + chr(10), encoding="utf-8")
        # 4. imports (modo aislado: sin cwd ni PYTHONPATH en sys.path)
        if ejecutar(inf, [pyl, "-I", "-c", COMPROBAR_IMPORTS], cwd=temp):
            return 1
        # 5. tests desde una copia temporal, sin el repo
        pruebas = temp / "pruebas"
        (pruebas / "tests").mkdir(parents=True)
        shutil.copy2(REPO / "tests" / "__init__.py", pruebas / "tests" / "__init__.py")
        for t in TESTS:
            shutil.copy2(REPO / "tests" / t, pruebas / "tests" / t)
        for d in DATOS:
            shutil.copytree(REPO / d, pruebas / d, ignore=IGNORAR)
        rc = ejecutar(inf, [pyl, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-m", "not prototipo",
                            "-o", "markers=prototipo: pruebas del prototipo", "tests"], cwd=pruebas,
                      resumir=8)
        ok = rc == 0
        if args.demostrar_prototipo:  # informativo: no afecta al resultado
            inf.escribir("-- Informativo: pruebas del prototipo sin el repo (se espera que fallen)")
            for t in ("test_emparejar.py", "test_lista.py"):
                shutil.copy2(REPO / "tests" / t, pruebas / "tests" / t)
            ejecutar(inf, [pyl, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-o",
                           "markers=prototipo: pruebas del prototipo", "tests/test_emparejar.py",
                           "tests/test_lista.py"], cwd=pruebas, resumir=2)
        inf.escribir("RESULTADO: " + ("CORRECTO" if ok else "FALLO en los tests"))
        return 0 if ok else 1
    finally:
        if args.informe:
            args.informe.parent.mkdir(parents=True, exist_ok=True)
            args.informe.write_text("\n".join(inf.lineas) + "\n", encoding="utf-8")
        if args.conservar:
            inf.escribir(f"temporal conservado: {temp}")
        else:
            shutil.rmtree(temp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
