from pathlib import Path

from comparador.cestas import (
    Cestas, Opcion, cargar_recetas, cargar_transformaciones, construir_cestas,
    opciones_alternativas,
)
from comparador.costes import Coste
from comparador.modelo import Articulo, Cantidad, ProductoLista
from comparador.salud.valorar import Valoracion

RAIZ = Path(__file__).resolve().parent.parent


def prod(id, nombre="Leche", cant=Cantidad(1000, "ml"), alt=None):
    return ProductoLista(id, nombre, cant, "Lácteos", alt, True, "")


def art(tienda="dia", nombre="X", contenido=Cantidad(1000, "ml"), precio=1.0):
    return Articulo(
        tienda=tienda, id_tienda="1", nombre=nombre, marca=None, formato="",
        contenido=contenido, al_peso=False, precio=precio, precio_unidad_base=None,
        en_oferta=False, texto_oferta=None, precio_socio=None, disponible=True,
        url="", categoria=None, ean=None, fecha="2026-12-01",
    )


def val(p):
    if p is None:
        return Valoracion(None, "sin_datos", [])
    return Valoracion(p, "verde" if p >= 8 else "ambar", [])


def op(pid, tienda, importe, punt, tipo="normal"):
    return Opcion(pid, tienda, art(tienda), tipo,
                  Coste(1, importe, None, None, None, False), val(punt), None)


def test_saludable_elige_mejor_valoracion_aunque_cara_y_desempata_por_precio():
    p = [prod(1)]
    c = construir_cestas(p, [op(1, "dia", 1.0, 5), op(1, "dia", 3.0, 9), op(1, "dia", 2.0, 9)])
    assert c.por_tienda["dia"]["saludable"].lineas[0].coste.importe == 2.0


def test_barata_elige_menor_importe_y_desempata_por_valoracion():
    p = [prod(1)]
    c = construir_cestas(p, [op(1, "dia", 1.0, 5), op(1, "dia", 1.0, 8), op(1, "dia", 3.0, 10)])
    linea = c.por_tienda["dia"]["barata"].lineas[0]
    assert linea.coste.importe == 1.0 and linea.valoracion.puntuacion == 8


def test_cesta_lista_faltantes():
    p = [prod(1), prod(2)]
    c = construir_cestas(p, [op(1, "dia", 1.0, 5), op(2, "dia", 2.0, 5), op(1, "condis", 1.5, 5)])
    cc = c.por_tienda["condis"]["barata"]
    assert cc.faltan == [2] and cc.total == 1.5
    assert c.por_tienda["dia"]["barata"].faltan == []


def test_combinada_elige_tienda_por_producto():
    p = [prod(1), prod(2)]
    ops = [op(1, "dia", 1.0, 5), op(1, "condis", 2.0, 5),
           op(2, "dia", 5.0, 5), op(2, "condis", 3.0, 5)]
    c = construir_cestas(p, ops)
    comb = c.combinada["barata"]
    assert comb.total == 4.0 and {o.tienda for o in comb.lineas} == {"dia", "condis"}


def test_lidl_solo_ofertas():
    p = [prod(1)]
    ops = [op(1, "dia", 2.0, 5), op(1, "lidl", 0.5, 5), op(1, "lidl", 0.8, 5)]
    c = construir_cestas(p, ops, tiendas_solo_ofertas={"lidl"})
    assert "lidl" not in c.por_tienda
    assert c.combinada["barata"].total == 2.0
    assert [o.coste.importe for o in c.ofertas_solo] == [0.5]


def test_etiquetas():
    p = [prod(1)]
    c = construir_cestas(p, [op(1, "dia", 1.0, 6), op(1, "condis", 1.5, 9)])
    assert "la más barata" in c.etiquetas["dia:barata"]
    assert "0,50 € más cara que la más barata" in c.etiquetas["condis:barata"]
    assert "la más saludable" in c.etiquetas["condis:saludable"]
    assert "valoración 9,0/10" in c.etiquetas["condis:saludable"]


def test_sin_datos_detras_de_los_valorados():
    p = [prod(1)]
    c = construir_cestas(p, [op(1, "dia", 1.0, None), op(1, "dia", 5.0, 3)])
    assert c.por_tienda["dia"]["saludable"].lineas[0].valoracion.puntuacion == 3
    ops = [op(1, "dia", 1.0, None), op(1, "dia", 1.0, 3)]
    assert construir_cestas(p, ops).por_tienda["dia"]["barata"].lineas[0].valoracion.puntuacion == 3


