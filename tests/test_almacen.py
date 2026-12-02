from datetime import datetime, timedelta

import pytest

from comparador.almacen import Almacen
from comparador.modelo import Articulo, Cantidad, Ficha

T0 = datetime(2026, 12, 1, 10, 0, 0)


def _articulo(id_tienda="1", fecha=None, precio=1.5, **kw):
    base = dict(
        tienda="dia", id_tienda=id_tienda, nombre="Tomate frito", marca="Dia",
        formato="400 g", contenido=Cantidad(400.0, "g"), al_peso=False,
        precio=precio, precio_unidad_base=3.75, en_oferta=True,
        texto_oferta="2x1", precio_socio=1.2, disponible=True,
        url="https://x/1", categoria="Conservas", ean="123",
        fecha=(fecha or T0).isoformat(),
    )
    base.update(kw)
    return Articulo(**base)


@pytest.fixture
def almacen(tmp_path):
    a = Almacen(tmp_path / "datos.sqlite")
    yield a
    a.cerrar()


def test_busqueda_reciente_dentro_de_12h(almacen):
    arts = [
        _articulo("2"),
        _articulo("1", contenido=None, marca=None, al_peso=True, ean=None,
                  precio_unidad_base=None, precio_socio=None, texto_oferta=None,
                  categoria=None, en_oferta=False, disponible=False),
    ]
    almacen.guardar_busqueda("dia", "tomate", arts, ahora=T0)
    res = almacen.busqueda_reciente("dia", "tomate", 12, ahora=T0 + timedelta(hours=11))
    assert res == arts


def test_busqueda_caducada_devuelve_none(almacen):
    almacen.guardar_busqueda("dia", "tomate", [_articulo()], ahora=T0)
    assert almacen.busqueda_reciente("dia", "tomate", 12, ahora=T0 + timedelta(hours=13)) is None
    assert almacen.busqueda_reciente("lidl", "tomate", 12, ahora=T0) is None


def test_precio_caducado_marcado(almacen):
    arts = [_articulo()]
    almacen.guardar_busqueda("dia", "tomate", arts, ahora=T0)
    res = almacen.ultima_busqueda("dia", "tomate")
    assert res == (arts, T0.isoformat())
    assert almacen.ultima_busqueda("dia", "otro") is None


def test_ultima_busqueda_devuelve_la_mas_nueva(almacen):
    a1 = [_articulo(precio=1.0)]
    a2 = [_articulo(precio=2.0)]
    almacen.guardar_busqueda("dia", "t", a1, ahora=T0)
    almacen.guardar_busqueda("dia", "t", a2, ahora=T0 + timedelta(days=1))
    assert almacen.ultima_busqueda("dia", "t")[0] == a2


def test_historico_conserva_precios(almacen):
    d2 = T0 + timedelta(days=1)
    almacen.guardar_busqueda("dia", "t", [_articulo(precio=1.0)], ahora=T0)
    almacen.guardar_busqueda("dia", "t", [_articulo(precio=1.1, fecha=d2)], ahora=d2)
    n = almacen._con.execute("SELECT COUNT(*) FROM precios").fetchone()[0]
    assert n == 2
    assert almacen._con.execute("SELECT COUNT(*) FROM articulos").fetchone()[0] == 1


def test_ficha_valida_y_caducada(almacen):
    f = Ficha("agua, sal", "123", "tienda")
    almacen.guardar_ficha("dia", "1", f, "Tomate", "400 g", ahora=T0)
    assert almacen.ficha_reciente("dia", "1", 30, "Tomate", "400 g", ahora=T0 + timedelta(days=29)) == f
    assert almacen.ficha_reciente("dia", "1", 30, "Tomate", "400 g", ahora=T0 + timedelta(days=31)) is None
    assert almacen.ficha_reciente("dia", "2", 30, "Tomate", "400 g", ahora=T0) is None


def test_ficha_invalida_si_cambia_formato(almacen):
    f = Ficha(None, None, "tienda")
    almacen.guardar_ficha("dia", "1", f, "Tomate", "400 g", ahora=T0)
    assert almacen.ficha_reciente("dia", "1", 30, "Tomate", "800 g", ahora=T0) is None
    assert almacen.ficha_reciente("dia", "1", 30, "Tomate frito", "400 g", ahora=T0) is None
    assert almacen.ficha_reciente("dia", "1", 30, "Tomate", "400 g", ahora=T0) == f


