import pytest

from smart_shopping.domain.formatos import interpretar_contenido, interpretar_formato, interpretar_precio
from smart_shopping.domain.modelo import Cantidad


@pytest.mark.parametrize(
    "texto, esperado",
    [
        ("Tomate pera bandeja 500 g", (Cantidad(500, "g"), False)),
        ("3 x 390 g", (Cantidad(1170, "g"), False)),
        ("Tomate frito Dia Vegecampo 3 x 390 g", (Cantidad(1170, "g"), False)),
        ("1 L", (Cantidad(1000, "ml"), False)),
        ("brik 500 ml", (Cantidad(500, "ml"), False)),
        ("Huevos L 12 Unidades", (Cantidad(12, "ud"), False)),
        ("Tomate ensalada granel", (None, True)),
        ("Pechuga De Pollo Fileteada 400 G Aprox.", (Cantidad(400, "g"), False)),
        ("1,5 kg", (Cantidad(1500, "g"), False)),
        ("Plátano De Canarias 6 Unidades 1000g Aprox.", (Cantidad(1000, "g"), False)),
        ("Calabacín 2 Unidades 600g Aprox.", (Cantidad(600, "g"), False)),
        ("Agua Mineral 1,5 L", (Cantidad(1500, "ml"), False)),
        ("Docena", (Cantidad(12, "ud"), False)),
        ("Leche 33 cl", (Cantidad(330, "ml"), False)),
        ("Fruta a granel", (None, True)),
        ("Jamón al peso", (None, True)),
    ],
)
def test_interpretar_formato(texto, esperado):
    assert interpretar_formato(texto) == esperado


def test_formato_ininterpretable():
    assert interpretar_formato("pack ahorro") == (None, False)


@pytest.mark.parametrize(
    "texto, esperado",
    [("1,95 €", 1.95), ("2.29€", 2.29), ("1.234,50 €", 1234.5)],
)
def test_interpretar_precio(texto, esperado):
    assert interpretar_precio(texto) == pytest.approx(esperado)


@pytest.mark.parametrize(
    "texto, esperado",
    [
        ("Arroz 1.000 g", (Cantidad(1000, "g"), False)),
        ("Aceite 1.5 L", (Cantidad(1500, "ml"), False)),
        ("Arroz 1.250,5 g", (Cantidad(1250.5, "g"), False)),
        ("Sal 500 gramos", (Cantidad(500, "g"), False)),
        ("Sal 1 gramo", (Cantidad(1, "g"), False)),
        ("Yogur 0% 4 x 125 g", (Cantidad(500, "g"), False)),
        ("Papel Higiénico 4+2", (None, False)),
        ("TOMATE FRITO 3 UNIDADES X 212 G", (Cantidad(636, "g"), False)),
        ("CERVEZA 6 UNIDADES X 33 CL", (Cantidad(1980, "ml"), False)),
        ("Pan 400g 2 u", (Cantidad(400, "g"), False)),
    ],
)
def test_formato_casos_adicionales(texto, esperado):
    assert interpretar_formato(texto) == esperado


def test_precio_primer_numero():
    assert interpretar_precio("1,95 € 0,50 €/100g") == pytest.approx(1.95)


@pytest.mark.parametrize("texto", ["", "Gratis"])
def test_precio_sin_numero(texto):
    with pytest.raises(ValueError, match="precio"):
        interpretar_precio(texto)


def test_interpretar_contenido_ignora_granel():
    assert interpretar_contenido("Tomate pera granel 900 g aprox.") == Cantidad(900, "g")
    assert interpretar_contenido("Tomate a granel") is None
    assert interpretar_formato("Tomate pera granel 900 g aprox.") == (None, True)


# --- precio por unidad base calculado, no el de la tienda ---

def _art(precio, contenido, al_peso=False, base=None):
    from smart_shopping.domain.modelo import Articulo
    return Articulo(
        tienda="t", id_tienda="1", nombre="x", marca=None, formato="x", contenido=contenido,
        al_peso=al_peso, precio=precio, precio_unidad_base=base, en_oferta=False,
        texto_oferta=None, precio_socio=None, disponible=True, url="http://x",
        categoria=None, ean=None, fecha="2026-12-01")


def test_precio_base_huevos_docena_es_por_unidad_no_por_docena():
    from smart_shopping.domain.formatos import precio_base
    from smart_shopping.domain.modelo import Cantidad
    # la tienda da 3,69 €/docena; el precio base correcto es por huevo
    assert precio_base(_art(3.69, Cantidad(12, "ud"), base=3.69)) == (pytest.approx(0.3075), "ud")


def test_precio_base_yogures_pack_de_4_es_por_unidad():
    from smart_shopping.domain.formatos import precio_base
    from smart_shopping.domain.modelo import Cantidad
    assert precio_base(_art(1.87, Cantidad(4, "ud"), base=7.48)) == (pytest.approx(0.4675), "ud")


def test_precio_base_peso_volumen_y_al_peso():
    from smart_shopping.domain.formatos import precio_base
    from smart_shopping.domain.modelo import Cantidad
    assert precio_base(_art(1.5, Cantidad(500, "g"), base=9.9)) == (pytest.approx(3.0), "kg")
    assert precio_base(_art(1.2, Cantidad(750, "ml"))) == (pytest.approx(1.6), "l")
    assert precio_base(_art(2.89, None, al_peso=True)) == (2.89, "kg")


def test_precio_base_sin_contenido_usa_el_de_la_tienda_o_nada():
    from smart_shopping.domain.formatos import precio_base
    assert precio_base(_art(2.0, None, base=5.0)) == (5.0, "")
    assert precio_base(_art(2.0, None)) is None


@pytest.mark.parametrize("texto,esperado", [
    ("HUEVOS ROIG GALLINAS CRIADAS EN SUELO L +68G 8 UNIDADES", Cantidad(8, "ud")),
    ("HUEVOS ROIG XL +76 G ETIQUETA NEGRA 6 UNIDADES", Cantidad(6, "ud")),
    ("HUEVOS ROIG M +58G CESTA 6 UNIDADES", Cantidad(6, "ud")),
    ("HUEVOS ROIG L +68G VITAMINAS 10 UNIDADES", Cantidad(10, "ud")),
    ("Yogur 4 unidades 125 g", Cantidad(125, "g")),  # sin «+»: el peso sigue mandando
])
def test_peso_de_pieza_con_mas_no_es_el_contenido_si_hay_recuento(texto, esperado):
    assert interpretar_contenido(texto) == esperado
