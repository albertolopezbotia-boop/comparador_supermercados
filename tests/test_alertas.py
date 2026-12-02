from datetime import datetime, timedelta

from comparador.alertas import Alerta, detectar

AHORA = datetime(2026, 12, 1, 10, 0)


def h(dias_atras, precio, oferta=False):
    return (AHORA - timedelta(days=dias_atras), precio, oferta)


def tipos(alertas):
    return [a.tipo for a in alertas]


def det(historial, hoy, **kw):
    return detectar(historial, hoy, AHORA, {}, tienda="dia", id_tienda="x1", **kw)


def test_sin_historial_no_hay_alertas():
    assert det([], 1.0) == []


def test_bajada_del_diez_por_ciento_contra_la_ultima_vez():
    a, = det([h(7, 2.00)], 1.80)
    assert (a.tipo, a.precio, a.precio_anterior, a.variacion_pct) == ("bajada", 1.80, 2.00, -10.0)
    assert (a.tienda, a.id_tienda, a.en_oferta) == ("dia", "x1", False)


def test_bajada_menor_del_umbral_no_cuenta():
    assert det([h(7, 2.00)], 1.82) == []


def test_referencia_con_menos_de_seis_dias_no_cuenta():
    assert det([h(5, 2.00)], 1.00) == []


def test_referencia_exactamente_a_seis_dias_cuenta():
    assert tipos(det([h(6, 2.00)], 1.00)) == ["bajada"]


def test_la_referencia_es_la_ultima_con_seis_o_mas_dias():
    hist = [h(30, 5.00), h(8, 2.00), h(3, 1.00)]
    a, = det(hist, 1.70)
    assert a.precio_anterior == 2.00


def test_registros_del_mismo_dia_se_ignoran_como_referencia():
    # el registro de hoy (ya guardado) no es referencia ni cuenta como anterior
    hist = [h(7, 2.00), h(0, 1.50), h(0, 1.50)]
    a, = det(hist, 1.50)
    assert a.precio_anterior == 2.00 and a.variacion_pct == -25.0


def test_precios_iguales_sin_alerta():
    assert det([h(14, 2.0), h(7, 2.0), h(1, 2.0)], 2.0) == []


def test_oferta_de_hoy_cuenta_y_se_marca():
    a, = det([h(7, 2.00)], 1.00, en_oferta_hoy=True)
    assert a.tipo == "bajada" and a.en_oferta is True


def test_subida_notable_es_informativa():
    a, = det([h(7, 2.00)], 2.30)
    assert (a.tipo, a.variacion_pct) == ("subida", 15.0)
    assert det([h(7, 2.00)], 2.29) == []


def test_minimo_de_ocho_semanas_con_tres_registros():
    hist = [h(40, 2.0), h(20, 1.9), h(10, 1.8)]
    assert tipos(det(hist, 1.75)) == ["minimo"]


def test_minimo_necesita_al_menos_tres_registros_contando_el_de_hoy():
    assert det([h(10, 1.8)], 1.75) == []
    assert tipos(det([h(40, 2.0), h(10, 1.8)], 1.75)) == ["minimo"]


def test_minimo_ignora_registros_fuera_de_la_ventana():
    hist = [h(70, 1.0), h(20, 1.9), h(10, 1.8)]
    assert tipos(det(hist, 1.75)) == ["minimo"]


def test_igual_al_minimo_anterior_no_es_nuevo_minimo():
    assert det([h(40, 1.75), h(20, 1.9), h(10, 1.8)], 1.75) == []


def test_bajada_y_minimo_a_la_vez():
    hist = [h(40, 2.5), h(20, 2.4), h(8, 2.2)]
    assert tipos(det(hist, 1.9)) == ["bajada", "minimo"]


def test_umbrales_configurables_y_precio_anterior_cero():
    ajustes = {"alertas": {"bajada_pct": 5, "subida_pct": 50, "dias_minimos": 2}}
    a = detectar([h(3, 2.0)], 1.9, AHORA, ajustes, tienda="dia", id_tienda="x")
    assert tipos(a) == ["bajada"]
    assert detectar([h(7, 0.0)], 1.0, AHORA, {}, tienda="dia", id_tienda="x") == []


def test_acepta_fechas_iso():
    hist = [((AHORA - timedelta(days=7)).isoformat(), 2.0, False)]
    assert tipos(det(hist, 1.0)) == ["bajada"]


def test_alerta_es_dataclass_con_campos():
    a = Alerta("dia", "1", "bajada", 1.0, 2.0, -50.0, False)
    assert a.variacion_pct == -50.0


def test_semanas_minimo_sale_de_los_ajustes_o_del_valor_por_defecto():
    from comparador.alertas import SEMANAS_MINIMO, semanas_minimo
    assert semanas_minimo({}) == SEMANAS_MINIMO
    assert semanas_minimo({"alertas": {"semanas_minimo": 4}}) == 4
