"""El núcleo de dominio es independiente de navegador, SQLite, ficheros locales y web."""

import ast
from pathlib import Path

import pytest

RAIZ_NUCLEO = Path(__file__).resolve().parent.parent / "src" / "smart_shopping" / "domain"
PROHIBIDOS = {"comparador", "sqlite3", "playwright", "fastapi", "pathlib", "jinja2", "markupsafe",
              "os", "subprocess", "urllib", "requests", "httpx", "yaml", "tomllib", "webbrowser"}
# `csv` se permite: solo interpreta texto ya leído (`csv.reader` sobre cadenas), sin tocar disco.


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


MODULOS = sorted(RAIZ_NUCLEO.rglob("*.py"))  # recursivo: cubre también subpaquetes


def test_el_dominio_existe_y_tiene_modulos():
    assert {m.stem for m in MODULOS} >= {"__init__", "modelo", "formatos"}


@pytest.mark.parametrize("modulo", MODULOS, ids=lambda m: m.name)
def test_el_dominio_no_importa_infraestructura(modulo):
    assert _importados(modulo) & PROHIBIDOS == set()
    assert not _llamadas_a_open(modulo)


def test_comparador_reexporta_el_nucleo():
    import comparador.formatos as viejo_formatos
    import comparador.modelo as viejo_modelo
    import smart_shopping.domain.formatos as formatos
    import smart_shopping.domain.modelo as modelo

    for nombre in ("Cantidad", "ProductoLista", "Articulo", "Ficha", "Unidad"):
        assert getattr(viejo_modelo, nombre) is getattr(modelo, nombre)
    for nombre in ("interpretar_contenido", "interpretar_formato", "interpretar_precio",
                   "precio_base"):
        assert getattr(viejo_formatos, nombre) is getattr(formatos, nombre)


def _producto(nombre, seccion="Verdura y fruta"):
    from smart_shopping.domain.modelo import Cantidad, ProductoLista
    return ProductoLista(1, nombre, Cantidad(1, "ud"), seccion, None, True, "")


def _articulo(nombre, categoria=None):
    from smart_shopping.domain.modelo import Articulo
    return Articulo("t", "1", nombre, None, "", None, False, 1.0, None, False, None, None,
                    True, "", categoria, None, "2026-12-02")


def test_emparejar_del_nucleo_usa_las_reglas_inyectadas_sin_yaml():
    from smart_shopping.domain.emparejar import candidatos, construir_reglas, puntuar, sinonimos_de_busqueda

    reglas = construir_reglas({
        "sinonimos": {"cuscus": ["cous cous"]},
        "excluyentes": ["zumo"],
        "categorias_excluidas": {"*": ["droguería"]},
        "emparejamiento": {"umbral": 50},
    })
    tomate = _producto("Tomate")
    assert puntuar(reglas, tomate, _articulo("Tomate pera")) == 100.0
    assert puntuar(reglas, tomate, _articulo("Tomate pera", "Droguería")) == 0.0
    assert puntuar(reglas, _producto("Naranja"), _articulo("Naranja zumo")) < 100.0
    assert sinonimos_de_busqueda(reglas, "Cuscus integral") == ["cous cous integral"]
    assert [c[0].nombre for c in candidatos(reglas, tomate, [_articulo("Tomate pera")])] == [
        "Tomate pera"]


def test_reglas_vacias_son_validas_y_el_adaptador_coincide_con_el_nucleo():
    from comparador import emparejar as adaptador
    from smart_shopping.domain.emparejar import construir_reglas, puntuar

    assert construir_reglas(None).sinonimos == {}
    p, a = _producto("Tomate"), _articulo("Tomate pera")
    assert adaptador.puntuar(p, a) == puntuar(adaptador.reglas(), p, a)


@pytest.mark.parametrize("modulo, nombres", [
    ("ofertas", ("Oferta", "parsear_oferta")),
    ("historico", ("Comparacion", "comparar", "frase", "ids_texto", "serie", "sparkline")),
    ("alertas", ("Alerta", "Bajada", "detectar", "semanas_minimo", "SEMANAS_MINIMO",
                 "frase_bajadas", "resumen_habituales", "claves_habituales")),
])
def test_modulos_puros_reexportados(modulo, nombres):
    import importlib
    viejo = importlib.import_module(f"comparador.{modulo}")
    nuevo = importlib.import_module(f"smart_shopping.domain.{modulo}")
    for nombre in nombres:
        assert getattr(viejo, nombre) is getattr(nuevo, nombre)