def test_media_ignora_sin_datos():
    p = [prod(1), prod(2)]
    c = construir_cestas(p, [op(1, "dia", 1, 8), op(2, "dia", 1, None)])
    assert c.por_tienda["dia"]["barata"].valoracion_media == 8


def test_yogur_casero():
    recetas = cargar_recetas(RAIZ / "config" / "recetas.yaml")
    leche = art("dia", "Leche entera", Cantidad(1000, "ml"), 0.95)
    yogur = art("dia", "Yogur natural pack 4", Cantidad(4, "ud"), 1.20)
    ops = opciones_alternativas(
        prod(1, "Yogur natural", Cantidad(8, "ud")),
        {"leche entera": [leche], "yogur natural": [yogur]}, recetas, [],
    )
    assert len(ops) == 1
    o = ops[0]
    assert o.tipo == "casera" and o.coste.importe == 1.25 and o.preparacion
    assert o.tienda == "dia"


def test_parmesano_tm7():
    trans = cargar_transformaciones(RAIZ / "config" / "transformaciones.csv")
    cuna = art("dia", "Parmesano cuña", Cantidad(200, "g"), 3.5)
    ops = opciones_alternativas(
        prod(1, "Parmesano", Cantidad(80, "g")),
        {"parmesano/grana padano en cuña": [cuna]}, {}, trans,
    )
    assert len(ops) == 1
    o = ops[0]
    assert o.tipo == "tm7" and o.preparacion == "rallar en TM7"
    assert o.coste.envases == 1 and o.coste.sobra == Cantidad(120, "g")


def test_tm7_usa_alternativa_tm7_de_la_lista_como_termino():
    trans = cargar_transformaciones(RAIZ / "config" / "transformaciones.csv")
    cuna = art("condis", "Parmesano cuña", Cantidad(200, "g"), 3.5)
    p = prod(1, "Parmesano", Cantidad(80, "g"), alt="parmesano cuña")
    ops = opciones_alternativas(p, {"parmesano cuña": [cuna]}, {}, trans)
    assert [(o.tipo, o.tienda, o.preparacion) for o in ops] == [("tm7", "condis", "rallar en TM7")]
    # la clave del csv no se usa cuando la lista indica su propio término
    assert opciones_alternativas(p, {"parmesano/grana padano en cuña": [cuna]}, {}, trans) == []


def test_tm7_no_casa_por_subcadena():
    trans = cargar_transformaciones(RAIZ / "config" / "transformaciones.csv")
    cuna = art("dia", "x", Cantidad(200, "g"), 3.5)
    p = prod(1, "Parmesano vegano", Cantidad(80, "g"))
    assert opciones_alternativas(p, {"parmesano/grana padano en cuña": [cuna]}, {}, trans) == []


def test_sin_alternativa_para_otros_productos():
    assert opciones_alternativas(prod(1, "Arroz", Cantidad(100, "g")), {}, {}, []) == []


def test_transformacion_para_es_publica():
    from comparador.cestas import Transformacion, transformacion_para
    from comparador.modelo import Cantidad, ProductoLista
    t = Transformacion("parmesano rallado", "parmesano en cuña", "rallar en TM7")
    p = ProductoLista(1, "Parmesano", Cantidad(80, "g"), "Lácteos", None, True, "")
    assert transformacion_para(p, [t]) == t
    otro = ProductoLista(2, "Leche", Cantidad(1, "ud"), "Lácteos", None, True, "")
    assert transformacion_para(otro, [t]) is None


def test_alternativas_no_entran_en_cestas():
    p = [prod(1)]
    ops = [op(1, "dia", 3.0, 5), op(1, "dia", 0.5, 10, "casera"),
           op(1, "condis", 0.6, 10, "tm7"), op(1, "condis", 4.0, 6)]
    c = construir_cestas(p, ops)
    cestas = [c.combinada] + [c.por_tienda[t] for t in c.por_tienda]
    for porm in cestas:
        for m in ("barata", "saludable"):
            assert all(o.tipo == "normal" for o in porm[m].lineas)
    assert c.combinada["barata"].total == 3.0
    assert any(o.tipo in ("tm7", "casera") for o in ops)  # siguen en la lista de opciones


def test_cestas_elegibles():
    p = [prod(1)]
    ops = [op(1, "dia", 1.0, 5), op(1, "condis", 2.0, 7), op(1, "lidl", 0.5, 5)]
    c = construir_cestas(p, ops, tiendas_solo_ofertas={"lidl"})
    assert c.elegibles() == [("combinada", "Dia + Condis"), ("dia", "Solo Dia"),
                             ("condis", "Solo Condis")]
    for clave, _ in c.elegibles():
        cestas = c.combinada if clave == "combinada" else c.por_tienda[clave]
        assert set(cestas) == {"barata", "saludable"}


