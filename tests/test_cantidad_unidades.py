"""Cantidad, formatos y envases: conversiones, magnitudes, fracciones, precisión (DEV-04, 3.6)."""

import pytest

from smart_shopping.domain.costes import cantidad_envase, coste_semana, redondear
from smart_shopping.domain.formatos import interpretar_contenido, interpretar_formato, precio_base
from smart_shopping.domain.lista import interpretar_cantidad
from smart_shopping.domain.modelo import Articulo, Cantidad
from smart_shopping.domain.unidades import MagnitudIncompatible, convertir, magnitud


def art(nombre="Producto", contenido=Cantidad(1000, "ml"), precio=2.0, formato="", al_peso=False,
        precio_unidad_base=None):
    return Articulo(
        tienda="dia", id_tienda="1", nombre=nombre, marca=None, formato=formato,
        contenido=contenido, al_peso=al_peso, precio=precio, precio_unidad_base=precio_unidad_base,
        en_oferta=False, texto_oferta=None, precio_socio=None, disponible=True, url="",
        categoria=None, ean=None, fecha="2026-12-01",
    )


# --- 1. Conversiones entre unidades compatibles ---
@pytest.mark.parametrize("texto, esperado", [
    ("1 kg", Cantidad(1000, "g")), ("0,25 kg", Cantidad(250, "g")), ("2 gramos", Cantidad(2, "g")),
    ("500 gr", Cantidad(500, "g")), ("1 l", Cantidad(1000, "ml")), ("1 lt", Cantidad(1000, "ml")),
    ("1,5 litros", Cantidad(1500, "ml")), ("33 cl", Cantidad(330, "ml")), ("2 dl", Cantidad(200, "ml")),
    ("750 ml", Cantidad(750, "ml")), ("1.250 g", Cantidad(1250, "g")), ("0,333 kg", Cantidad(333, "g")),
    ("0,1 ml", Cantidad(0.1, "ml")),
])
def test_conversion_de_formato_a_unidad_base(texto, esperado):
    assert interpretar_contenido(texto) == esperado


@pytest.mark.parametrize("valor, origen, destino, esperado", [
    (1, "kg", "g", 1000), (1500, "g", "kg", 1.5), (1, "l", "ml", 1000), (33, "cl", "ml", 330),
    (250, "ml", "l", 0.25), (2, "dl", "cl", 20), (5, "g", "g", 5), (3, "ud", "ud", 3),
    (0.1, "l", "ml", 100),
])
def test_convertir_entre_unidades_compatibles(valor, origen, destino, esperado):
    assert convertir(valor, origen, destino) == pytest.approx(esperado)


# --- 2. Separación masa / volumen ---
def test_magnitudes():
    assert [magnitud(u) for u in ("g", "kg", "ml", "l", "cl", "ud")] == [
        "masa", "masa", "volumen", "volumen", "volumen", "recuento"]


@pytest.mark.parametrize("origen, destino", [("g", "ml"), ("ml", "g"), ("kg", "l"), ("l", "kg")])
def test_masa_y_volumen_no_se_convierten(origen, destino):
    with pytest.raises(MagnitudIncompatible, match="masa|volumen"):
        convertir(1, origen, destino)


@pytest.mark.parametrize("origen, destino", [("ud", "g"), ("g", "ud"), ("ud", "kg")])
def test_recuento_y_peso_exigen_transformacion_explicita(origen, destino):
    with pytest.raises(MagnitudIncompatible, match="peso_pieza|transformación"):
        convertir(2, origen, destino)


def test_recuento_a_masa_con_peso_de_pieza_explicito():
    assert convertir(2, "ud", "g", peso_pieza=150) == 300
    assert convertir(300, "g", "ud", peso_pieza=150) == 2
    assert convertir(0.5, "ud", "kg", peso_pieza=150) == pytest.approx(0.075)


@pytest.mark.parametrize("origen, destino", [("ud", "ml"), ("ml", "ud")])
def test_recuento_y_volumen_nunca_se_convierten(origen, destino):
    with pytest.raises(MagnitudIncompatible, match="incompatibles"):
        convertir(2, origen, destino, peso_pieza=150)


