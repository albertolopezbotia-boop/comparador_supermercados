"""Proceso completo con tiendas falsas que leen las fixtures guardadas (sin navegador ni red)."""

import json
from contextlib import contextmanager
from dataclasses import replace
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from comparador import proceso
from comparador.almacen import Almacen
from comparador.modelo import Articulo, Cantidad, Ficha
from comparador.tiendas import condis, dia, lidl
from comparador.tiendas.base import TiendaFallida

FIX = Path(__file__).parent / "fixtures"
AJUSTES = {"cp": "08830", "tiendas": ["dia", "lidl", "condis"], "pausa_min": 0,
           "pausa_max": 0, "cache_precios_horas": 12, "cache_salud_dias": 30,
           "espera_verificacion_s": 1}
FIXTURE_DE = {"Tomate": "tomate", "Tomate frito": "tomate_frito", "Hummus": "hummus",
              "Clara de huevo pasteurizada": "clara"}
LISTA = """producto,cantidad,unidad,seccion,alternativa_tm7,comprar,notas
Tomate,"1,5",kg,Verdura y fruta,,si,
Tomate frito,1,bote,Despensa,,si,
Hummus,2,tarrina,Despensa,,si,
Clara de huevo pasteurizada,1,brik,Huevos,,si,
Yogur natural,8,ud,Lácteos,,si,
Sal,,,Básicos,,no,
"""


def leer(ruta: str) -> str:
    return (FIX / ruta).read_text(encoding="utf-8")


class TiendaFixture:
    """Tienda falsa: busca y lee fichas con las funciones puras de la tienda real."""

    def __init__(self, nombre):
        self.nombre = nombre
        self.solo_ofertas = nombre == "lidl"
        self.busquedas: list[str] = []
        self.fichas: list[str] = []

    def preparar(self, contexto):
        pass

    def buscar(self, termino):
        self.busquedas.append(termino)
        clave = FIXTURE_DE.get(termino)
        if clave is None:
            return []
        fecha = datetime.now().isoformat()
        if self.nombre == "dia":
            return dia.extraer_articulos(leer(f"dia/busqueda_{clave}.html"), fecha)
        modulo = lidl if self.nombre == "lidl" else condis
        return modulo.extraer_articulos_json(
            json.loads(leer(f"{self.nombre}/api_busqueda_{clave}.json")), fecha)

    def ficha(self, articulo):
        self.fichas.append(articulo.nombre)
        nombre = articulo.nombre.lower()
        clave = "hummus" if "hummus" in nombre else "tomate_frito" if "frito" in nombre else None
        if clave is None or self.nombre == "lidl":
            raise RuntimeError("sin ficha guardada")
        modulo = dia if self.nombre == "dia" else condis
        return modulo.extraer_ficha(leer(f"{self.nombre}/ficha_{clave}.html"))

    def verificacion_resuelta(self):
        return True


class TiendaRota(TiendaFixture):
    def preparar(self, contexto):
        raise TiendaFallida("sin conexión")


def articulo_viejo(tienda: str) -> Articulo:
    return Articulo(
        tienda=tienda, id_tienda="h-1", nombre="Hummus clásico viejo 200 g", marca=None,
        formato="200 g", contenido=None, al_peso=False, precio=1.10,
        precio_unidad_base=None, en_oferta=False, texto_oferta=None, precio_socio=None,
        disponible=True, url="https://rota.es/h-1", categoria=None, ean=None,
        fecha="2026-11-20T10:00:00")


class OffFalso:
    def __init__(self):
        self.llamadas = []

    def __call__(self, ean, nombre, almacen):
        self.llamadas.append(nombre)
        if "clara" in nombre.lower():
            return "clara de huevo pasteurizada", "off:nombre"
        return None, None


@pytest.fixture
def entorno(tmp_path):
    lista = tmp_path / "lista.csv"
    lista.write_text(LISTA, encoding="utf-8")
    almacen = Almacen(tmp_path / "t.sqlite")
    almacen.guardar_busqueda("rota", "Hummus", [articulo_viejo("rota")],
                             ahora=datetime.now() - timedelta(days=10))
    tiendas = [TiendaFixture("dia"), TiendaFixture("lidl"), TiendaFixture("condis"),
               TiendaRota("rota")]
    off = OffFalso()
    informe = proceso.ejecutar(lista, tiendas, almacen, AJUSTES, False, buscar_off=off,
                               progreso=lambda texto: None)
    yield informe, tiendas, off, almacen
    almacen.cerrar()


def test_informe_basico(entorno):
    informe, tiendas, _, _ = entorno
    assert informe.fecha == date.today().isoformat()
    assert informe.tiendas == ["dia", "lidl", "condis", "rota"]
    assert informe.fallidas == {"rota": "sin conexión"}
    assert [p.producto for p in informe.productos] == [
        "Tomate", "Tomate frito", "Hummus", "Clara de huevo pasteurizada", "Yogur natural"]
    assert [p.producto for p in informe.basicos] == ["Sal"]