def test_off(almacen):
    assert almacen.off_reciente("k", 30, ahora=T0) == (False, None)
    almacen.guardar_off("k", "agua", ahora=T0)
    almacen.guardar_off("n", None, ahora=T0)
    assert almacen.off_reciente("k", 30, ahora=T0 + timedelta(days=1)) == (True, "agua")
    assert almacen.off_reciente("n", 30, ahora=T0) == (True, None)
    assert almacen.off_reciente("k", 30, ahora=T0 + timedelta(days=31)) == (False, None)


def test_persiste_entre_instancias(tmp_path):
    ruta = tmp_path / "d.sqlite"
    a = Almacen(ruta)
    a.guardar_busqueda("dia", "t", [_articulo()], ahora=T0)
    a.cerrar()
    b = Almacen(ruta)
    assert b.ultima_busqueda("dia", "t")[0] == [_articulo()]
    b.cerrar()


def test_precio_efectivo_igual_al_lineal_en_fase_1(almacen):
    almacen.guardar_busqueda("dia", "t", [_articulo(precio=2.35)], ahora=T0)
    fila = almacen._con.execute(
        "SELECT precio_lineal, precio_efectivo, descuento_directo, valor_vale FROM precios"
    ).fetchone()
    assert fila[0] == 2.35
    assert fila[1] == fila[0]
    assert fila[2] is None and fila[3] is None


def test_migracion_anade_la_columna_agotada_a_una_base_antigua(tmp_path):
    import sqlite3
    ruta = tmp_path / "vieja.sqlite"
    con = sqlite3.connect(ruta)
    con.execute("CREATE TABLE busquedas (id INTEGER PRIMARY KEY AUTOINCREMENT, tienda TEXT NOT NULL, "
                "termino TEXT NOT NULL, fecha TEXT NOT NULL)")
    con.execute("INSERT INTO busquedas (tienda, termino, fecha) VALUES ('dia', 'leche', ?)",
                (T0.isoformat(),))
    con.commit()
    con.close()
    a = Almacen(ruta)
    try:
        # fila antigua: vacía y no agotada -> solo 1 h
        assert a.busqueda_reciente("dia", "leche", 12, ahora=T0 + timedelta(minutes=30)) == []
        assert a.busqueda_reciente("dia", "leche", 12, ahora=T0 + timedelta(hours=2)) is None
        a.guardar_busqueda("dia", "arroz", [], ahora=T0, agotada=True)
        assert a.busqueda_reciente("dia", "arroz", 12, ahora=T0 + timedelta(hours=5)) == []
    finally:
        a.cerrar()


def test_historial_precio_ascendente_y_con_ventana(almacen):
    ahora = T0

    def art(dias, precio, socio, oferta):
        return _articulo("h1", ahora - timedelta(days=dias), precio,
                         precio_socio=socio, en_oferta=oferta)
    for dias, precio, socio, oferta in [(3, 1.5, 0.5, True), (70, 3.0, None, False),
                                        (10, 2.0, None, False)]:
        almacen.guardar_busqueda("dia", f"t{dias}", [art(dias, precio, socio, oferta)])
    almacen.guardar_busqueda("dia", "otro", [_articulo("h2", precio=9.9)])
    res = almacen.historial_precio("dia", "h1", ahora - timedelta(weeks=8), ahora)
    assert res == [(ahora - timedelta(days=10), 2.0, False),
                   (ahora - timedelta(days=3), 1.5, True)]
    assert almacen.historial_precio("lidl", "h1", ahora - timedelta(weeks=8), ahora) == []


def test_historial_precio_no_mezcla_el_mismo_id_de_dos_tiendas(almacen):
    ahora = T0
    almacen.guardar_busqueda("dia", "t", [_articulo("777", ahora - timedelta(days=5), 1.5, tienda="dia")])
    almacen.guardar_busqueda("condis", "t", [_articulo("777", ahora - timedelta(days=4), 9.0, tienda="condis")])
    desde = ahora - timedelta(weeks=8)
    assert almacen.historial_precio("dia", "777", desde, ahora) == [
        (ahora - timedelta(days=5), 1.5, True)]
    assert almacen.historial_precio("condis", "777", desde, ahora) == [
        (ahora - timedelta(days=4), 9.0, True)]


# --- totales de cesta por semana ---