def test_alternativas_ignoran_articulos_que_no_casan_con_el_termino():
    """Un artículo buscado para «parmesano cuña» que no es parmesano nunca da opción tm7."""
    trans = cargar_transformaciones(RAIZ / "config" / "transformaciones.csv")
    patata = art("lidl", "Patata granel", Cantidad(1000, "g"), 1.0)
    cuna = art("dia", "Parmesano cuña", Cantidad(200, "g"), 3.5)
    p = prod(1, "Parmesano", Cantidad(80, "g"), alt="parmesano cuña")
    ops = opciones_alternativas(p, {"parmesano cuña": [patata, cuna]}, {}, trans)
    assert [o.tienda for o in ops] == ["dia"]


def test_casera_ignora_ingredientes_que_no_casan():
    recetas = cargar_recetas(RAIZ / "config" / "recetas.yaml")
    leche = art("dia", "Leche entera", Cantidad(1000, "ml"), 0.95)
    mal = art("lidl", "Detergente líquido", Cantidad(1000, "ml"), 0.5)
    yogur = art("dia", "Yogur natural pack 4", Cantidad(4, "ud"), 1.20)
    ops = opciones_alternativas(
        prod(1, "Yogur natural", Cantidad(8, "ud")),
        {"leche entera": [leche, mal], "yogur natural": [yogur]}, recetas, [])
    assert [o.tienda for o in ops] == ["dia"]


def op_rev(pid, tienda, importe, revisar, nombre="X", solo_coste=False):
    """`revisar`: el emparejado necesitó revisión (y la página lo marca); `solo_coste`: la
    incertidumbre es solo del coste («1 unidad = 1 envase»)."""
    return Opcion(pid, tienda, art(tienda, nombre), "normal",
                  Coste(1, importe, None, None, None, revisar or solo_coste), val(None), None,
                  revisar_emparejado=revisar)


def test_la_cesta_prefiere_la_opcion_sin_revisar_aunque_sea_mas_cara():
    p = prod(1, "Judía verde")
    opciones = [op_rev(1, "condis", 1.79, True, "JUDÍAS VERDES CONDIS 1 KG congeladas"),
                op_rev(1, "condis", 2.50, False, "JUDÍAS VERDES BOTE")]
    c = construir_cestas([p], opciones)
    for modo in ("barata", "saludable"):
        linea = c.por_tienda["condis"][modo].lineas[0]
        assert linea.articulo.nombre == "JUDÍAS VERDES BOTE" and not linea.coste.revisar
        assert c.combinada[modo].lineas[0].articulo.nombre == "JUDÍAS VERDES BOTE"


def test_si_solo_hay_opciones_a_revisar_se_elige_la_mejor_y_queda_marcada():
    p = prod(1, "Judía verde")
    opciones = [op_rev(1, "condis", 1.79, True, "congelada"), op_rev(1, "condis", 2.5, True, "otra")]
    linea = construir_cestas([p], opciones).por_tienda["condis"]["barata"].lineas[0]
    assert linea.articulo.nombre == "congelada" and linea.coste.revisar


def test_combinada_una_opcion_limpia_de_otra_tienda_gana_a_una_a_revisar():
    p = prod(1, "Judía verde")
    opciones = [op_rev(1, "dia", 1.0, True, "dia congelada"),
                op_rev(1, "condis", 2.0, False, "condis normal"),
                op_rev(1, "condis", 0.5, True, "condis congelada")]
    c = construir_cestas([p], opciones)
    for modo in ("barata", "saludable"):
        linea = c.combinada[modo].lineas[0]
        assert linea.articulo.nombre == "condis normal" and not linea.coste.revisar
    # las cestas de una sola tienda no cambian
    assert c.por_tienda["condis"]["barata"].lineas[0].articulo.nombre == "condis normal"
    assert c.por_tienda["dia"]["barata"].lineas[0].articulo.nombre == "dia congelada"
    assert c.por_tienda["dia"]["barata"].lineas[0].coste.revisar


def test_combinada_sin_ninguna_limpia_compiten_las_de_revisar():
    p = prod(1, "Judía verde")
    opciones = [op_rev(1, "dia", 1.0, True, "dia congelada"), op_rev(1, "condis", 2.0, True, "otra")]
    assert construir_cestas([p], opciones).combinada["barata"].lineas[0].articulo.nombre == "dia congelada"