def test_terminos_incluyen_ingredientes_de_recetas_sin_duplicados(entorno):
    # «yogur natural» de la receta es el mismo término que el producto «Yogur natural»
    _, tiendas, _, _ = entorno
    assert tiendas[0].busquedas == ["Tomate", "Tomate frito", "Hummus",
                                    "Clara de huevo pasteurizada", "Yogur natural", "Yogur",
                                    "leche entera", "leche"]  # «Yogur» y «leche»: reintentos


def test_cestas_con_total_y_lidl_fuera(entorno):
    informe, *_ = entorno
    assert set(informe.cestas.por_tienda) == {"dia", "condis", "rota"}
    for tienda in ("dia", "condis"):
        for modo in ("barata", "saludable"):
            assert informe.cestas.por_tienda[tienda][modo].total > 0
    assert informe.cestas.combinada["barata"].total > 0
    assert any(o.tienda == "lidl" for o in informe.cestas.ofertas_solo)


def test_no_encontrados(entorno):
    informe, *_ = entorno
    nombres = {p.id: p.producto for p in informe.productos}
    assert [nombres[i] for i in informe.no_encontrados] == ["Yogur natural"]


def test_articulos_antiguos_de_la_tienda_que_falla(entorno):
    informe, *_ = entorno
    assert informe.articulos_antiguos == {("rota", "h-1")}
    assert any(o.tienda == "rota" for o in informe.opciones)


def test_fichas_solo_de_candidatos_y_no_de_frescos(entorno):
    informe, tiendas, _, _ = entorno
    dia_t = tiendas[0]
    candidatos_dia = {o.articulo.nombre for o in informe.opciones if o.tienda == "dia"}
    assert set(dia_t.fichas) <= candidatos_dia
    assert not any(n.lower().startswith("tomate pera") for n in dia_t.fichas)  # fresco
    assert len(dia_t.fichas) == len(set(dia_t.fichas))  # nunca dos veces el mismo
    tomates = [o for o in informe.opciones if o.producto_id == 1 and o.tienda == "dia"]
    assert tomates and all(o.valoracion.puntuacion == 10 for o in tomates)


def test_valoracion_con_ficha_y_avisos_de_fichas(entorno):
    informe, *_ = entorno
    hummus = [o for o in informe.opciones if o.producto_id == 3 and o.tienda == "dia"]
    assert hummus and all(o.valoracion.nivel != "sin_datos" for o in hummus)
    assert any("aroma" in m for o in hummus for m in o.valoracion.motivos)
    assert any("sin ficha guardada" in a for a in informe.avisos)


def test_ingredientes_de_open_food_facts_se_marcan(entorno):
    informe, _, off, _ = entorno
    claras = [o for o in informe.opciones if o.producto_id == 4]
    assert claras
    for o in claras:
        assert o.valoracion.puntuacion is not None
        assert "ingredientes según Open Food Facts" in o.valoracion.motivos
    assert any("clara" in n.lower() for n in off.llamadas)


def test_segunda_ejecucion_usa_la_cache_de_fichas(entorno, tmp_path):
    _, _, _, almacen = entorno
    tiendas = [TiendaFixture("dia"), TiendaFixture("condis")]
    proceso.ejecutar(tmp_path / "lista.csv", tiendas, almacen, AJUSTES, False,
                     buscar_off=OffFalso(), progreso=lambda texto: None)
    assert tiendas[0].busquedas == [] and tiendas[1].busquedas == []  # precios < 12 h
    assert all("hummus" not in n.lower() and "frito" not in n.lower()
               for t in tiendas for n in t.fichas)


def test_escribe_pagina_y_csv(entorno, tmp_path):
    informe, *_ = entorno
    html, csv = proceso.escribir_salidas(informe, tmp_path / "salidas")
    hoy = date.today().isoformat()
    assert html == tmp_path / "salidas" / f"comparador_{hoy}.html"
    assert csv == tmp_path / "salidas" / f"resultado_{hoy}.csv"
    texto = html.read_text(encoding="utf-8")
    assert "Hummus" in texto and "<html" in texto.lower()
    assert csv.read_text(encoding="utf-8-sig").startswith("producto;")


# --- main ---

