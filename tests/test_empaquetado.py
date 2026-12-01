from importlib import resources
import tomllib
from pathlib import Path


def test_pyproject_incluye_los_ficheros_de_la_web():
    cfg = tomllib.loads((Path(__file__).parent.parent / "pyproject.toml").read_text("utf-8"))
    st = cfg["tool"]["setuptools"]
    assert "find" in st["packages"]
    datos = st["package-data"]["comparador.web"]
    assert {"*.j2", "*.css", "*.js"} <= set(datos)


def test_ficheros_de_la_web_estan_en_el_paquete():
    web = resources.files("comparador.web")
    for nombre in ("plantilla.html.j2", "estilos.css", "vistas.js", "edicion.js"):
        assert web.joinpath(nombre).is_file()