def test_revisar_solo_por_coste_no_pierde_contra_una_opcion_limpia_mas_cara():
    # casos reales de la caché del 01/12/2026
    casos = [("Puerro", "Puerro unidad", 0.89, "Puerros 500 g", 7.17),
             ("Berenjena", "Berenjena unidad", 0.79, "Berenjena", 1.88),
             ("Cebolla", "Cebolla tierna unidad", 0.79, "Cebolla malla", 1.59)]
    for nombre, barata, pb, cara, pc in casos:
        opciones = [op_rev(1, "dia", pb, False, barata, solo_coste=True),
                    op_rev(1, "dia", pc, False, cara)]
        c = construir_cestas([prod(1, nombre)], opciones)
        for modo in ("barata", "saludable"):
            assert c.por_tienda["dia"][modo].lineas[0].articulo.nombre == barata
            assert c.combinada[modo].lineas[0].articulo.nombre == barata
        assert c.por_tienda["dia"]["barata"].lineas[0].coste.revisar  # la página lo sigue marcando


def test_platano_de_canarias_a_70_pierde_contra_un_platano_limpio():
    opciones = [op_rev(1, "lidl", 1.0, True, "Plátano de Canarias"),
                op_rev(1, "lidl", 3.0, False, "Plátano")]
    c = construir_cestas([prod(1, "Plátano")], opciones)
    assert c.por_tienda["lidl"]["barata"].lineas[0].articulo.nombre == "Plátano"


# --- tiendas «con coche» (Mercadona) ---

def test_con_coche_tiene_cesta_propia_pero_no_entra_en_la_combinada():
    p = [prod(1), prod(2)]
    ops = [op(1, "dia", 2.0, 5), op(1, "mercadona", 0.5, 5),
           op(2, "dia", 3.0, 5), op(2, "mercadona", 1.0, 5)]
    c = construir_cestas(p, ops, tiendas_con_coche={"mercadona"})
    assert c.combinada["barata"].total == 5.0
    assert {o.tienda for o in c.combinada["barata"].lineas} == {"dia"}
    assert c.por_tienda["mercadona"]["barata"].total == 1.5
    assert c.con_coche == {"mercadona"}


def test_elegibles_con_coche():
    p = [prod(1)]
    ops = [op(1, "dia", 2.0, 5), op(1, "condis", 2.5, 5), op(1, "mercadona", 0.5, 5)]
    c = construir_cestas(p, ops, tiendas_con_coche={"mercadona"})
    assert c.elegibles() == [("combinada", "Dia + Condis"), ("dia", "Solo Dia"),
                             ("condis", "Solo Condis"),
                             ("mercadona", "Solo Mercadona (con coche)")]


def test_sin_con_coche_todo_igual():
    c = construir_cestas([prod(1)], [op(1, "dia", 2.0, 5), op(1, "mercadona", 0.5, 5)])
    assert c.con_coche == frozenset()
    assert c.combinada["barata"].total == 0.5
    assert [k for k, _ in c.elegibles()] == ["combinada", "dia", "mercadona"]


def test_etiquetas_con_coche_no_compiten_con_las_cercanas():
    p = [prod(1)]
    ops = [op(1, "dia", 2.0, 5), op(1, "condis", 2.5, 5), op(1, "mercadona", 0.5, 8)]
    c = construir_cestas(p, ops, tiendas_con_coche={"mercadona"})
    assert "la más barata" in c.etiquetas["dia:barata"]
    assert "la más barata" not in c.etiquetas["mercadona:barata"]
    assert "la más saludable" not in c.etiquetas["mercadona:saludable"]
    assert "valoración 8,0/10" in c.etiquetas["mercadona:barata"]


def test_con_coche_y_solo_ofertas_a_la_vez():
    p = [prod(1)]
    ops = [op(1, "dia", 2.0, 5), op(1, "lidl", 0.5, 5), op(1, "mercadona", 1.0, 5)]
    c = construir_cestas(p, ops, tiendas_solo_ofertas={"lidl"}, tiendas_con_coche={"mercadona"})
    assert set(c.por_tienda) == {"dia", "mercadona"} and len(c.ofertas_solo) == 1


def test_producto_en_casa_no_entra_en_ninguna_cesta():
    from dataclasses import replace
    from tests._informe_ejemplo import informe_ejemplo
    base = informe_ejemplo()
    productos = [replace(p, en_casa=(p.id == 1)) for p in base.productos]
    cestas = construir_cestas(productos, base.opciones, {"lidl"})
    for por_modo in list(cestas.por_tienda.values()) + [cestas.combinada]:
        for cesta in por_modo.values():
            assert all(o.producto_id != 1 for o in cesta.lineas)
            assert 1 not in cesta.faltan
    sin = construir_cestas(base.productos, base.opciones, {"lidl"})
    assert cestas.combinada["barata"].total < sin.combinada["barata"].total
