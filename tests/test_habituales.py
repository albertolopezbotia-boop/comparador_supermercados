"""Bajadas de precio de los productos habituales: ranking, texto del aviso y exclusiones."""

from dataclasses import replace

from comparador import semanal
from comparador.alertas import Alerta, frase_bajadas, resumen_habituales
from tests._informe_ejemplo import informe_ejemplo


def _baja(tienda, id_tienda, precio, anterior):
    pct = round((precio - anterior) / anterior * 100, 2)
    return Alerta(tienda, id_tienda, "bajada", precio, anterior, pct, False)


def _informe(*alertas):
    informe = informe_ejemplo()
    informe.alertas = {(a.tienda, a.id_tienda): [a] for a in alertas}
    return informe


def test_ranking_por_euros_ahorrados_y_luego_por_porcentaje():
    informe = _informe(
        _baja("dia", "Arroz integral", 1.89, 2.10),      # 0,21 EUR x 1 envase, -10 %
        _baja("dia", "Hummus clásico", 2.90, 3.20),      # 0,30 x 2 envases = 0,60
        _baja("condis", "Hummus Condis", 3.78, 4.20))    # 0,42 x 2, pero el mismo producto
    bajadas = resumen_habituales(informe)
    assert [b.producto for b in bajadas] == ["Hummus", "Arroz integral"]
    assert bajadas[0].tienda == "condis" and round(bajadas[0].ahorro, 2) == 0.84
    assert round(bajadas[1].ahorro, 2) == 0.21


def test_un_producto_solo_aparece_con_su_mejor_bajada():
    informe = _informe(_baja("dia", "Hummus clásico", 2.90, 3.20),
                       _baja("condis", "Hummus Condis", 3.78, 4.20))
    bajadas = resumen_habituales(informe)
    assert len(bajadas) == 1 and bajadas[0].tienda == "condis"
    assert round(bajadas[0].ahorro, 2) == 0.84


def test_empate_de_euros_decide_el_porcentaje():
    informe = _informe(_baja("dia", "Hummus clásico", 2.50, 2.75),   # 0,25 x 2 = 0,50 -> -9,1 %
                       _baja("dia", "Arroz integral", 1.89, 2.39))   # 0,50 -> -20,9 %
    esperado = ["Arroz integral", "Hummus"]
    assert [b.producto for b in resumen_habituales(informe)] == esperado
    informe.opciones.reverse()  # el orden de entrada no decide
    assert [b.producto for b in resumen_habituales(informe)] == esperado


def test_frase_con_un_nombre_larguisimo_corta_en_palabra_y_conserva_el_resto():
    informe = _informe(_baja("dia", "Arroz integral", 1.0, 2.0),
                       _baja("dia", "Hummus clásico", 2.0, 3.0))
    a, b = resumen_habituales(informe)
    largo = replace(a, producto="Producto con un nombre larguísimo que no cabe jamás " * 4)
    frase = frase_bajadas([largo, b], maximo_caracteres=60)
    assert len(frase) <= 60 and frase.endswith(" y 1 más")
    assert "…" in frase and not frase.split("…")[0].endswith(" ")
    assert "larguís…" not in frase and "larg…" not in frase  # no corta a media palabra


def test_sin_bajadas_lista_vacia_y_las_subidas_no_cuentan():
    informe = _informe(Alerta("dia", "Hummus clásico", "subida", 3.3, 2.9, 13.8, False),
                       Alerta("dia", "Arroz integral", "minimo", 1.89, 2.0, -5.5, False))
    assert resumen_habituales(informe) == []


def test_excluye_lidl_solo_ofertas():
    informe = _informe(_baja("lidl", "Hummus Lidl", 1.0, 3.0))
    assert resumen_habituales(informe) == []


def test_excluye_en_casa_y_no_comprar():
    informe = _informe(_baja("dia", "Hummus clásico", 2.90, 3.20),
                       _baja("dia", "Arroz integral", 1.89, 2.39))
    informe.productos[1] = replace(informe.productos[1], en_casa=True)
    assert [b.producto for b in resumen_habituales(informe)] == ["Arroz integral"]
    informe.productos[0] = replace(informe.productos[0], comprar=False)
    assert resumen_habituales(informe) == []


def test_excluye_con_coche_salvo_que_se_incluya():
    informe = _informe(_baja("condis", "Hummus Condis", 3.0, 4.0))
    informe.cestas.con_coche = frozenset({"condis"})
    assert resumen_habituales(informe) == []
    assert [b.tienda for b in resumen_habituales(informe, incluir_con_coche=True)] == ["condis"]


def test_excluye_alternativas_y_articulos_fuera_de_la_lista():
    informe = _informe(_baja("dia", "Leche + yogur", 0.5, 1.5),
                       _baja("dia", "Desconocido", 0.5, 1.5))
    assert resumen_habituales(informe) == []


def test_maximo():
    informe = _informe(_baja("dia", "Arroz integral", 1.0, 2.0),
                       _baja("dia", "Hummus clásico", 2.0, 3.0))
    assert len(resumen_habituales(informe, maximo=1)) == 1


def test_frase_nombre_porcentaje_y_tienda():
    informe = _informe(_baja("dia", "Arroz integral", 1.89, 2.15))
    assert frase_bajadas(resumen_habituales(informe)) == "Bajadas: Arroz integral −12 % (Dia)"


def test_frase_trunca_y_cuenta_los_restantes():
    informe = _informe(_baja("dia", "Arroz integral", 1.0, 2.0),
                       _baja("dia", "Hummus clásico", 2.0, 3.0))
    bajadas = resumen_habituales(informe)
    largas = [replace(b, producto="Producto con un nombre larguísimo " * 2) for b in bajadas]
    frase = frase_bajadas(largas + bajadas, maximo_caracteres=120)
    assert len(frase) <= 120 and frase.endswith(" más")
    assert frase_bajadas([], 120) == ""
    cuatro = frase_bajadas(bajadas * 3, maximo_caracteres=500)  # 6 bajadas, solo 3 nombradas
    assert cuatro.endswith("y 3 más")


def test_aviso_lleva_la_linea_de_bajadas():
    informe = _informe(_baja("dia", "Hummus clásico", 2.90, 3.30))
    titulo, texto = semanal.mensaje_aviso(informe)
    lineas = texto.split("\n")
    assert len(lineas) == 2 and lineas[0].startswith("Cesta combinada")
    assert lineas[1] == "Bajadas: Hummus −12 % (Dia)"


def test_aviso_sin_bajadas_omite_la_linea():
    texto = semanal.mensaje_aviso(_informe())[1]
    assert "\n" not in texto and "Bajadas" not in texto


def test_aviso_con_codigo_distinto_de_cero_no_lleva_bajadas():
    informe = _informe(_baja("dia", "Hummus clásico", 2.90, 3.30))
    assert "Bajadas" not in semanal.mensaje_aviso(informe, 1)[1]
