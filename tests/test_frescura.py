"""H2-04: frescura y observación vigente, con política por proveedor."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from smart_shopping.domain.frescura import (
    EstadoFrescura, PoliticaFrescura, RelojFijo, evaluar, vigente, vigente_ahora)
from smart_shopping.domain.productos import PriceObservation, ReferenciaProducto, TipoPrecio as T

REF = ReferenciaProducto("dia", "1")
T0 = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
H = timedelta(hours=1)


def obs(tipo=T.LINEAL, precio="1.00", hace=H * 0, zona="08830", valido_hasta=None,
        proveedor="p", ref=REF, origen=None):
    t = T0 - hace
    return PriceObservation(
        product_ref=ref, retailer=ref.retailer, precio=Decimal(precio), moneda="EUR",
        tipo_precio=tipo, observado_en=t, zona=zona, valido_hasta=valido_hasta,
        proveedor=proveedor, referencia_origen=origen)


def pol(**maximos):
    return PoliticaFrescura(maximos or {"p": 24 * H})


def estados(lista, ahora=T0, politica=None):
    return [e.estado for e in evaluar(lista, ahora, politica or pol())]


def test_la_politica_no_tiene_valor_por_defecto_y_valida():
    with pytest.raises(TypeError):
        PoliticaFrescura()
    with pytest.raises(ValueError):
        PoliticaFrescura({"p": timedelta(0)})
    with pytest.raises(ValueError):
        PoliticaFrescura({"": H})
    with pytest.raises(TypeError):
        PoliticaFrescura({"p": 5})


def test_maximo_del_proveedor_limite_inclusivo():
    assert estados([obs(hace=24 * H)]) == [EstadoFrescura.VIGENTE]
    assert estados([obs(hace=24 * H + timedelta(seconds=1))]) == [EstadoFrescura.CADUCADA]


def test_cada_proveedor_tiene_su_maximo():
    p = PoliticaFrescura({"a": 1 * H, "b": 48 * H})
    assert estados([obs(hace=2 * H, proveedor="a"), obs(hace=2 * H, proveedor="b")],
                   politica=p) == [EstadoFrescura.CADUCADA, EstadoFrescura.VIGENTE]


def test_valido_hasta_prevalece_sobre_el_maximo():
    larga = obs(hace=100 * H, valido_hasta=T0 + H)  # más vieja que el máximo pero aún válida
    corta = obs(hace=1 * H, valido_hasta=T0 - timedelta(minutes=1))  # reciente pero vencida
    assert estados([larga, corta]) == [EstadoFrescura.VIGENTE, EstadoFrescura.CADUCADA]
    assert estados([obs(valido_hasta=T0)]) == [EstadoFrescura.VIGENTE]  # inclusivo


def test_proveedor_sin_maximo_o_ausente_sin_valido_hasta_es_caducada():
    assert estados([obs(proveedor="otro")]) == [EstadoFrescura.CADUCADA]
    assert estados([obs(proveedor=None)]) == [EstadoFrescura.CADUCADA]
    assert estados([obs(proveedor=None, valido_hasta=T0 + H)]) == [EstadoFrescura.VIGENTE]


def test_socio_nunca_es_vigente():
    s = obs(T.SOCIO, valido_hasta=T0 + 100 * H)
    assert estados([s]) == [EstadoFrescura.NO_APLICABLE]
    assert vigente([s], T0, pol(), zona="08830") is None


def test_la_oferta_prevalece_sobre_la_lineal_aunque_sea_mas_antigua():
    lineal, oferta = obs(T.LINEAL, "2.00", hace=0 * H), obs(T.OFERTA, "1.50", hace=5 * H)
    assert vigente([lineal, oferta], T0, pol(), zona="08830") is oferta


def test_oferta_caducada_cae_a_la_lineal_y_se_marca():
    lineal = obs(T.LINEAL, "2.00")
    oferta = obs(T.OFERTA, "1.50", hace=2 * H, valido_hasta=T0 - H)
    assert vigente([oferta, lineal], T0, pol(), zona="08830") is lineal
    assert estados([oferta, lineal]) == [EstadoFrescura.CADUCADA, EstadoFrescura.VIGENTE]


def test_gana_la_mas_reciente_del_mismo_tipo():
    vieja, nueva = obs(precio="3", hace=5 * H), obs(precio="2", hace=1 * H)
    assert vigente([nueva, vieja], T0, pol(), zona="08830") is nueva
    assert vigente([vieja, nueva], T0, pol(), zona="08830") is nueva


def test_desempate_determinista_independiente_del_orden():
    a = obs(precio="1.00", valido_hasta=T0 + 1 * H)
    b = obs(precio="1.00", valido_hasta=T0 + 2 * H)  # mismo instante: gana el valido_hasta mayor
    c = obs(precio="1.20", valido_hasta=T0 + 2 * H)  # y a igualdad, el precio mayor (prudente)
    d = obs(precio="1.20", valido_hasta=T0 + 2 * H, origen="z")  # y luego la referencia
    sin_fin = obs(precio="9.00")  # sin valido_hasta pierde frente a uno con valido_hasta
    for orden in ([a, b], [b, a]):
        assert vigente(orden, T0, pol(), zona="08830") is b
    for orden in ([b, c], [c, b]):
        assert vigente(orden, T0, pol(), zona="08830") is c
    for orden in ([c, d], [d, c]):
        assert vigente(orden, T0, pol(), zona="08830") is d
    for orden in ([a, sin_fin], [sin_fin, a]):
        assert vigente(orden, T0, pol(), zona="08830") is a


def test_zona_exacta_y_none_no_se_mezclan():
    cp, sin = obs(zona="08830", precio="1"), obs(zona=None, precio="2")
    assert vigente([cp, sin], T0, pol(), zona="08830") is cp
    assert vigente([cp, sin], T0, pol(), zona=None) is sin
    assert vigente([sin], T0, pol(), zona="08830") is None
    assert vigente([cp], T0, pol(), zona="08001") is None
    assert vigente([cp], T0, pol(), zona=None) is None


def test_varios_productos_no_se_mezclan():
    otro = obs(ref=ReferenciaProducto("dia", "2"))
    with pytest.raises(ValueError):
        vigente([obs(), otro], T0, pol(), zona="08830")


def test_por_unidad_medida_solo_si_no_hay_lineal_ni_oferta():
    u = obs(T.POR_UNIDAD_MEDIDA, "4.00")
    lineal = obs(T.LINEAL, "2.00", hace=10 * H)
    assert vigente([u, lineal], T0, pol(), zona="08830") is lineal
    assert vigente([u], T0, pol(), zona="08830") is u


def test_nada_vigente_devuelve_none_y_lo_caducado_nunca_se_presenta_como_actual():
    vieja = obs(hace=100 * H)
    assert vigente([vieja], T0, pol(), zona="08830") is None
    assert vigente([], T0, pol(), zona="08830") is None
    assert estados([vieja]) == [EstadoFrescura.CADUCADA]


def test_evaluar_conserva_orden_y_no_modifica_ni_borra():
    lista = [obs(hace=100 * H), obs(T.SOCIO), obs()]
    antes = list(lista)
    ev = evaluar(lista, T0, pol())
    assert [e.observacion for e in ev] == antes and lista == antes
    assert [e.estado for e in ev] == [EstadoFrescura.CADUCADA, EstadoFrescura.NO_APLICABLE,
                                      EstadoFrescura.VIGENTE]
    with pytest.raises(Exception):
        ev[0].estado = EstadoFrescura.VIGENTE  # inmutable


def test_ahora_debe_llevar_zona_horaria():
    with pytest.raises(ValueError):
        evaluar([obs()], datetime(2026, 12, 1, 12, 0), pol())


def test_el_resultado_depende_del_instante_no_del_orden_de_entrada():
    o = obs(hace=0 * H)
    assert vigente([o], T0 + 23 * H, pol(), zona="08830") is o
    assert vigente([o], T0 + 25 * H, pol(), zona="08830") is None


def test_observacion_posterior_al_reloj_se_trata_por_valido_hasta_o_maximo():
    futura = obs(hace=-2 * H)  # observada 2 h después de «ahora»: edad negativa
    assert estados([futura]) == [EstadoFrescura.VIGENTE]


def test_reloj_inyectable():
    o = obs()
    assert vigente_ahora([o], pol(), RelojFijo(T0), zona="08830") is o
    assert vigente_ahora([o], pol(), RelojFijo(T0 + 30 * H), zona="08830") is None
