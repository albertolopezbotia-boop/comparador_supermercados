"""Equivalencia entre las funciones de normalización de texto del prototipo (DEV-04).

Cada función se declara aquí con su contrato real sobre una batería común. Los tests fijan
dónde coinciden y dónde difieren; ver docs/hito1/normalizadores.md.
"""

import pytest

from comparador.tiendas.base import _sin_acentos
from comparador.web.movil import _norm as norm_movil
from smart_shopping.domain import texto
from smart_shopping.domain.costes import normalizar_texto
from smart_shopping.domain.emparejar import normalizar
from smart_shopping.domain.lista import _clave
from smart_shopping.domain.valorar import _norm
from smart_shopping.personal.cupones import normalizar_nombre

BATERIA = [
    "", " ", "Leche", "LECHE Entera", "Plátano de Canarias", "Jamón Cocido",
    "  espacios   múltiples  ", "tab\ty\nsalto", "Pan 100% integral", "Café, 250 g",
    "Aceite de oliva (1 L)", "Ñoquis", "Piña/Coco", "Müesli", "ﬁbra", "½ kg", "m²",
    "İstanbul", "Crème Brûlée", "Yogur 0,0 %", "12 x 125 g", "L+68G", "ÀÉÎÕÜ",
]


def _base(f):
    return {t: f(t) for t in BATERIA}


def test_texto_y_costes_comparten_implementacion():
    assert normalizar_texto is texto.normalizar_texto


def test_valorar_usa_la_misma_normalizacion_que_costes():
    assert _norm is texto.normalizar_texto


@pytest.mark.parametrize("entrada", BATERIA)
def test_valorar_norm_equivale_a_costes_normalizar_texto(entrada):
    assert _norm(entrada) == normalizar_texto(entrada)


@pytest.mark.parametrize("entrada, esperado", [
    ("Plátano de Canarias", "platano de canarias"),
    ("  Dos   espacios ", "  dos   espacios "),   # no toca espacios
    ("Pan 100% integral", "pan 100% integral"),   # no toca símbolos
    ("", ""),
])
def test_normalizar_texto_solo_minusculas_y_acentos(entrada, esperado):
    assert normalizar_texto(entrada) == esperado


@pytest.mark.parametrize("entrada, esperado", [
    ("Pan 100% integral", "pan 100 integral"),
    ("  Dos   espacios ", "dos espacios"),
    ("Café, 250 g", "cafe, 250 g"),                # conserva , y .
    ("Piña/Coco", "pina coco"),
    ("", ""),
])
def test_emparejar_normalizar(entrada, esperado):
    assert normalizar(entrada) == esperado


@pytest.mark.parametrize("entrada, esperado", [
    ("Pan 100% integral", "pan 100 integral"),
    ("Café, 250 g", "cafe 250 g"),                 # quita también , y .
    (None, ""),
    ("", ""),
])
def test_cupones_normalizar_nombre(entrada, esperado):
    assert normalizar_nombre(entrada) == esperado


def test_lista_clave_no_quita_simbolos():
    assert _clave("  Pan 100% Integral ") == "pan 100% integral"
    assert _clave("Plátano\tde  Canarias") == "platano de canarias"


def test_sin_acentos_de_tiendas_conserva_mayusculas_y_espacios():
    assert _sin_acentos("Plátano De  Canarias") == "Platano De  Canarias"


def test_norm_movil_quita_comas_y_admite_none():
    assert norm_movil(None) == ""
    assert norm_movil("Café, Leche ") == "cafe leche"


# --- Dónde coinciden (sobre texto «limpio»: letras, dígitos y espacios simples) ---
LIMPIOS = ["leche", "Leche Entera", "Plátano de Canarias", "Jamón Cocido", "Ñoquis",
           "Crème Brûlée", "ÀÉÎÕÜ", "Yogur 0 0", "12 x 125 g"]


@pytest.mark.parametrize("entrada", LIMPIOS)
def test_coinciden_en_texto_limpio(entrada):
    esperado = normalizar_texto(entrada)
    assert normalizar(entrada) == esperado
    assert normalizar_nombre(entrada) == esperado
    assert _clave(entrada) == esperado
    assert norm_movil(entrada) == esperado
    assert _sin_acentos(entrada).lower() == esperado


# --- Dónde difieren (documentado en docs/hito1/normalizadores.md) ---
def test_difieren_con_simbolos_y_espacios():
    t = "Pan 100% integral,  250 g"
    assert normalizar_texto(t) == "pan 100% integral,  250 g"
    assert normalizar(t) == "pan 100 integral, 250 g"
    assert normalizar_nombre(t) == "pan 100 integral 250 g"
    assert _clave(t) == "pan 100% integral, 250 g"
    assert norm_movil(t) == "pan 100% integral  250 g"


def test_difieren_en_caracteres_de_compatibilidad():
    # _clave usa NFD (no descompone ligaduras ni fracciones); el resto usa NFKD
    assert normalizar_texto("ﬁbra") == "fibra"
    assert _clave("ﬁbra") == "ﬁbra"
    assert norm_movil("ﬁbra") == "ﬁbra"


def test_difieren_con_none():
    assert normalizar_nombre(None) == ""
    assert norm_movil(None) == ""
    for f in (normalizar_texto, normalizar, _clave, _sin_acentos):
        with pytest.raises(AttributeError if f in (normalizar_texto, normalizar, _clave) else TypeError):
            f(None)


def test_las_cinco_variantes_no_son_intercambiables():
    resultados = {f.__name__ if hasattr(f, "__name__") else str(f): _base(f)
                  for f in (normalizar_texto, normalizar, normalizar_nombre, _clave, norm_movil)}
    distintos = {tuple(r.values()) for r in resultados.values()}
    assert len(distintos) == 5


# --- Unidades, cantidades y números: contratos distintos, no consolidables ---
from smart_shopping.domain.formatos import _FACTORES, _numero as num_formatos  # noqa: E402
from smart_shopping.domain.lista import _PESO_VOLUMEN, _numero as num_lista  # noqa: E402
from smart_shopping.domain.ofertas import _num as num_ofertas  # noqa: E402
from smart_shopping.personal.cupones import _numero as num_cupones  # noqa: E402


@pytest.mark.parametrize("entrada", ["1,5", "1.5", "0,5", " 3 "])
def test_numeros_coinciden_en_decimales_simples(entrada):
    assert num_formatos(entrada) == num_lista(entrada) == num_ofertas(entrada) == num_cupones(entrada)


def test_numeros_difieren_en_el_punto_de_millares():
    # formatos: «1.234» es 1234 (millares de un precio); el resto lo lee como 1,234
    assert num_formatos("1.234") == 1234
    assert num_lista("1.234") == num_ofertas("1.234") == num_cupones("1.234") == 1.234
    assert num_formatos("1.234,50") == 1234.5
    for f in (num_lista, num_ofertas, num_cupones):
        with pytest.raises(ValueError):
            f("1.234,50")


def test_numeros_difieren_en_signos_y_fracciones():
    assert num_lista("½") == 0.5 and num_lista("~2") == 2 and num_lista("2-3") == 3
    assert num_cupones("10%") == 10
    for f in (num_formatos, num_ofertas):
        for t in ("½", "10%"):
            with pytest.raises(ValueError):
                f(t)


def test_tablas_de_unidades_coinciden_en_las_comunes():
    # lista: kg, g, l, ml; formatos añade gramo(s), gr, lt, litro(s), dl, cl
    for u, (base, factor) in _PESO_VOLUMEN.items():
        assert _FACTORES[u] == (base, factor)
    assert set(_FACTORES) > set(_PESO_VOLUMEN)
