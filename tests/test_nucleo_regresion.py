"""Regresión de extremo a extremo del núcleo: artículos y lista guardados -> cestas.

Solo se importa `nucleo` (la config se lee aquí, en el test, y se pasa como datos). Los
totales esperados salen del prototipo (`comparador.*` con la config de disco) al extraer el núcleo.
"""

import csv
import json
from pathlib import Path

import yaml

from smart_shopping.domain.cestas import Opcion, construir_cestas
from smart_shopping.domain.costes import coste_semana, reglas_vida_desde_filas, vida_util_para
from smart_shopping.domain.emparejar import candidatos, construir_reglas
from smart_shopping.domain.lista import pesos_desde_filas
from smart_shopping.domain.modelo import Articulo, Cantidad, ProductoLista
from smart_shopping.domain.valorar import Valoracion

FIX = Path(__file__).parent / "fixtures" / "nucleo"
SIN_DATOS = Valoracion(None, "sin_datos", [])


def _csv(ruta: Path) -> list[dict]:
    with open(ruta, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(r for r in f if not r.lstrip().startswith("#")))


def _cestas():
    articulos = [Articulo(**{**d, "contenido": Cantidad(**d["contenido"]) if d["contenido"] else None})
                 for d in json.loads((FIX / "articulos.json").read_text(encoding="utf-8"))]
    productos = [ProductoLista(d["id"], d["producto"], Cantidad(*d["cantidad"]), d["seccion"],
                               None, True, "")
                 for d in json.loads((FIX / "lista.json").read_text(encoding="utf-8"))]
    config = FIX / "reglas"  # copia congelada de config/: el dominio no depende de config/ del repo
    reglas = construir_reglas(yaml.safe_load((config / "sinonimos.yaml").read_text(encoding="utf-8")))
    pesos = pesos_desde_filas(_csv(config / "pesos_medios.csv"))
    vida = reglas_vida_desde_filas(_csv(config / "vida_util.csv"))
    opciones = []
    for p in productos:
        for a, _, revisar in candidatos(reglas, p, articulos):
            semanas = vida_util_para(p.seccion, a.categoria, a.nombre, vida)
            opciones.append(Opcion(p.id, a.tienda, a, "normal",
                                   coste_semana(p.cantidad, a, semanas, pesos, p.unidad_lista),
                                   SIN_DATOS, revisar_emparejado=revisar))
    return construir_cestas(productos, opciones)


def test_totales_de_las_cestas_coinciden_con_el_prototipo():
    c = _cestas()
    assert {t: m["barata"].total for t, m in c.por_tienda.items()} == {
        "condis": 11.72, "dia": 10.97, "lidl": 8.28}
    assert {t: m["barata"].faltan for t, m in c.por_tienda.items()} == {
        "condis": [6, 7], "dia": [6, 7], "lidl": [4, 7]}
    assert c.combinada["barata"].total == 11.03
    assert c.combinada["barata"].faltan == [7]  # el aceite no está en el catálogo
    assert [(o.tienda, o.articulo.nombre, o.coste.envases, o.coste.importe)
            for o in c.combinada["barata"].lineas] == [
        ("lidl", "Tomate frito Lidl", 1, 1.69), ("lidl", "Leche entera Lidl", 3, 2.52),
        ("lidl", "Yogur natural Lidl", 2, 1.98), ("condis", "Huevos L Condis", 1, 2.75),
        ("lidl", "Arroz redondo Lidl", 1, 1.09), ("lidl", "Tomate pera", 1, 1.0)]


def test_oferta_multiunidad_se_aplica_en_el_nucleo():
    c = _cestas()
    yogur = [o for o in c.por_tienda["condis"]["barata"].lineas if o.producto_id == 3][0]
    assert yogur.articulo.texto_oferta == "2ª unidad 50%"
    # 8 uds necesarias, envase de 8: 2 envases (1,99 + 1,00 con la segunda al 50 %)
    assert (yogur.coste.envases, yogur.coste.importe) == (2, 2.99)
    assert yogur.coste.oferta_aplicada == "2ª unidad 50%"
