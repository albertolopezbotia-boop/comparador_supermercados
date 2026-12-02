from datetime import datetime

from comparador import proceso
from comparador.almacen import Almacen
from comparador.cupones import CABECERA
from tests.test_proceso import (  # noqa: F401
    AJUSTES, TiendaSintetica, articulo_sintetico, main_falso,
)

AHORA = datetime(2026, 12, 2, 10, 0)


def ejecutar(tmp_path, filas, tiendas=None):
    lista = tmp_path / "lista.csv"
    lista.write_text("producto,cantidad,unidad,seccion,alternativa_tm7,comprar,notas\n"
                     "Hummus,1,tarrina,Despensa,,si,\n", encoding="utf-8")
    ruta = tmp_path / "cupones.csv"
    ruta.write_text("\n".join([CABECERA, *filas]) + "\n", encoding="utf-8")
    tiendas = tiendas or [
        TiendaSintetica("dia", {"Hummus": [articulo_sintetico("dia", "h1", "Hummus clásico Hacendado", 3.0)]}),
        TiendaSintetica("lidl", {"Hummus": [articulo_sintetico("lidl", "l1", "Hummus Lidl", 2.0)]}),
    ]
    almacen = Almacen(tmp_path / "t.sqlite")
    try:
        return proceso.ejecutar(lista, tiendas, almacen, AJUSTES, False, progreso=None,
                                buscar_off=lambda e, n, a: (None, None), ahora=AHORA,
                                cupones=ruta)
    finally:
        almacen.cerrar()


def opcion(informe, tienda):
    return next(o for o in informe.opciones if o.tienda == tienda and o.tipo == "normal")


def test_sin_fichero_de_cupones_no_cambia_nada(tmp_path):
    lista = tmp_path / "lista.csv"
    lista.write_text("producto,cantidad,unidad,seccion,alternativa_tm7,comprar,notas\n"
                     "Hummus,1,tarrina,Despensa,,si,\n", encoding="utf-8")
    almacen = Almacen(tmp_path / "t.sqlite")
    informe = proceso.ejecutar(lista, [TiendaSintetica("dia", {"Hummus": [
        articulo_sintetico("dia", "h1", "Hummus clásico", 3.0)]})], almacen, AJUSTES, False,
        progreso=None, buscar_off=lambda e, n, a: (None, None))
    almacen.cerrar()
    assert informe.cupones == [] and opcion(informe, "dia").coste.importe == 3.0


def test_cupon_vigente_se_aplica_y_se_registra(tmp_path):
    informe = ejecutar(tmp_path, ["dia,hummus,hacendado,porcentaje,50,,01/12/2026,31/12/2026,si,"])
    o = opcion(informe, "dia")
    assert o.coste.importe == 1.5 and o.coste.cupon and o.cupon.linea == 2
    estado = informe.cupones[0]
    assert estado.aplicado and estado.motivo is None
    assert estado.articulos == ["Hummus clásico Hacendado (−1,50 €)"]
    assert opcion(informe, "lidl").coste.cupon is None
    assert informe.cestas.por_tienda["dia"]["barata"].total == 1.5


def test_cupon_en_lidl_baja_su_importe_y_no_entra_en_cestas(tmp_path):
    informe = ejecutar(tmp_path, ["lidl,Hummus,,porcentaje,20,,,,si,Lidl Plus"])
    assert opcion(informe, "lidl").coste.importe == 1.6
    assert "lidl" not in informe.cestas.por_tienda
    assert informe.cestas.ofertas_solo[0].coste.cupon


def test_caducado_y_futuro_no_se_aplican_y_dicen_por_que(tmp_path):
    informe = ejecutar(tmp_path, ["dia,Hummus,,porcentaje,50,,,01/12/2026,no,",
                                  "dia,Hummus,,porcentaje,50,,03/12/2026,,no,"])
    assert opcion(informe, "dia").coste.importe == 3.0
    a, b = informe.cupones
    assert not a.aplicado and "caducó el 01/12/2026" in a.motivo
    assert not b.aplicado and "vale desde el 03/12/2026" in b.motivo


def test_sin_casar_producto_o_articulo(tmp_path):
    informe = ejecutar(tmp_path, ["dia,Caviar,,porcentaje,50,,,,no,",
                                  "dia,Hummus,Alprosa,porcentaje,50,,,,no,",
                                  "condis,Hummus,,porcentaje,50,,,,no,"])
    a, b, c = informe.cupones
    assert "«Caviar» no está en lista.csv" in a.motivo
    assert "ningún artículo de Dia" in b.motivo
    assert "Condis no se ha consultado" in c.motivo
    assert opcion(informe, "dia").coste.importe == 3.0


def test_condicion_no_cumplida(tmp_path):
    informe = ejecutar(tmp_path, ["dia,Hummus,,euros_unidad,1,3,,,no,"])
    estado = informe.cupones[0]
    assert not estado.aplicado and "mínimo 3 unidades" in estado.motivo
    assert opcion(informe, "dia").coste.importe == 3.0


def test_se_elige_el_cupon_que_mas_ahorra(tmp_path):
    informe = ejecutar(tmp_path, ["dia,Hummus,,porcentaje,10,,,,no,", "dia,Hummus,,porcentaje,40,,,,no,"])
    assert opcion(informe, "dia").coste.importe == 1.8
    a, b = informe.cupones
    assert not a.aplicado and "otro cupón" in a.motivo and b.aplicado


