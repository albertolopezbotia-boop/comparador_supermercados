"""Comparación del total de la cesta con semanas anteriores y su minigráfica."""

from comparador.historico import comparar, frase, serie, sparkline

HOY = "2026-12-01"


def test_sin_historial_no_hay_comparacion():
    assert comparar(50.0, 10, HOY, []) is None


def test_solo_cuentan_totales_de_seis_o_mas_dias_antes():
    anteriores = [("2026-11-28", 70.0, 10), ("2026-11-25", 47.0, 10), ("2026-11-18", 60.0, 10)]
    c = comparar(50.0, 10, HOY, anteriores)  # 28-nov (3 días) se ignora; 25-nov son 6 días
    assert c.dif == 3.0 and frase(c) == "+3,00 € que la semana pasada"
    assert comparar(50.0, 10, HOY, [("2026-11-28", 70.0, 10)]) is None


def test_frase_sube_baja_e_igual():
    sube = comparar(53.2, 10, HOY, [("2026-11-24", 50.0, 10)])
    baja = comparar(48.9, 10, HOY, [("2026-11-24", 50.0, 10)])
    igual = comparar(50.0, 10, HOY, [("2026-11-24", 50.0, 10)])
    assert frase(sube) == "+3,20 € que la semana pasada"
    assert frase(baja) == "−1,10 € que la semana pasada"
    assert frase(igual) == "Igual que la semana pasada"


def test_frase_con_mas_semanas():
    c = comparar(50.0, 10, HOY, [("2026-11-10", 45.0, 10)])  # 21 días
    assert frase(c) == "+5,00 € que hace 3 semanas"


def test_frase_avisa_si_cambia_el_conjunto_de_productos():
    c = comparar(53.2, 12, HOY, [("2026-11-24", 50.0, 10)])
    assert frase(c) == "+3,20 € que la semana pasada (con 2 productos distintos)"
    c1 = comparar(53.2, 9, HOY, [("2026-11-24", 50.0, 10)])
    assert frase(c1).endswith("(con 1 producto distinto)")


def test_serie_cronologica_con_como_mucho_ocho_puntos():
    anteriores = [(f"2026-11-{d:02d}", float(d), 5) for d in (24, 17, 10, 3)] + \
                 [(f"2026-10-{d:02d}", float(d), 5) for d in (27, 20, 13, 6, 1)]
    assert serie(50.0, HOY, anteriores) == [13.0, 20.0, 27.0, 3.0, 10.0, 17.0, 24.0, 50.0]
    assert serie(50.0, HOY, anteriores[:2]) == [17.0, 24.0, 50.0]
    assert serie(50.0, HOY, []) == [50.0]


def test_serie_salta_los_totales_de_menos_de_seis_dias_entre_puntos():
    anteriores = [("2026-11-28", 70.0, 5), ("2026-11-25", 47.0, 5), ("2026-11-24", 99.0, 5),
                  ("2026-11-18", 60.0, 5)]
    assert serie(50.0, HOY, anteriores) == [60.0, 47.0, 50.0]


def test_sparkline_es_svg_con_tokens_y_sin_librerias():
    svg = sparkline([50.0, 52.0, 49.0, 53.2])
    assert svg.startswith("<svg") and "<polyline" in svg and "var(--" in svg
    assert "http" not in svg.replace("http://www.w3.org/2000/svg", "")
    assert "<circle" in svg  # punto del total de hoy


def test_sparkline_necesita_dos_puntos():
    assert sparkline([50.0]) == "" and sparkline([]) == ""


def test_sparkline_valores_iguales_no_divide_por_cero():
    assert "<polyline" in sparkline([50.0, 50.0, 50.0])