@pytest.fixture
def main_falso(tmp_path, monkeypatch):
    lista = tmp_path / "lista.csv"
    lista.write_text(LISTA, encoding="utf-8")
    abiertas = []
    usadas = {}

    @contextmanager
    def navegador(dir_perfil):
        usadas["perfil"] = dir_perfil
        if usadas.get("fallo_al_abrir"):
            raise RuntimeError("Executable doesn't exist")
        yield None
        if usadas.get("fallo_al_cerrar"):
            raise RuntimeError("Target page, context or browser has been closed")

    def crear(nombres):
        usadas["tiendas"] = list(nombres)
        rotas = usadas.get("rotas", {"condis"})
        return [TiendaRota(n) if n in rotas else TiendaFixture(n) for n in nombres]

    monkeypatch.setattr(proceso, "abrir_navegador", navegador)
    monkeypatch.setattr(proceso, "crear_tiendas", crear)
    monkeypatch.setattr(proceso, "dir_datos", lambda: tmp_path / "datos")
    monkeypatch.setattr(proceso, "DIR_SALIDAS", tmp_path / "salidas")
    monkeypatch.setattr(proceso, "CUPONES_DEFECTO", tmp_path / "cupones.csv")
    monkeypatch.setattr(proceso, "buscar_ingredientes_off_detalle",
                        lambda ean, nombre, almacen, *a, **kw: (None, None))
    monkeypatch.setattr(proceso.webbrowser, "open", abiertas.append)
    monkeypatch.setattr(proceso, "cargar_ajustes", lambda: dict(AJUSTES))
    return lista, abiertas, usadas


def test_main_genera_y_abre_la_pagina(main_falso, tmp_path, capsys):
    lista, abiertas, usadas = main_falso
    assert proceso.main(["--lista", str(lista), "--tiendas", "dia,condis"]) == 0
    hoy = date.today().isoformat()
    html = tmp_path / "salidas" / f"comparador_{hoy}.html"
    assert html.exists() and (tmp_path / "salidas" / f"resultado_{hoy}.csv").exists()
    assert abiertas == [html.resolve().as_uri()]
    assert usadas["tiendas"] == ["dia", "condis"]
    assert usadas["perfil"] == tmp_path / "datos" / "perfil"
    assert (tmp_path / "datos" / "comparador.sqlite").exists()
    salida = capsys.readouterr().out
    assert "Tiempo total" in salida and "condis" in salida and "sin conexión" in salida


def test_main_llama_a_al_terminar_con_informe_y_pagina(main_falso):
    lista, _, _ = main_falso
    recibido = []
    codigo = proceso.main(["--lista", str(lista), "--tiendas", "dia", "--sin-abrir"],
                          al_terminar=lambda informe, html: recibido.append((informe, html)))
    assert codigo == 0
    assert recibido[0][0].fecha == date.today().isoformat() and recibido[0][1].exists()


def test_main_sin_abrir(main_falso):
    lista, abiertas, _ = main_falso
    assert proceso.main(["--lista", str(lista), "--tiendas", "dia", "--sin-abrir"]) == 0
    assert abiertas == []


def test_main_falla_si_no_funciona_ninguna_tienda(main_falso):
    lista, _, _ = main_falso
    assert proceso.main(["--lista", str(lista), "--tiendas", "condis", "--sin-abrir"]) == 1


def test_main_falla_si_no_puede_leer_la_lista(main_falso, tmp_path, capsys):
    assert proceso.main(["--lista", str(tmp_path / "no_existe.csv"), "--sin-abrir"]) == 1
    assert "lista" in capsys.readouterr().out.lower()


def test_main_rechaza_tiendas_desconocidas(main_falso, capsys):
    lista, _, _ = main_falso
    assert proceso.main(["--lista", str(lista), "--tiendas", "dia,carrefour"]) == 2
    assert "carrefour" in capsys.readouterr().out


class TiendaYogur(TiendaFixture):
    def buscar(self, termino):
        self.busquedas.append(termino)
        def art(id_, nombre, precio, contenido):
            return Articulo(
                tienda=self.nombre, id_tienda=id_, nombre=nombre, marca=None, formato="",
                contenido=contenido, al_peso=False, precio=precio, precio_unidad_base=None,
                en_oferta=False, texto_oferta=None, precio_socio=None, disponible=True,
                url="https://x.es/" + id_, categoria=None, ean=None,
                fecha=datetime.now().isoformat())
        if termino == "leche entera":
            return [art("l", "Leche entera 1 l", 1.0, Cantidad(1000, "ml"))]
        if termino.lower() == "yogur natural":
            return [art("y", "Yogur natural 4 x 125 g", 1.2, Cantidad(4, "ud"))]
        return []

    def ficha(self, articulo):
        return Ficha("leche", None, self.nombre)


def test_casera_con_termino_de_receta_en_otra_capitalizacion(tmp_path):
    lista = tmp_path / "lista.csv"
    lista.write_text("producto,cantidad,unidad,seccion,alternativa_tm7,comprar,notas\n"
                     "Yogur natural,8,ud,Lácteos,,si,\n", encoding="utf-8")
    almacen = Almacen(tmp_path / "t.sqlite")
    tienda = TiendaYogur("dia")
    informe = proceso.ejecutar(lista, [tienda], almacen, AJUSTES, False,
                               buscar_off=OffFalso(), progreso=None)
    almacen.cerrar()
    assert tienda.busquedas == ["Yogur natural", "leche entera"]
    tipos = {o.tipo for o in informe.opciones}
    assert tipos == {"normal", "casera"}


