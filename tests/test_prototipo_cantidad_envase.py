"""Compatibilidad del PROTOTIPO ante magnitudes incompatibles (decisión 3.1).

`cantidad_envase` no lanza: devuelve None y `coste_semana` marca `revisar`. El comportamiento
estricto del dominio nuevo (`convertir()` lanza MagnitudIncompatible) se prueba aparte en
`test_cantidad_unidades.py`. Ambos comportamientos conviven a propósito.
"""

import pytest

from smart_shopping.domain.costes import cantidad_envase, coste_semana
from smart_shopping.domain.modelo import Articulo, Cantidad

pytestmark = pytest.mark.prototipo


def _art(contenido):
    return Articulo(
        tienda="dia", id_tienda="1", nombre="Producto", marca=None, formato="", contenido=contenido,
        al_peso=False, precio=2.0, precio_unidad_base=None, en_oferta=False, texto_oferta=None,
        precio_socio=None, disponible=True, url="", categoria=None, ean=None, fecha="2026-12-01",
    )


@pytest.mark.parametrize("necesidad, contenido", [("g", Cantidad(500, "ml")), ("ml", Cantidad(500, "g"))])
def test_prototipo_cantidad_envase_devuelve_none_si_la_magnitud_no_coincide(necesidad, contenido):
    assert cantidad_envase(necesidad, _art(contenido)) is None


def test_prototipo_coste_semana_marca_revisar_ante_magnitudes_incompatibles():
    c = coste_semana(Cantidad(300, "g"), _art(Cantidad(500, "ml")), 2)
    assert (c.envases, c.importe, c.sobra, c.revisar) == (1, 2.0, None, True)