@pytest.mark.parametrize("peso", [0, -5])
def test_peso_de_pieza_invalido(peso):
    with pytest.raises(ValueError, match="peso_pieza"):
        convertir(2, "ud", "g", peso_pieza=peso)


def test_unidad_desconocida():
    with pytest.raises(ValueError, match="Unidad desconocida"):
        convertir(1, "cucharada", "g")


def test_envase_en_otra_magnitud_no_cubre_la_necesidad_en_el_prototipo():
    # Comportamiento actual (sin error): no se sabe cuánto trae, se pide revisar.
    assert cantidad_envase("g", art(contenido=Cantidad(500, "ml"))) is None
    assert cantidad_envase("ml", art(contenido=Cantidad(500, "g"))) is None
    c = coste_semana(Cantidad(300, "g"), art(contenido=Cantidad(500, "ml")), 2)
    assert (c.envases, c.importe, c.sobra, c.revisar) == (1, 2.0, None, True)


# --- 3. Cantidades fraccionarias ---
@pytest.mark.parametrize("cantidad, unidad, esperado", [
    ("½", "kg", Cantidad(500, "g")), ("¼", "l", Cantidad(250, "ml")), ("1,5", "kg", Cantidad(1500, "g")),
    ("0,5", "l", Cantidad(500, "ml")), ("¾", "ud", Cantidad(0.75, "ud")),
    ("2-3", "kg", Cantidad(3000, "g")),
])
def test_cantidades_fraccionarias_de_la_lista(cantidad, unidad, esperado):
    assert interpretar_cantidad(cantidad, unidad, "x", {}) == esperado


def test_tercio_de_unidad():
    assert interpretar_cantidad("⅓", "ud", "x", {}).valor == pytest.approx(1 / 3)


def test_fraccion_de_envase_necesita_un_envase_entero():
    c = coste_semana(Cantidad(0.5, "ud"), art(contenido=Cantidad(12, "ud")), 3)
    assert c.envases == 1 and c.sobra == Cantidad(11.5, "ud")


def test_medio_envase_mas_un_poco_pide_dos():
    c = coste_semana(Cantidad(1000.5, "g"), art(contenido=Cantidad(500, "g")), 3)
    assert c.envases == 3


# --- 4. Productos por unidades y por peso ---
PESOS = {"cebolla": 150.0, "huevo": 60.0}


def test_unidades_de_lista_a_gramos_con_peso_medio():
    assert interpretar_cantidad("2", "ud", "cebolla", PESOS) == Cantidad(300, "g")
    assert interpretar_cantidad("2", "pieza", "cebolla blanca", PESOS) == Cantidad(300, "g")


def test_unidades_sin_peso_medio_se_quedan_en_unidades():
    assert interpretar_cantidad("2", "ud", "calabacín", PESOS) == Cantidad(2, "ud")


def test_envase_de_la_lista_es_una_unidad_no_un_peso():
    assert interpretar_cantidad("3", "bote", "cebolla", PESOS) == Cantidad(3, "ud")


def test_unidad_de_lista_desconocida_falla_con_error_claro():
    with pytest.raises(ValueError, match="Unidad desconocida"):
        interpretar_cantidad("1", "puñado", "perejil", PESOS)


def test_articulo_por_unidades_contra_necesidad_en_gramos():
    huevos = art("Huevos", Cantidad(6, "ud"))
    assert cantidad_envase("g", huevos, PESOS) == 360
    assert cantidad_envase("g", huevos, {}) is None
    assert cantidad_envase("g", huevos, None) is None
    c = coste_semana(Cantidad(500, "g"), huevos, 3, PESOS)
    assert c.envases == 2 and not c.revisar


def test_articulo_en_gramos_contra_necesidad_en_unidades_cuenta_piezas_o_un_envase():
    pack = art("Atún 3 x 80 g", Cantidad(240, "g"), formato="3 x 80 g")
    assert cantidad_envase("ud", pack) == 3
    bote = art("Atún", Cantidad(80, "g"))
    assert cantidad_envase("ud", bote) == 1