def test_main_falla_si_el_navegador_no_arranca(main_falso, capsys):
    lista, _, usadas = main_falso
    usadas["fallo_al_abrir"] = True
    assert proceso.main(["--lista", str(lista), "--tiendas", "dia", "--sin-abrir"]) == 1
    salida = capsys.readouterr().out
    assert "No se pudo abrir el navegador" in salida and "Traceback" not in salida


def test_main_falla_sin_ajustes(main_falso, monkeypatch, capsys):
    lista, _, _ = main_falso

    def sin_ajustes():
        raise FileNotFoundError("config/ajustes.toml")

    monkeypatch.setattr(proceso, "cargar_ajustes", sin_ajustes)
    assert proceso.main(["--lista", str(lista), "--sin-abrir"]) == 1
    assert "ajustes" in capsys.readouterr().out


def test_main_error_al_cerrar_el_navegador_no_impide_la_pagina(main_falso, tmp_path, capsys):
    lista, _, usadas = main_falso
    usadas["fallo_al_cerrar"] = True
    assert proceso.main(["--lista", str(lista), "--tiendas", "dia", "--sin-abrir"]) == 0
    assert (tmp_path / "salidas" / f"comparador_{date.today().isoformat()}.html").exists()
    assert "cerrar el navegador" in capsys.readouterr().out


def test_main_solo_lidl_no_cuenta_como_exito(main_falso, tmp_path, capsys):
    lista, _, usadas = main_falso
    usadas["rotas"] = {"dia", "condis"}
    assert proceso.main(["--lista", str(lista), "--sin-abrir"]) == 1
    assert (tmp_path / "salidas" / f"comparador_{date.today().isoformat()}.html").exists()
    assert "ninguna tienda con cesta" in capsys.readouterr().out.lower()


def test_main_imprime_estadisticas(main_falso, capsys):
    lista, _, _ = main_falso
    proceso.main(["--lista", str(lista), "--tiendas", "dia", "--sin-abrir"])
    salida = capsys.readouterr().out
    assert "Búsquedas:" in salida and "Fichas:" in salida and "Open Food Facts" in salida
    assert "primera ejecución" in salida.lower()


# --- límites de fichas, Lidl y revisar ---

def articulo_sintetico(tienda, id_, nombre, precio, ean=None):
    return Articulo(
        tienda=tienda, id_tienda=id_, nombre=nombre, marca=None, formato="200 g",
        contenido=Cantidad(200, "g"), al_peso=False, precio=precio, precio_unidad_base=None,
        en_oferta=False, texto_oferta=None, precio_socio=None, disponible=True,
        url="https://x.es/" + id_, categoria=None, ean=ean, fecha=datetime.now().isoformat())


class TiendaSintetica(TiendaFixture):
    def __init__(self, nombre, articulos):
        super().__init__(nombre)
        self.articulos = articulos

    def buscar(self, termino):
        self.busquedas.append(termino)
        return list(self.articulos.get(termino, []))

    def ficha(self, articulo):
        self.fichas.append(articulo.id_tienda)
        return Ficha("garbanzo, sal", None, self.nombre)


def ejecutar_hummus(tmp_path, tiendas, ajustes=AJUSTES, off=None):
    lista = tmp_path / "lista.csv"
    lista.parent.mkdir(parents=True, exist_ok=True)
    lista.write_text("producto,cantidad,unidad,seccion,alternativa_tm7,comprar,notas\n"
                     "Hummus,1,tarrina,Despensa,,si,\n", encoding="utf-8")
    almacen = Almacen(tmp_path / "t.sqlite")
    estadisticas = proceso.Estadisticas()
    informe = proceso.ejecutar(lista, tiendas, almacen, ajustes, False,
                               buscar_off=off or OffFalso(), progreso=None,
                               estadisticas=estadisticas)
    almacen.cerrar()
    return informe, estadisticas


def test_fichas_solo_de_los_mejores_candidatos(tmp_path):
    arts = [articulo_sintetico("dia", f"h{i}", f"Hummus clásico {i}", 1 + i) for i in range(5)]
    dia_t = TiendaSintetica("dia", {"Hummus": arts})
    informe, est = ejecutar_hummus(tmp_path, [dia_t], {**AJUSTES, "fichas_por_producto": 2})
    assert dia_t.fichas == ["h0", "h1"]
    opciones = [o for o in informe.opciones if o.tienda == "dia"]
    assert len(opciones) == 5
    assert [o.valoracion.nivel != "sin_datos" for o in opciones] == [True, True, False, False, False]
    assert (est.fichas_red, est.busquedas_red) == (2, 1)