def test_cupones_y_vida_util_se_construyen_desde_datos_sin_disco():
    from smart_shopping.domain.costes import reglas_vida_desde_filas, vida_util_para
    from smart_shopping.personal.cupones import cupones_desde_texto

    texto = ("tienda,producto,articulo,tipo,valor,minimo,desde,hasta,socio,notas\n"
             "dia,Tomate,,porcentaje,20,,,,no,\n"
             "dia,Tomate,,porcentaje,500,,,,no,\n")
    cupones, avisos = cupones_desde_texto(texto, "x.csv")
    assert [c.tipo for c in cupones] == ["porcentaje"]
    assert len(avisos) == 1 and "x.csv, línea 3" in avisos[0]
    tabla = reglas_vida_desde_filas([{"palabra": "Tomate", "semanas": "2", "prioridad": "5"}])
    assert vida_util_para(None, None, "Tomate pera", tabla) == 2.0
    assert vida_util_para(None, None, "Pan", tabla) == 1.0


def test_costes_y_cupones_reexportados():
    import comparador.costes as vc, comparador.cupones as vq
    import smart_shopping.domain.costes as nc, smart_shopping.personal.cupones as nq
    for n in ("Coste", "cantidad_envase", "redondear", "vida_util_para",
              "ReglaVida", "CONTENEDORES", "normalizar_texto"):
        assert getattr(vc, n) is getattr(nc, n)
    for n in ("Cupon", "EstadoCupon", "CABECERA", "casa_con", "motivo_no_vigente"):
        assert getattr(vq, n) is getattr(nq, n)


def test_lista_y_valoracion_del_nucleo_sin_disco():
    from smart_shopping.domain.emparejar import construir_reglas
    from smart_shopping.domain.lista import pesos_desde_filas, productos_desde_filas
    from smart_shopping.domain.valorar import construir_reglas_valoracion, es_fresco, valorar

    pesos = pesos_desde_filas([{"producto": "Tomate", "gramos": "150"}])
    avisos = []
    productos = productos_desde_filas([
        {"producto": "Tomate", "cantidad": "2", "unidad": "ud", "seccion": "Verdura y fruta",
         "en_casa": "quizá"},
        {"producto": "Leche", "cantidad": "1,5", "unidad": "l", "comprar": "no"}], pesos, avisos)
    assert [p.id for p in productos] == [1, 2]
    assert productos[0].cantidad.valor == 300 and productos[0].cantidad.unidad == "g"
    assert productos[1].cantidad.valor == 1500 and not productos[1].comprar
    assert len(avisos) == 1 and "quizá" in avisos[0]

    reglas = construir_reglas_valoracion({
        "categorias": {"azucar": {"peso": 2, "motivo": "azúcar", "palabras": ["azucar"]}},
        "niveles": {"verde": 8, "ambar": 5},
        "ingredientes_max": {"peso": 1, "maximo": 10, "motivo": "muchos"},
        "secciones_frescas": ["Verdura y fruta"], "elaborados": ["frito"]})
    assert valorar("tomate, azúcar", False, reglas).puntuacion == 8
    assert es_fresco(_articulo("Tomate pera"), productos[0], reglas, construir_reglas(None))
    assert not es_fresco(_articulo("Tomate frito"), productos[0], reglas, construir_reglas(None))


def test_cestas_lista_y_valorar_reexportados():
    import comparador.cestas as vc, comparador.lista as vl, comparador.salud.valorar as vv
    import smart_shopping.domain.cestas as nc, smart_shopping.domain.lista as nl, smart_shopping.domain.valorar as nv
    for n in ("Cesta", "Cestas", "Opcion", "Transformacion", "construir_cestas", "elegir_linea"):
        assert getattr(vc, n) is getattr(nc, n)
    for n in ("interpretar_cantidad", "marcar_en_casa"):
        assert getattr(vl, n) is getattr(nl, n)
    for n in ("Valoracion", "Reglas", "valorar"):
        assert getattr(vv, n) is getattr(nv, n)