def test_totales_cesta_se_guardan_y_se_leen_del_mas_reciente_al_mas_antiguo(almacen):
    for fecha, total, ids in [("2026-11-10", 50.0, "1,2"), ("2026-11-17", 52.5, "1,2"),
                              ("2026-11-24", 49.0, "1,2,3")]:
        almacen.guardar_total_cesta(fecha, "combinada", "saludable", total, ids)
    almacen.guardar_total_cesta("2026-11-24", "dia", "saludable", 99.0, "5")
    almacen.guardar_total_cesta("2026-11-24", "combinada", "barata", 98.0, "5")
    res = almacen.totales_anteriores("combinada", "saludable", "2026-12-01")
    assert res == [("2026-11-24", 49.0, "1,2,3", True), ("2026-11-17", 52.5, "1,2", True),
                   ("2026-11-10", 50.0, "1,2", True)]


def test_totales_anteriores_excluye_el_dia_dado_y_solo_mira_ocho_semanas(almacen):
    almacen.guardar_total_cesta("2026-09-01", "dia", "barata", 1.0, "1")  # hace 13 semanas
    for d in range(1, 15):  # 14 filas diarias: el límite no es por filas
        almacen.guardar_total_cesta(f"2026-11-{d:02d}", "dia", "barata", float(d), "1")
    res = almacen.totales_anteriores("dia", "barata", "2026-11-15")
    assert [f for f, *_ in res][:2] == ["2026-11-14", "2026-11-13"]
    assert len(res) == 14 and res[-1][0] == "2026-11-01"
    assert almacen.totales_anteriores("dia", "barata", "2026-11-14")[0][0] == "2026-11-13"


def test_total_de_cesta_del_mismo_dia_se_reemplaza(almacen):
    almacen.guardar_total_cesta("2026-12-01", "dia", "barata", 40.0, "1,2")
    almacen.guardar_total_cesta("2026-12-01", "dia", "barata", 38.5, "1,2,3")
    assert almacen.totales_anteriores("dia", "barata", "2026-12-02") == [
        ("2026-12-01", 38.5, "1,2,3", True)]


def test_una_ejecucion_no_fiable_no_pisa_una_fiable_del_mismo_dia(almacen):
    almacen.guardar_total_cesta("2026-12-01", "dia", "barata", 40.0, "1,2")
    almacen.guardar_total_cesta("2026-12-01", "dia", "barata", 10.0, "1", fiable=False)
    assert almacen.totales_anteriores("dia", "barata", "2026-12-02") == [
        ("2026-12-01", 40.0, "1,2", True)]
    almacen.guardar_total_cesta("2026-12-08", "dia", "barata", 10.0, "1", fiable=False)
    almacen.guardar_total_cesta("2026-12-08", "dia", "barata", 41.0, "1,2")  # la fiable sí pisa
    assert almacen.totales_anteriores("dia", "barata", "2026-12-09")[0] == (
        "2026-12-08", 41.0, "1,2", True)


def test_las_filas_no_fiables_se_guardan_y_se_marcan(almacen):
    almacen.guardar_total_cesta("2026-11-24", "dia", "barata", 10.0, "1", fiable=False)
    assert almacen.totales_anteriores("dia", "barata", "2026-12-01") == [
        ("2026-11-24", 10.0, "1", False)]


def test_sin_historial_no_devuelve_nada(almacen):
    assert almacen.totales_anteriores("dia", "barata", "2026-12-01") == []


def test_base_creada_con_el_esquema_anterior_se_amplia(tmp_path):
    import sqlite3
    ruta = tmp_path / "vieja.sqlite"
    con = sqlite3.connect(ruta)
    con.execute("CREATE TABLE totales_cesta (fecha TEXT NOT NULL, clave_cesta TEXT NOT NULL, "
                "modo TEXT NOT NULL, total REAL NOT NULL, productos_incluidos INTEGER NOT NULL, "
                "PRIMARY KEY (fecha, clave_cesta, modo))")
    con.execute("INSERT INTO totales_cesta VALUES ('2026-11-24','dia','barata',9.0,3)")
    con.commit()
    con.close()
    a = Almacen(ruta)
    assert a.totales_anteriores("dia", "barata", "2026-12-01") == [("2026-11-24", 9.0, "", True)]
    a.guardar_total_cesta("2026-12-01", "dia", "barata", 8.0, "1,2")
    a.cerrar()
