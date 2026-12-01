import pytest

from comparador.formatos import interpretar_formato, interpretar_precio
from comparador.modelo import Cantidad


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