def test_lidl_solo_ficha_del_mas_barato_y_sin_ficha_si_tiene_ean(tmp_path):
    caro = articulo_sintetico("lidl", "l1", "Hummus clásico", 2.5)
    barato = articulo_sintetico("lidl", "l2", "Hummus clásico grande", 1.5)
    lidl_t = TiendaSintetica("lidl", {"Hummus": [caro, barato]})
    lidl_t.solo_ofertas = True
    ejecutar_hummus(tmp_path / "a", [lidl_t])
    assert lidl_t.fichas == ["l2"]

    con_ean = articulo_sintetico("lidl", "l3", "Hummus clásico", 1.0, ean="8410000000001")
    lidl_t = TiendaSintetica("lidl", {"Hummus": [caro, con_ean]})
    lidl_t.solo_ofertas = True
    llamadas = []

    def off(ean, nombre, almacen):
        llamadas.append(ean)
        return "garbanzo, aceite de girasol", "off:ean"

    _, est = ejecutar_hummus(tmp_path / "b", [lidl_t], off=off)
    assert lidl_t.fichas == []
    assert llamadas == ["8410000000001"]
    assert est.llamadas_off == 1


def test_revisar_en_todos_los_candidatos_que_lo_necesitan(entorno):
    informe, *_ = entorno
    hummus_dia = [o for o in informe.opciones
                  if o.producto_id == 3 and o.tienda == "dia" and o.tipo == "normal"]
    assert len(hummus_dia) == 2  # ambos con puntuación 70 (< umbral_revisar)
    assert [o.coste.revisar for o in hummus_dia] == [True, True]


def test_terminos_de_busqueda_sin_espacio_antes_del_porcentaje():
    from comparador.proceso import _sin_repetir
    assert _sin_repetir(["Queso fresco batido 0 %"]) == {
        "Queso fresco batido 0 %": "Queso fresco batido 0%"}


# --- alertas de precio (dos ejecuciones con reloj inyectado) ---

class TiendaPrecioCambiante(TiendaFixture):
    def __init__(self, nombre, reloj, precios):
        super().__init__(nombre)
        self.reloj, self.precios = reloj, precios

    def buscar(self, termino):
        if termino != "Hummus":
            return []
        a = articulo_sintetico(self.nombre, "h1", "Hummus clásico", self.precios[0])
        return [replace(a, fecha=self.reloj[0].isoformat())]

    def ficha(self, articulo):
        return Ficha("garbanzo, sal", None, self.nombre)


def test_bajada_entre_dos_ejecuciones_llega_a_informe_pagina_y_csv(tmp_path, capsys):
    lista = tmp_path / "lista.csv"
    lista.write_text("producto,cantidad,unidad,seccion,alternativa_tm7,comprar,notas\n"
                     "Hummus,1,tarrina,Despensa,,si,\n", encoding="utf-8")
    almacen = Almacen(tmp_path / "t.sqlite")
    reloj, precios = [datetime(2026, 11, 20, 10, 0)], [2.00]
    tienda = TiendaPrecioCambiante("dia", reloj, precios)

    def correr():
        return proceso.ejecutar(lista, [tienda], almacen, AJUSTES, True, buscar_off=OffFalso(),
                                progreso=None, ahora=reloj[0])
    primero = correr()
    assert primero.alertas == {} and primero.fecha == "2026-11-20"
    reloj[0], precios[0] = datetime(2026, 11, 27, 10, 0), 1.50
    segundo = correr()
    almacen.cerrar()
    alerta, = segundo.alertas[("dia", "h1")]
    assert (alerta.tipo, alerta.precio_anterior, alerta.variacion_pct) == ("bajada", 2.0, -25.0)

    html, csv = proceso.escribir_salidas(segundo, tmp_path / "salidas")
    texto = html.read_text(encoding="utf-8")
    assert "Bajó de precio" in texto and "1 bajada esta semana" in texto
    cuerpo = csv.read_text(encoding="utf-8-sig").splitlines()
    assert cuerpo[0].endswith(";precio_anterior;variacion_pct;cupon;descuento_cupon")
    assert cuerpo[1].endswith(";2,00;-25,00;;")

    lineas = proceso._resumen(segundo, [tienda], html, csv, proceso.Estadisticas(), 1.0)
    assert any("Bajadas" in ln for ln in lineas)
    assert any("Hummus clásico" in ln and "-25" in ln and "2,00" in ln for ln in lineas)


def test_resumen_sin_alertas_no_imprime_bajadas(tmp_path):
    from tests._informe_ejemplo import informe_ejemplo
    lineas = proceso._resumen(informe_ejemplo(), [], tmp_path / "a", tmp_path / "b",
                              proceso.Estadisticas(), 1.0)
    assert not any("Bajadas" in ln for ln in lineas)


