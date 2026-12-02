"""Comparación del total de la cesta con semanas anteriores y su minigráfica."""

from comparador.historico import comparar, frase, ids_texto, serie, sparkline

HOY = "2026-12-01"
IDS = "1,2,3"


def fila(fecha, total, ids=IDS, fiable=True):
    return (fecha, total, ids, fiable)


def test_ids_texto_ordena_y_no_repite():
    assert ids_texto([7, 1, 3, 3]) == "1,3,7"


def test_sin_historial_no_hay_comparacion():
    assert comparar(50.0, IDS, HOY, []) is None


def test_solo_cuentan_totales_de_seis_o_mas_dias_antes():
    anteriores = [fila("2026-11-28", 70.0), fila("2026-11-25", 47.0), fila("2026-11-18", 60.0)]
    c = comparar(50.0, IDS, HOY, anteriores)  # 28-nov (3 días) se ignora; 25-nov son 6 días
    assert c.dif == 3.0 and frase(c) == "+3,00 € que la semana pasada"
    assert comparar(50.0, IDS, HOY, [fila("2026-11-28", 70.0)]) is None


def test_frase_sube_baja_e_igual():
    ref = [fila("2026-11-24", 50.0)]
    assert frase(comparar(53.2, IDS, HOY, ref)) == "+3,20 € que la semana pasada"
    assert frase(comparar(48.9, IDS, HOY, ref)) == "−1,10 € que la semana pasada"
    assert frase(comparar(50.0, IDS, HOY, ref)) == "Igual que la semana pasada"


def test_frase_con_mas_semanas():
    assert frase(comparar(50.0, IDS, HOY, [fila("2026-11-10", 45.0)])) == "+5,00 € que hace 3 semanas"


def test_frase_avisa_del_cambio_de_productos_por_diferencia_de_conjunto():
    c = comparar(53.2, "1,2,3,4,5", HOY, [fila("2026-11-24", 50.0)])
    assert frase(c) == "+3,20 € que la semana pasada (con 2 productos distintos)"
    c1 = comparar(53.2, "1,2", HOY, [fila("2026-11-24", 50.0)])
    assert frase(c1).endswith("(con 1 producto distinto)")


def test_un_cambio_con_el_mismo_numero_de_productos_tambien_se_avisa():
    c = comparar(53.2, "1,2,4", HOY, [fila("2026-11-24", 50.0, "1,2,3")])
    assert frase(c).endswith("(con 2 productos distintos)")  # sale el 3, entra el 4


def test_las_filas_no_fiables_se_ignoran():
    anteriores = [fila("2026-11-24", 10.0, fiable=False), fila("2026-11-17", 45.0)]
    c = comparar(50.0, IDS, HOY, anteriores)
    assert c.dif == 5.0 and frase(c) == "+5,00 € que hace 2 semanas"
    assert comparar(50.0, IDS, HOY, [fila("2026-11-24", 10.0, fiable=False)]) is None


def test_si_hoy_no_es_fiable_no_se_da_cifra():
    c = comparar(30.0, IDS, HOY, [fila("2026-11-24", 50.0)], fiable=False)
    assert frase(c) == "(comparación no disponible: hoy faltan tiendas)"
    assert comparar(30.0, IDS, HOY, [], fiable=False) is None


def test_serie_cronologica_con_como_mucho_ocho_puntos():
    anteriores = [fila(f"2026-11-{d:02d}", float(d)) for d in (24, 17, 10, 3)] + \
                 [fila(f"2026-10-{d:02d}", float(d)) for d in (27, 20, 13, 6, 1)]
    assert serie(50.0, HOY, anteriores) == [13.0, 20.0, 27.0, 3.0, 10.0, 17.0, 24.0, 50.0]
    assert serie(50.0, HOY, anteriores[:2]) == [17.0, 24.0, 50.0]
    assert serie(50.0, HOY, []) == [50.0]


def test_serie_con_catorce_filas_diarias_deja_un_punto_por_semana():
    anteriores = [fila(f"2026-11-{d:02d}", float(d)) for d in range(30, 16, -1)]  # 30..17
    assert serie(50.0, HOY, anteriores) == [24.0, 50.0] or \
        serie(50.0, HOY, anteriores) == [17.0, 24.0, 50.0]
    # 25 de nov (6 días) es el primero; el siguiente, 19 (6 días antes)
    assert serie(50.0, HOY, anteriores) == [19.0, 25.0, 50.0]
    c = comparar(50.0, IDS, HOY, anteriores)
    assert c.dif == 25.0 and c.dias == 6


def test_serie_salta_los_totales_de_menos_de_seis_dias_entre_puntos():
    anteriores = [fila("2026-11-28", 70.0), fila("2026-11-25", 47.0), fila("2026-11-24", 99.0),
                  fila("2026-11-18", 60.0)]
    assert serie(50.0, HOY, anteriores) == [60.0, 47.0, 50.0]


def test_serie_ignora_las_no_fiables():
    anteriores = [fila("2026-11-24", 1.0, fiable=False), fila("2026-11-17", 45.0)]
    assert serie(50.0, HOY, anteriores) == [45.0, 50.0]


def test_sparkline_es_svg_con_tokens_y_sin_librerias():
    svg = sparkline([50.0, 52.0, 49.0, 53.2])
    assert svg.startswith("<svg") and "<polyline" in svg and "var(--" in svg
    assert "http" not in svg.replace("http://www.w3.org/2000/svg", "")
    assert "<circle" in svg  # punto del total de hoy


def test_sparkline_etiqueta_accesible_con_primer_y_ultimo_valor():
    svg = sparkline([50.0, 52.0, 53.2])
    assert 'aria-label="Total de las últimas semanas: de 50,00 € a 53,20 €"' in svg


def test_sparkline_necesita_dos_puntos():
    assert sparkline([50.0]) == "" and sparkline([]) == ""


def test_sparkline_valores_iguales_no_divide_por_cero():
    assert "<polyline" in sparkline([50.0, 50.0, 50.0])