def test_vale_de_cesta(tmp_path):
    informe = ejecutar(tmp_path, ["dia,,,importe_fijo,1,2,,,no,",
                                  "dia,,,importe_fijo,3,30,,,no,vale grande",
                                  "lidl,,,importe_fijo,5,,,,no,"])
    assert informe.cestas.por_tienda["dia"]["barata"].total == 2.0
    chico, grande, lidl = informe.cupones
    assert chico.aplicado
    assert not grande.aplicado and "mínimo de 30,00 €" in grande.motivo and "3,00 €" in grande.motivo
    assert not lidl.aplicado and lidl.info and "Lidl no tiene cesta" in lidl.motivo


def test_filas_malas_van_a_los_avisos(tmp_path):
    informe = ejecutar(tmp_path, ["zara,Hummus,,porcentaje,50,,,,no,"])
    assert informe.cupones == []
    assert any("línea 2" in a and "tienda" in a for a in informe.avisos)


def test_main_crea_cupones_csv_desde_el_ejemplo_la_primera_vez(main_falso, tmp_path):
    lista, _, _ = main_falso
    assert proceso.main(["--lista", str(lista), "--tiendas", "dia", "--sin-abrir"]) == 0
    from comparador.cupones import EJEMPLO
    assert (tmp_path / "cupones.csv").read_text(encoding="utf-8") == EJEMPLO.read_text(encoding="utf-8")


def test_main_con_cupones_propio_lo_usa_y_no_crea_el_de_siempre(main_falso, tmp_path):
    lista, _, _ = main_falso
    otro = tmp_path / "otros.csv"
    otro.write_text(CABECERA + "\ndia,Tomate,,porcentaje,50,,,,no,\n", encoding="utf-8")
    recibido = []
    codigo = proceso.main(["--lista", str(lista), "--tiendas", "dia", "--sin-abrir",
                           "--cupones", str(otro)],
                          al_terminar=lambda informe, html: recibido.append(informe))
    assert codigo == 0 and not (tmp_path / "cupones.csv").exists()
    assert [e.cupon.producto for e in recibido[0].cupones] == ["Tomate"]


def test_dos_vales_iguales_solo_se_aplica_el_que_entra(tmp_path):
    informe = ejecutar(tmp_path, ["dia,,,importe_fijo,3,,,,no,", "dia,,,importe_fijo,3,,,,no,"])
    primero, segundo = informe.cupones
    assert primero.aplicado and not segundo.aplicado
    assert informe.cestas.por_tienda["dia"]["barata"].total == 0.0


def test_cupon_en_un_articulo_que_ninguna_cesta_usa_no_se_marca_aplicado(tmp_path):
    tiendas = [TiendaSintetica("dia", {"Hummus": [
        articulo_sintetico("dia", "h1", "Hummus clásico Hacendado", 3.0),
        articulo_sintetico("dia", "h2", "Hummus Hacendado ecológico", 4.0)]})]
    informe = ejecutar(tmp_path, ["dia,hummus,ecológico,porcentaje,10,,,,no,"], tiendas)
    estado = informe.cupones[0]
    assert not estado.aplicado and estado.articulos == []
    assert "ninguna cesta" in estado.motivo


def test_cupon_en_el_articulo_de_la_cesta_lista_el_articulo(tmp_path):
    tiendas = [TiendaSintetica("dia", {"Hummus": [
        articulo_sintetico("dia", "h1", "Hummus clásico Hacendado", 3.0),
        articulo_sintetico("dia", "h2", "Hummus Hacendado ecológico", 4.0)]})]
    informe = ejecutar(tmp_path, ["dia,hummus,clásico,porcentaje,10,,,,no,"], tiendas)
    assert informe.cupones[0].aplicado
    assert informe.cupones[0].articulos == ["Hummus clásico Hacendado (−0,30 €)"]


def test_ruta_de_cupones_inexistente_avisa(tmp_path):
    lista = tmp_path / "lista.csv"
    lista.write_text("producto,cantidad,unidad,seccion,alternativa_tm7,comprar,notas\n"
                     "Hummus,1,tarrina,Despensa,,si,\n", encoding="utf-8")
    almacen = Almacen(tmp_path / "t.sqlite")
    informe = proceso.ejecutar(lista, [TiendaSintetica("dia", {"Hummus": [
        articulo_sintetico("dia", "h1", "Hummus clásico", 3.0)]})], almacen, AJUSTES, False,
        progreso=None, buscar_off=lambda e, n, a: (None, None), cupones=tmp_path / "no_existe.csv")
    almacen.cerrar()
    assert any("no_existe.csv" in a and "no existe" in a for a in informe.avisos)


def test_cupon_con_compra_de_mas_lo_cuenta_en_el_articulo(tmp_path):
    informe = ejecutar(tmp_path, ["dia,hummus,hacendado,nxm,2x1,,,,no,"])
    texto = informe.cupones[0].articulos[0]
    assert "compras 2" in texto and "+0,00 € hoy" in texto and "ahorras 3,00 € a medio plazo" in texto