def test_resumen_solo_bajadas_de_habituales_ordenadas_por_ahorro(tmp_path):
    from comparador.alertas import Alerta
    from tests._informe_ejemplo import informe_ejemplo
    inf = informe_ejemplo()
    # Arroz (dia, 1 envase), Hummus (condis, 2 envases), Lidl y la casera no cuentan
    inf.alertas = {(o.tienda, o.articulo.id_tienda): [
        Alerta(o.tienda, o.articulo.id_tienda, "bajada", 1.0, 2.0, -50.0, False)]
        for o in inf.opciones if o.articulo.id_tienda in
        ("Arroz integral", "Hummus Condis", "Hummus Lidl", "Leche + yogur")}
    lineas = proceso._resumen(inf, [], tmp_path / "a", tmp_path / "b",
                              proceso.Estadisticas(), 1.0)
    detalle = [ln for ln in lineas if ln.startswith("  · ")]
    assert len(detalle) == 2
    assert "Hummus Condis" in detalle[0] and "Arroz integral" in detalle[1]
    assert any("tus habituales" in ln for ln in lineas)


# --- «con coche» (Mercadona) ---

class TiendaMercadona(TiendaFixture):
    con_coche = True

    def buscar(self, termino):
        self.busquedas.append(termino)
        if termino not in FIXTURE_DE:
            return []
        from comparador.tiendas import mercadona
        datos = json.loads(leer(f"mercadona/api_busqueda_{FIXTURE_DE[termino]}.json"))
        return mercadona.extraer_articulos_json(datos, datetime.now().isoformat())

    def ficha(self, articulo):
        raise RuntimeError("sin ficha")


def test_ejecutar_mercadona_con_cesta_propia_y_fuera_de_la_combinada(tmp_path):
    lista = tmp_path / "lista.csv"
    lista.write_text(LISTA, encoding="utf-8")
    almacen = Almacen(tmp_path / "t.sqlite")
    tiendas = [TiendaFixture("dia"), TiendaFixture("condis"), TiendaMercadona("mercadona")]
    informe = proceso.ejecutar(lista, tiendas, almacen, AJUSTES, False,
                               buscar_off=lambda *a: (None, None), progreso=lambda t: None)
    cestas = informe.cestas
    assert "mercadona" in cestas.por_tienda and cestas.con_coche == {"mercadona"}
    assert ("mercadona", "Solo Mercadona (con coche)") in cestas.elegibles()
    for modo in ("barata", "saludable"):
        assert all(o.tienda != "mercadona" for o in cestas.combinada[modo].lineas)
    assert any(o.tienda == "mercadona" for o in informe.opciones)
    almacen.cerrar()


def test_main_sin_con_coche_no_crea_mercadona(main_falso, monkeypatch):
    lista, _, usadas = main_falso
    ajustes = {**AJUSTES, "con_coche": ["mercadona"], "incluir_con_coche": False}
    monkeypatch.setattr(proceso, "cargar_ajustes", lambda: dict(ajustes))
    proceso.main(["--lista", str(lista), "--tiendas", "dia", "--sin-abrir"])
    assert usadas["tiendas"] == ["dia"]


def test_main_flag_con_coche_anade_las_tiendas_configuradas(main_falso, monkeypatch):
    lista, _, usadas = main_falso
    monkeypatch.setattr(proceso, "cargar_ajustes",
                        lambda: {**AJUSTES, "con_coche": ["mercadona"], "incluir_con_coche": False})
    proceso.main(["--lista", str(lista), "--tiendas", "dia", "--con-coche", "--sin-abrir"])
    assert usadas["tiendas"] == ["dia", "mercadona"]


def test_main_incluir_con_coche_en_ajustes(main_falso, monkeypatch):
    lista, _, usadas = main_falso
    monkeypatch.setattr(proceso, "cargar_ajustes",
                        lambda: {**AJUSTES, "con_coche": ["mercadona"], "incluir_con_coche": True})
    proceso.main(["--lista", str(lista), "--sin-abrir"])
    assert usadas["tiendas"] == ["dia", "lidl", "condis", "mercadona"]


def test_main_con_coche_sin_duplicar_si_ya_esta(main_falso, monkeypatch):
    lista, _, usadas = main_falso
    monkeypatch.setattr(proceso, "cargar_ajustes",
                        lambda: {**AJUSTES, "con_coche": ["mercadona"], "incluir_con_coche": False})
    proceso.main(["--lista", str(lista), "--tiendas", "dia,mercadona", "--con-coche",
                  "--sin-abrir"])
    assert usadas["tiendas"] == ["dia", "mercadona"]



