"""H2-03: clasificación por niveles, confianza y decisión (capa nueva sobre `emparejar`)."""

import pytest

from smart_shopping.domain.clasificacion_emparejamiento import (
    AccionRevision, Candidato, Clasificacion, ClasificadorExperimental, PoliticaExperimental,
    Revision, aplicar_revision, crear_match, crear_matches, reevaluar)
from smart_shopping.domain.modelo import Cantidad, ProductoLista
from smart_shopping.domain.productos import (
    DecisionEmparejamiento as D, NivelEmparejamiento as N, Product)


def _lista(id=1):
    return ProductoLista(id, "leche entera", Cantidad(1, "l"), "lácteos", None, True, "")


def _product(retailer="dia", id_externo="1"):
    return Product(id=f"{retailer}:{id_externo}", retailer=retailer, id_externo=id_externo,
                   nombre="Leche entera 1 l")


def _clasif():
    return ClasificadorExperimental(corte_exacta=90, corte_equivalente=60)


def _politica():
    return PoliticaExperimental(aceptar_desde=90, revisar_desde=60)


class _Fijo:  # clasificador inyectado de prueba
    def clasificar(self, candidato):
        return Clasificacion(N.ALTERNATIVA, "siempre alternativa")


class _Rechaza:  # política inyectada de prueba
    def decidir(self, puntuacion, nivel):
        return D.RECHAZADA


def test_los_parametros_experimentales_no_tienen_valor_por_defecto():
    with pytest.raises(TypeError):
        ClasificadorExperimental()
    with pytest.raises(TypeError):
        PoliticaExperimental()
    assert ClasificadorExperimental.EXPERIMENTAL and PoliticaExperimental.EXPERIMENTAL


def test_parametros_incoherentes_fallan():
    with pytest.raises(ValueError):
        PoliticaExperimental(aceptar_desde=50, revisar_desde=60)
    with pytest.raises(ValueError):
        ClasificadorExperimental(corte_exacta=50, corte_equivalente=60)


@pytest.mark.parametrize("puntuacion,aprox,nivel", [
    (95, False, N.EXACTA), (95, True, N.EQUIVALENTE), (70, False, N.EQUIVALENTE),
    (60, False, N.EQUIVALENTE), (59, False, N.ALTERNATIVA)])
def test_clasificador_experimental(puntuacion, aprox, nivel):
    c = _clasif().clasificar(Candidato(_lista(), _product(), puntuacion, aprox))
    assert c.nivel is nivel and c.motivo


def test_crear_match_separa_nivel_confianza_y_decision():
    m = crear_match(Candidato(_lista(7), _product(), 95.0), _clasif(), _politica())
    assert (m.nivel, m.decision, m.puntuacion) == (N.EXACTA, D.ACEPTADA, 95.0)
    assert m.producto_lista_id == 7 and not m.revisado_manualmente and "experimental" in m.motivo


def test_la_decision_depende_solo_de_la_politica_inyectada():
    m = crear_match(Candidato(_lista(), _product(), 95.0), _clasif(), _Rechaza())
    assert m.nivel is N.EXACTA and m.decision is D.RECHAZADA


def test_el_nivel_depende_solo_del_clasificador_inyectado():
    m = crear_match(Candidato(_lista(), _product(), 95.0), _Fijo(), _politica())
    assert m.nivel is N.ALTERNATIVA and m.decision is D.ACEPTADA
    assert "siempre alternativa" in m.motivo


@pytest.mark.parametrize("p,d", [(90, D.ACEPTADA), (89.9, D.REVISAR), (60, D.REVISAR),
                                 (59.9, D.RECHAZADA)])
def test_politica_experimental(p, d):
    assert _politica().decidir(p, N.EXACTA) is d


def test_revision_aceptar_rechazar_y_cambiar_nivel():
    m = crear_match(Candidato(_lista(), _product(), 70.0), _clasif(), _politica())
    assert m.decision is D.REVISAR
    a = aplicar_revision(m, Revision(AccionRevision.ACEPTAR))
    assert a.decision is D.ACEPTADA and a.revisado_manualmente and a.nivel is m.nivel
    r = aplicar_revision(m, Revision(AccionRevision.RECHAZAR))
    assert r.decision is D.RECHAZADA and r.revisado_manualmente
    c = aplicar_revision(m, Revision(AccionRevision.CAMBIAR_NIVEL, N.EXACTA))
    assert c.nivel is N.EXACTA and c.decision is D.ACEPTADA and c.revisado_manualmente
    assert c.puntuacion == m.puntuacion and c.product_ref == m.product_ref
    assert m.revisado_manualmente is False  # inmutable


def test_cambiar_nivel_exige_nivel_y_otras_acciones_no_lo_admiten():
    with pytest.raises(ValueError):
        Revision(AccionRevision.CAMBIAR_NIVEL)
    with pytest.raises(ValueError):
        Revision(AccionRevision.ACEPTAR, N.EXACTA)


def test_la_revision_prevalece_sobre_la_politica():
    cand = Candidato(_lista(), _product(), 95.0)
    m = aplicar_revision(crear_match(cand, _clasif(), _politica()), Revision(AccionRevision.RECHAZAR))
    otra = reevaluar(m, cand, _clasif(), _politica())
    assert otra is m
    sin_revisar = crear_match(cand, _clasif(), _politica())
    assert reevaluar(sin_revisar, cand, _clasif(), _Rechaza()).decision is D.RECHAZADA


def test_nunca_se_empareja_entre_retailers_distintos():
    cands = [Candidato(_lista(), _product(r, "9"), 95.0) for r in ("dia", "lidl", "condis")]
    ms = crear_matches(cands, _clasif(), _politica())
    assert [m.product_ref.retailer for m in ms] == ["dia", "lidl", "condis"]
    assert len({m.product_ref for m in ms}) == 3  # cada Product conserva su propio match
    # un mismo EAN en dos retailers no los fusiona (D2)
    a = Product(id="dia:1", retailer="dia", id_externo="1", nombre="x", ean="8480000000013")
    b = Product(id="lidl:1", retailer="lidl", id_externo="1", nombre="x", ean="8480000000013")
    ma, mb = (crear_match(Candidato(_lista(), p, 95.0), _clasif(), _politica()) for p in (a, b))
    assert ma.product_ref != mb.product_ref
    assert ma.product_ref.retailer == "dia" and mb.product_ref.retailer == "lidl"


def test_la_revision_no_puede_cambiar_el_producto():
    m = crear_match(Candidato(_lista(), _product("dia"), 95.0), _clasif(), _politica())
    r = aplicar_revision(m, Revision(AccionRevision.ACEPTAR))
    assert r.product_ref.retailer == "dia" and r.product_ref == m.product_ref


def test_crear_matches_rechaza_candidatos_de_distinta_lista_duplicando_producto():
    c = Candidato(_lista(), _product("dia", "1"), 95.0)
    with pytest.raises(ValueError):
        crear_matches([c, c], _clasif(), _politica())  # mismo (lista, producto) dos veces


def test_candidato_valida_tipos():
    with pytest.raises(TypeError):
        Candidato("x", _product(), 90.0)
    with pytest.raises(TypeError):
        Candidato(_lista(), "x", 90.0)
