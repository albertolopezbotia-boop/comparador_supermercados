"""El núcleo de dominio es independiente de navegador, SQLite, ficheros locales y web."""

import ast
from pathlib import Path

import pytest

RAIZ_NUCLEO = Path(__file__).resolve().parent.parent / "nucleo"
PROHIBIDOS = {"comparador", "sqlite3", "playwright", "pathlib", "jinja2", "markupsafe",
              "os", "subprocess", "urllib", "yaml", "tomllib", "csv", "webbrowser"}


def _importados(ruta: Path) -> set[str]:
    arbol = ast.parse(ruta.read_text(encoding="utf-8"))
    nombres = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            nombres |= {a.name.split(".")[0] for a in nodo.names}
        elif isinstance(nodo, ast.ImportFrom) and nodo.level == 0 and nodo.module:
            nombres.add(nodo.module.split(".")[0])
    return nombres


def _llamadas_a_open(ruta: Path) -> bool:
    arbol = ast.parse(ruta.read_text(encoding="utf-8"))
    return any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "open"
               for n in ast.walk(arbol))


MODULOS = sorted(RAIZ_NUCLEO.glob("*.py"))


def test_el_nucleo_existe_y_tiene_modulos():
    assert {m.stem for m in MODULOS} >= {"__init__", "modelo", "formatos"}


@pytest.mark.parametrize("modulo", MODULOS, ids=lambda m: m.name)
def test_el_nucleo_no_importa_infraestructura(modulo):
    assert _importados(modulo) & PROHIBIDOS == set()
    assert not _llamadas_a_open(modulo)


def test_comparador_reexporta_el_nucleo():
    import comparador.formatos as viejo_formatos
    import comparador.modelo as viejo_modelo
    import nucleo.formatos as formatos
    import nucleo.modelo as modelo

    for nombre in ("Cantidad", "ProductoLista", "Articulo", "Ficha", "Unidad"):
        assert getattr(viejo_modelo, nombre) is getattr(modelo, nombre)
    for nombre in ("interpretar_contenido", "interpretar_formato", "interpretar_precio",
                   "precio_base"):
        assert getattr(viejo_formatos, nombre) is getattr(formatos, nombre)