def test_main_mensaje_final_nombra_las_tiendas_con_cesta(main_falso, capsys):
    lista, _, _ = main_falso
    assert proceso.main(["--lista", str(lista), "--tiendas", "condis,lidl", "--sin-abrir"]) == 1
    salida = capsys.readouterr().out
    assert "con cesta (Condis)" in salida and "Dia o Condis" not in salida


# --- Despensa: «ya tengo en casa» ---------------------------------------------------------

def _ejecutar_con_en_casa(tmp_path, en_casa):
    lista = tmp_path / "lista.csv"
    lista.write_text(LISTA, encoding="utf-8")
    almacen = Almacen(tmp_path / "t.sqlite")
    informe = proceso.ejecutar(lista, [TiendaFixture("dia"), TiendaFixture("condis")], almacen,
                               AJUSTES, False, buscar_off=OffFalso(), progreso=None,
                               en_casa=en_casa)
    almacen.cerrar()
    return informe


def test_en_casa_se_busca_y_se_muestra_pero_no_entra_en_la_cesta(tmp_path):
    informe = _ejecutar_con_en_casa(tmp_path, ["tomate FRITO"])
    frito = next(p for p in informe.productos if p.producto == "Tomate frito")
    assert frito.en_casa is True
    assert any(o.producto_id == frito.id for o in informe.opciones)  # precios conocidos
    for por_modo in list(informe.cestas.por_tienda.values()) + [informe.cestas.combinada]:
        for cesta in por_modo.values():
            assert all(o.producto_id != frito.id for o in cesta.lineas)
    assert not any("Tomate frito" in a for a in informe.avisos)


def test_en_casa_desconocido_avisa(tmp_path):
    informe = _ejecutar_con_en_casa(tmp_path, ["Caviar"])
    assert any("Caviar" in a and "--en-casa" in a for a in informe.avisos)


def test_main_opcion_en_casa_separa_por_comas(main_falso):
    lista, _, _ = main_falso
    recibido = []
    codigo = proceso.main(
        ["--lista", str(lista), "--tiendas", "dia", "--sin-abrir",
         "--en-casa", "Tomate frito, Hummus,Nada"],
        al_terminar=lambda informe, html: recibido.append(informe))
    assert codigo == 0
    marcados = {p.producto for p in recibido[0].productos if p.en_casa}
    assert marcados == {"Tomate frito", "Hummus"}
    assert any("Nada" in a for a in recibido[0].avisos)


# --- Totales de cesta por semana ----------------------------------------------------------

AHORA = datetime(2026, 12, 1, 9, 0)


def _ejecutar_en(tmp_path, ahora, en_casa=None, tiendas=None, habitual=True):
    lista = tmp_path / "lista.csv"
    lista.write_text(LISTA, encoding="utf-8")
    almacen = Almacen(tmp_path / "t.sqlite")
    tiendas = tiendas or [TiendaFixture("dia"), TiendaFixture("condis")]
    informe = proceso.ejecutar(lista, tiendas, almacen, AJUSTES, False, buscar_off=OffFalso(),
                               progreso=None, ahora=ahora, en_casa=en_casa,
                               conjunto_habitual=habitual)
    return informe, almacen


def _filas(almacen, clave, modo, antes="2026-12-02"):
    return almacen.totales_anteriores(clave, modo, antes)


def test_ejecutar_no_guarda_nada_hasta_que_las_salidas_estan_escritas(tmp_path):
    informe, almacen = _ejecutar_en(tmp_path, AHORA)
    assert _filas(almacen, "combinada", "saludable") == []
    proceso.guardar_totales(informe, almacen)
    almacen.cerrar()


def test_se_guarda_el_total_de_cada_cesta_elegible_y_se_reemplaza_el_del_mismo_dia(tmp_path):
    informe, almacen = _ejecutar_en(tmp_path, AHORA)
    proceso.guardar_totales(informe, almacen)
    almacen.cerrar()
    informe2, almacen = _ejecutar_en(tmp_path, AHORA.replace(hour=18))
    proceso.guardar_totales(informe2, almacen)
    for clave, _ in informe2.cestas.elegibles():
        origen = (informe2.cestas.combinada if clave == "combinada"
                  else informe2.cestas.por_tienda[clave])
        for modo in ("saludable", "barata"):
            ids = ",".join(str(i) for i in sorted(o.producto_id for o in origen[modo].lineas))
            assert _filas(almacen, clave, modo) == [
                ("2026-12-01", origen[modo].total, ids, True)]
    almacen.cerrar()


def test_el_informe_trae_el_historial_anterior_sin_el_dia_de_hoy(tmp_path):
    almacen = Almacen(tmp_path / "t.sqlite")
    almacen.guardar_total_cesta("2026-11-24", "combinada", "saludable", 40.0, "1,2,3")
    almacen.guardar_total_cesta("2026-12-01", "combinada", "saludable", 1.0, "1")  # de hoy
    almacen.cerrar()
    informe, almacen = _ejecutar_en(tmp_path, AHORA)
    almacen.cerrar()
    assert informe.historial_cestas["combinada:saludable"] == [("2026-11-24", 40.0, "1,2,3", True)]
    assert informe.historial_cestas["dia:barata"] == []
    assert informe.cestas_fiables["combinada:saludable"] is True
    assert informe.comparacion("combinada:saludable").dias == 7