def test_articulo_al_peso_solo_con_necesidad_en_gramos():
    manzanas = art("Manzana", None, precio=2.0, al_peso=True)
    assert coste_semana(Cantidad(500, "g"), manzanas, 1).importe == 1.0
    c = coste_semana(Cantidad(2, "ud"), manzanas, 1)
    assert c.revisar and c.importe == 2.0


def test_precio_base_por_peso_volumen_y_unidad():
    assert precio_base(art(contenido=Cantidad(500, "g"), precio=1.5)) == (3.0, "kg")
    assert precio_base(art(contenido=Cantidad(250, "ml"), precio=1.0)) == (4.0, "l")
    assert precio_base(art(contenido=Cantidad(12, "ud"), precio=3.0)) == (0.25, "ud")
    assert precio_base(art(contenido=None, al_peso=True, precio=9.9)) == (9.9, "kg")
    assert precio_base(art(contenido=None, precio_unidad_base=4.0)) == (4.0, "")
    assert precio_base(art(contenido=None)) is None


# --- 5. Precisión decimal y redondeos ---
@pytest.mark.parametrize("x, esperado", [
    (3.585, 3.59), (2.675, 2.68), (1.005, 1.01), (0.005, 0.01), (0.0049, 0.0), (10.0, 10.0),
    (0.1 + 0.2, 0.3), (1234.565, 1234.57),
])
def test_redondeo_comercial_a_centimos(x, esperado):
    assert redondear(x) == esperado


def test_tres_decimas_cubren_con_tres_envases_exactos():
    # 0,1 * 3 = 0,30000000000000004: no debe pedir un cuarto envase
    c = coste_semana(Cantidad(0.1 * 3 * 1000, "g"), art(contenido=Cantidad(100, "g")), 2)
    assert c.envases == 3


def test_ruido_binario_en_la_division_no_suma_un_envase():
    c = coste_semana(Cantidad(300.0000000001, "g"), art(contenido=Cantidad(100, "g")), 2)
    assert c.envases == 3


def test_un_gramo_de_mas_si_suma_un_envase():
    c = coste_semana(Cantidad(301, "g"), art(contenido=Cantidad(100, "g")), 2)
    assert c.envases == 4 and c.sobra == Cantidad(99, "g")


def test_importe_total_redondeado():
    c = coste_semana(Cantidad(3, "ud"), art(contenido=Cantidad(1, "ud"), precio=1.005), 2)
    assert c.importe == 3.02


def test_al_peso_redondea_el_importe():
    assert coste_semana(Cantidad(333, "g"), art(contenido=None, precio=2.99, al_peso=True), 1).importe == 1.0


def test_formato_con_multiplicador_conserva_precision():
    assert interpretar_formato("6 x 0,33 l") == (Cantidad(1980, "ml"), False)
    assert interpretar_formato("3 x 0,1 kg") == (Cantidad(300, "g"), False)


# --- 6. Envases necesarios para cubrir una cantidad ---
@pytest.mark.parametrize("necesario, contenido, envases, sobra", [
    (1, Cantidad(1000, "ml"), 1, Cantidad(999, "ml")),
    (1000, Cantidad(1000, "ml"), 1, None),
    (1001, Cantidad(1000, "ml"), 2, Cantidad(999, "ml")),
    (2500, Cantidad(1000, "ml"), 3, Cantidad(500, "ml")),
    (22, Cantidad(12, "ud"), 2, Cantidad(2, "ud")),
    (24, Cantidad(12, "ud"), 2, None),
])
def test_envases_para_cubrir_la_cantidad(necesario, contenido, envases, sobra):
    unidad = contenido.unidad
    c = coste_semana(Cantidad(necesario, unidad), art(contenido=contenido), 3)
    assert (c.envases, c.sobra) == (envases, sobra)
    assert c.importe == redondear(envases * 2.0)


@pytest.mark.parametrize("necesario", [0, -100])
def test_necesidad_nula_o_negativa_pide_revisar(necesario):
    c = coste_semana(Cantidad(necesario, "ml"), art(), 3)
    assert c.revisar and c.envases == 1


def test_articulo_sin_contenido_pide_revisar():
    assert coste_semana(Cantidad(500, "g"), art(contenido=None), 3).revisar
