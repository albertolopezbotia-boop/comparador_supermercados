import pytest

from comparador.costes import coste_semana
from comparador.cupones import Cupon
from comparador.modelo import Cantidad
from tests.test_costes import art


def cup(tipo, valor, minimo=None, socio=False, unidades=1, pago=1.0, notas=""):
    if tipo == "nxm":
        unidades, pago = int(valor), pago
    if tipo == "segunda_pct":
        unidades, pago = 2, 2 - valor / 100
    return Cupon(2, "dia", "Producto", "", tipo, float(valor), unidades, pago, minimo,
                 socio=socio, notas=notas)


L2 = Cantidad(2000, "ml")  # 2 envases de 1 l
L1 = Cantidad(1000, "ml")


def test_sin_cupon_todo_igual():
    c = coste_semana(L2, art(precio=2.0), 4)
    assert (c.cupon, c.descuento_cupon, c.cupon_motivo) == (None, 0.0, None)


def test_porcentaje():
    c = coste_semana(L2, art(precio=2.0), 4, cupon=cup("porcentaje", 20))
    assert c.importe == 3.2 and c.envases == 2 and c.descuento_cupon == 0.8
    assert c.cupon == "Dia: 20 % en Producto"
    assert c.aviso == "cupón manual: Dia: 20 % en Producto: ahorras 0,80 €"


def test_euros_por_unidad_y_nunca_por_debajo_de_cero():
    assert coste_semana(L2, art(precio=2.0), 4, cupon=cup("euros_unidad", 0.5)).importe == 3.0
    c = coste_semana(L2, art(precio=0.8), 4, cupon=cup("euros_unidad", 1))
    assert c.importe == 0.0 and c.descuento_cupon == 1.6


def test_minimo_de_unidades_no_cumplido_no_aplica_y_dice_por_que():
    c = coste_semana(L1, art(precio=2.0), 4, cupon=cup("euros_unidad", 1, minimo=2))
    assert c.importe == 2.0 and c.cupon is None and c.descuento_cupon == 0.0
    assert c.cupon_motivo == "mínimo 2 unidades (la cesta lleva 1)"
    assert coste_semana(L2, art(precio=2.0), 4, cupon=cup("euros_unidad", 1, minimo=2)).importe == 2.0


def test_nxm_con_las_unidades_que_ya_se_compran():
    c = coste_semana(Cantidad(6000, "ml"), art(precio=2.0), 4, cupon=cup("nxm", 3, pago=2.0))
    assert c.envases == 6 and c.importe == 8.0 and c.descuento_cupon == 4.0


def test_2x1_compra_de_mas_si_cabe_en_la_vida_util():
    c = coste_semana(L1, art(precio=2.0), 4, cupon=cup("nxm", 2, pago=1.0))
    assert c.envases == 2 and c.importe == 2.0 and c.descuento_cupon == 2.0
    assert c.sobra == Cantidad(1000, "ml")
    assert c.cupon_mas_hoy == 0.0
    assert c.aviso == ("cupón manual: Dia: 2x1 en Producto: compras 2, te duran 2 semanas, "
                       "pagas +0,00 € hoy, ahorras 2,00 € a medio plazo")


def test_2x1_no_se_aplica_si_lo_de_mas_caduca_antes():
    c = coste_semana(L1, art(precio=2.0), 1, cupon=cup("nxm", 2, pago=1.0))
    assert c.envases == 1 and c.importe == 2.0 and c.cupon is None
    assert "caducan antes" in c.cupon_motivo and "2 envases" in c.cupon_motivo


def test_segunda_unidad_porcentaje():
    c = coste_semana(L2, art(precio=2.0), 4, cupon=cup("segunda_pct", 50))
    assert c.importe == 3.0 and c.descuento_cupon == 1.0 and c.cupon_mas_hoy is None
    assert c.aviso.endswith("ahorras 1,00 €")


def test_cupon_que_obliga_a_comprar_de_mas_dice_lo_que_pagas_hoy_y_lo_que_ahorras_luego():
    c = coste_semana(L1, art(precio=2.0), 4, cupon=cup("segunda_pct", 50))
    assert c.envases == 2 and c.importe == 3.0 and c.cupon_mas_hoy == 1.0
    assert c.descuento_cupon == 1.0  # 2 uds a 2,00 sin cupón = 4,00; con cupón 3,00
    assert "compras 2" in c.aviso and "pagas +1,00 € hoy" in c.aviso
    assert "ahorras 1,00 € a medio plazo" in c.aviso
    c = coste_semana(L1, art(precio=2.0), 4, cupon=cup("nxm", 3, pago=2.0))
    assert c.importe == 4.0 and c.cupon_mas_hoy == 2.0 and c.descuento_cupon == 2.0
    assert "pagas +2,00 € hoy, ahorras 2,00 € a medio plazo" in c.aviso


def test_cupon_sobre_el_precio_que_deja_la_oferta_de_estante():
    a = art(precio=2.0, oferta="2x1")  # en el estante: 2 envases por 2,00 €
    assert coste_semana(L2, a, 4).importe == 2.0
    c = coste_semana(L2, a, 4, cupon=cup("porcentaje", 50))
    assert c.importe == 1.0 and c.descuento_cupon == 1.0 and c.oferta_aplicada == "2x1"
    c = coste_semana(L2, a, 4, cupon=cup("euros_unidad", 1))  # 1,00 € por unidad ya a 1,00 €
    assert c.importe == 0.0
    d = art(precio=2.0, oferta="Dto 0,50 € en la unidad")
    assert coste_semana(L2, d, 4, cupon=cup("porcentaje", 10)).importe == 2.7


def test_producto_al_peso_solo_admite_porcentaje():
    a = art(contenido=None, precio=2.0, al_peso=True)
    c = coste_semana(Cantidad(1500, "g"), a, 1, cupon=cup("porcentaje", 10))
    assert c.importe == 2.7 and c.descuento_cupon == 0.3
    c = coste_semana(Cantidad(1500, "g"), a, 1, cupon=cup("euros_unidad", 1))
    assert c.importe == 3.0 and c.cupon is None and "al peso" in c.cupon_motivo


def test_cupon_con_socio_lleva_la_etiqueta():
    c = coste_semana(L1, art(precio=2.0), 4, cupon=cup("porcentaje", 20, socio=True))
    assert c.cupon == "Dia: 20 % en Producto (con tarjeta de socio)"
    assert "con tarjeta de socio" in c.aviso


def test_vale_de_cesta_no_es_de_producto():
    c = coste_semana(L1, art(precio=2.0), 4, cupon=cup("importe_fijo", 3))
    assert c.importe == 2.0 and c.cupon is None and c.cupon_motivo is None


@pytest.mark.parametrize("necesario", [Cantidad(0, "ml"), Cantidad(500, "g")])
def test_sin_poder_calcular_el_envase_no_aplica_el_cupon(necesario):
    c = coste_semana(necesario, art(precio=2.0), 4, cupon=cup("porcentaje", 20))
    assert c.importe == 2.0 and c.cupon is None and c.cupon_motivo