def test_una_tienda_caida_hace_la_ejecucion_no_fiable_y_se_guarda_sin_pisar(tmp_path):
    informe, almacen = _ejecutar_en(tmp_path, AHORA)
    proceso.guardar_totales(informe, almacen)  # ejecución buena del día
    buena = _filas(almacen, "combinada", "saludable")
    almacen.cerrar()
    caida = [TiendaFixture("dia"), TiendaFixture("condis"), TiendaRota("rota")]
    informe2, almacen = _ejecutar_en(tmp_path, AHORA.replace(hour=18), tiendas=caida)
    assert informe2.fallidas and not any(informe2.cestas_fiables.values())
    proceso.guardar_totales(informe2, almacen)
    assert _filas(almacen, "combinada", "saludable") == buena  # no pisa la fiable
    # otro día: se guarda marcada como no fiable y no sirve de referencia
    informe3, almacen = _ejecutar_en(tmp_path, datetime(2026, 12, 8, 9, 0), tiendas=caida)
    proceso.guardar_totales(informe3, almacen)
    fila = _filas(almacen, "combinada", "saludable", "2026-12-09")[0]
    assert fila[0] == "2026-12-08" and fila[3] is False
    assert informe3.comparacion("combinada:saludable").disponible is False
    almacen.cerrar()


def test_otro_conjunto_de_tiendas_no_es_fiable(tmp_path):
    informe, almacen = _ejecutar_en(tmp_path, AHORA, habitual=False)
    almacen.cerrar()
    assert informe.cestas_fiables and not any(informe.cestas_fiables.values())


def test_total_guardado_no_incluye_lo_que_ya_hay_en_casa(tmp_path):
    informe, almacen = _ejecutar_en(tmp_path, AHORA, en_casa=["Hummus"])
    proceso.guardar_totales(informe, almacen)
    (fecha, total, ids, fiable), = _filas(almacen, "combinada", "barata")
    almacen.cerrar()
    assert fiable is True and "3" not in ids.split(",")
    assert total == informe.cestas.combinada["barata"].total


def test_main_guarda_los_totales_tras_escribir_las_salidas(main_falso, tmp_path):
    lista, _, usadas = main_falso
    usadas["rotas"] = set()
    assert proceso.main(["--lista", str(lista), "--sin-abrir"]) == 0
    almacen = Almacen(tmp_path / "datos" / "comparador.sqlite")
    filas = almacen.totales_anteriores("combinada", "saludable", (date.today() + timedelta(days=1)).isoformat())
    almacen.cerrar()
    assert len(filas) == 1 and filas[0][3] is True


def test_main_con_tiendas_a_mano_guarda_como_no_fiable(main_falso, tmp_path):
    lista, _, usadas = main_falso
    usadas["rotas"] = set()
    assert proceso.main(["--lista", str(lista), "--tiendas", "dia,condis", "--sin-abrir"]) == 0
    almacen = Almacen(tmp_path / "datos" / "comparador.sqlite")
    filas = almacen.totales_anteriores("combinada", "saludable", (date.today() + timedelta(days=1)).isoformat())
    almacen.cerrar()
    assert len(filas) == 1 and filas[0][3] is False


def test_main_no_guarda_totales_si_fallan_las_salidas(main_falso, tmp_path, monkeypatch):
    lista, _, usadas = main_falso
    usadas["rotas"] = set()

    def falla(*a, **k):
        raise OSError("disco lleno")
    monkeypatch.setattr(proceso, "escribir_salidas", falla)
    with pytest.raises(OSError):
        proceso.main(["--lista", str(lista), "--sin-abrir"])
    almacen = Almacen(tmp_path / "datos" / "comparador.sqlite")
    assert almacen.totales_anteriores("combinada", "saludable", (date.today() + timedelta(days=1)).isoformat()) == []
    almacen.cerrar()


def test_valor_raro_de_en_casa_llega_a_los_avisos_del_informe(tmp_path):
    lista = tmp_path / "lista.csv"
    lista.write_text("producto,cantidad,unidad,seccion,en_casa\nHummus,2,tarrina,Despensa,tal vez\n",
                     encoding="utf-8")
    almacen = Almacen(tmp_path / "t.sqlite")
    informe = proceso.ejecutar(lista, [TiendaFixture("dia")], almacen, AJUSTES, False,
                               buscar_off=OffFalso(), progreso=None)
    almacen.cerrar()
    assert any("en_casa" in a and "tal vez" in a for a in informe.avisos)
