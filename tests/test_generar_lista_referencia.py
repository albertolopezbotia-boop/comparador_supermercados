"""Lógica propia de scripts/generar_lista_referencia.py, con artículos inventados (sin navegador)."""

import csv
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import generar_lista_referencia as g  # noqa: E402
from smart_shopping.domain.modelo import Articulo, Cantidad, ProductoLista  # noqa: E402


def _art(tienda, id_, nombre, precio, disponible=True):
    return Articulo(tienda, id_, nombre, None, "1 kg", Cantidad(1000, "g"), False, precio, precio,
                    True, "2x1", None, disponible, "", None, None, "2026-12-02T10:00:00")


P = ProductoLista(1, "Tomate", Cantidad(2500, "g"), "Verdura y fruta", None, True, "", "kg")


def _filas(articulos, fallidas=None):
    return g.filas_referencia(
        [P], ["dia", "lidl", "condis"], articulos, {}, None,
        lambda c, a, v, pe, u: SimpleNamespace(envases=3, importe=7.5, revisar=False),
        lambda p, arts, maximo=None: [(a, 100.0, False) for a in arts][:1],
        lambda *a: 1.0, fallidas=fallidas)


def test_fila_por_producto_y_tienda_con_cobertura(tmp_path):
    filas = _filas({("dia", "Tomate"): [_art("dia", "9", "Tomate pera", 2.5)],
                    ("lidl", "Tomate"): [_art("lidl", "8", "Agotado", 1.0, disponible=False)]},
                   fallidas={"condis": "verificación"})
    assert [(f["tienda"], f["encontrado"]) for f in filas] == [
        ("dia", "si"), ("lidl", "no"), ("condis", "no")]
    d = filas[0]
    assert (d["articulo"], d["precio_envase"], d["unidad_precio"], d["coste_linea"],
            d["en_oferta"], d["fecha_precio"], d["cantidad"]) == (
        "Tomate pera", "2.50", "€/kg", "7.50", "si", "2026-12-02", "2500")
    assert filas[2]["revisar"] == "tienda fallida"
    ruta = tmp_path / "r.csv"
    g.escribir(filas, ruta)
    with open(ruta, newline="", encoding="utf-8") as f:
        assert list(csv.DictReader(f))[0]["id_tienda"] == "9"
