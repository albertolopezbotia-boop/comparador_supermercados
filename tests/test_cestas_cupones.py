from comparador.cestas import construir_cestas
from comparador.cupones import Cupon
from tests.test_cestas import op, prod


def vale(tienda="dia", valor=3.0, minimo=30.0, linea=2):
    return Cupon(linea, tienda, "", "", "importe_fijo", valor, minimo=minimo)


def productos():
    return [prod(1), prod(2)]


def test_vale_se_resta_si_el_subtotal_de_la_tienda_llega_al_minimo():
    ops = [op(1, "dia", 20.0, 5), op(2, "dia", 12.0, 5)]
    c = construir_cestas(productos(), ops, vales=[vale()])
    cesta = c.por_tienda["dia"]["barata"]
    assert cesta.total == 29.0
    assert cesta.vales == [("dia", "Dia: vale de 3,00 € en la cesta (al gastar 30,00 €)", 3.0)]


def test_vale_no_se_aplica_por_debajo_del_minimo_o_de_otra_tienda():
    ops = [op(1, "dia", 20.0, 5), op(2, "dia", 9.0, 5), op(1, "condis", 40.0, 5), op(2, "condis", 1.0, 5)]
    c = construir_cestas(productos(), ops, vales=[vale()])
    assert c.por_tienda["dia"]["barata"].total == 29.0 and c.por_tienda["dia"]["barata"].vales == []
    assert c.por_tienda["condis"]["barata"].total == 41.0 and c.por_tienda["condis"]["barata"].vales == []


def test_vale_sin_minimo_y_nunca_deja_el_total_en_negativo():
    ops = [op(1, "dia", 1.0, 5), op(2, "dia", 1.0, 5)]
    cesta = construir_cestas(productos(), ops, vales=[vale(valor=5.0, minimo=None)]).por_tienda["dia"]["barata"]
    assert cesta.total == 0.0 and cesta.vales[0][2] == 2.0


def test_en_la_combinada_el_vale_mira_el_subtotal_de_su_tienda():
    ops = [op(1, "dia", 31.0, 5), op(2, "dia", 5.0, 5), op(2, "condis", 1.0, 5), op(1, "condis", 50.0, 5)]
    c = construir_cestas(productos(), ops, vales=[vale()])
    comb = c.combinada["barata"]  # producto 1 en Dia (31) y producto 2 en Condis (1)
    assert [o.tienda for o in comb.lineas] == ["dia", "condis"]
    assert comb.total == 29.0 and [v[0] for v in comb.vales] == ["dia"]


def test_lidl_no_tiene_cesta_el_vale_no_cambia_nada():
    ops = [op(1, "lidl", 40.0, 5), op(1, "dia", 31.0, 5)]
    c = construir_cestas([prod(1)], ops, {"lidl"}, vales=[vale("lidl")])
    assert "lidl" not in c.por_tienda and c.por_tienda["dia"]["barata"].total == 31.0


def test_sin_vales_todo_igual():
    c = construir_cestas(productos(), [op(1, "dia", 2.0, 5), op(2, "dia", 3.0, 5)])
    assert c.por_tienda["dia"]["barata"].total == 5.0 and c.por_tienda["dia"]["barata"].vales == []