_PROGRAMA_AISLADO = """
import sys
sys.path.append(sys.argv[1])  # solo `src`; la raíz del repositorio no está en sys.path
from smart_shopping.domain.cestas import Opcion, construir_cestas
from smart_shopping.domain.costes import coste_semana
from smart_shopping.domain.modelo import Articulo, Cantidad, ProductoLista
from smart_shopping.domain.valorar import Valoracion

p = ProductoLista(1, "leche", Cantidad(1000, "ml"), "Lácteos", None, True, "")
a = Articulo("dia", "d1", "Leche Dia", None, "1 l", Cantidad(1000, "ml"), False, 0.9, 0.9,
             False, None, None, True, "", "Lácteos", None, "2026-12-01")
o = Opcion(1, "dia", a, "normal", coste_semana(p.cantidad, a, 2), Valoracion(None, "sin_datos", []))
c = construir_cestas([p], [o])
assert c.por_tienda["dia"]["barata"].total == 0.9, c.por_tienda["dia"]["barata"].total
assert "comparador" not in sys.modules
print("ok")
"""


def test_el_dominio_se_ejecuta_aislado_sin_comparador_ni_la_raiz(tmp_path):
    """`python -I` ignora PYTHONPATH y el directorio actual; solo se añade `src`."""
    import subprocess
    import sys

    src = Path(__file__).resolve().parent.parent / "src"
    res = subprocess.run([sys.executable, "-I", "-c", _PROGRAMA_AISLADO, str(src)],
                         cwd=tmp_path, capture_output=True, text=True, timeout=60)
    assert res.returncode == 0, res.stderr
    assert res.stdout.strip() == "ok"


def _modulos_importados_completos(ruta: Path) -> set[str]:
    arbol = ast.parse(ruta.read_text(encoding="utf-8"))
    nombres = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            nombres |= {a.name for a in nodo.names}
        elif isinstance(nodo, ast.ImportFrom) and nodo.level == 0 and nodo.module:
            nombres.add(nodo.module)
            nombres |= {f"{nodo.module}.{a.name}" for a in nodo.names}
    return nombres


@pytest.mark.parametrize("modulo", MODULOS, ids=lambda m: m.name)
def test_el_dominio_no_importa_lo_personal(modulo):
    """Los cupones manuales viven en `smart_shopping.personal`; el dominio no depende de ellos."""
    assert [n for n in _modulos_importados_completos(modulo)
            if n.startswith("smart_shopping.personal") or n.endswith(".cupones")] == []


@pytest.mark.parametrize("modulo", MODULOS, ids=lambda m: m.name)
def test_el_dominio_no_importa_la_integracion(modulo):
    """La integración con proveedores puede usar el dominio; el dominio no la conoce."""
    assert [n for n in _modulos_importados_completos(modulo)
            if n.startswith("smart_shopping.integrations")] == []


def test_la_integracion_si_depende_del_dominio_y_no_al_reves():
    integ = Path(__file__).resolve().parent.parent / "src" / "smart_shopping" / "integrations"
    assert (integ / "dto.py").exists()
    assert any(n.startswith("smart_shopping.domain")
               for n in _modulos_importados_completos(integ / "dto.py"))


def test_lo_personal_si_depende_del_dominio_y_no_al_reves():
    personal = Path(__file__).resolve().parent.parent / "src" / "smart_shopping" / "personal"
    assert (personal / "cupones.py").exists()
    assert any(n.startswith("smart_shopping.domain")
               for n in _modulos_importados_completos(personal / "cupones.py"))


def test_el_dominio_acepta_un_ajuste_externo_sin_conocer_cupones():
    from smart_shopping.domain.costes import ResultadoAjuste, coste_semana
    from smart_shopping.domain.modelo import Articulo, Cantidad

    class MitadDePrecio:
        def al_peso(self, importe):
            return None

        def sin_envases(self):
            return None

        def sobre_envases(self, envases, importe, c, necesario, vida, importe_de):
            return ResultadoAjuste("mitad", envases, importe / 2, importe / 2, "aviso", None, None)

    a = Articulo("dia", "d1", "Leche", None, "1 l", Cantidad(1000, "ml"), False, 1.0, 1.0,
                 False, None, None, True, "", None, None, "2026-12-01")
    c = coste_semana(Cantidad(1000, "ml"), a, 2, ajuste=MitadDePrecio())
    assert (c.importe, c.cupon, c.descuento_cupon, c.aviso) == (0.5, "mitad", 0.5, "aviso")
    assert coste_semana(Cantidad(1000, "ml"), a, 2).importe == 1.0
