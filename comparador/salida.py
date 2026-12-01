"""resultado.csv: una fila por producto × tienda × opción (Excel en español)."""

import csv
from pathlib import Path

from comparador.web.generar import Informe

COLUMNAS = ["producto", "tienda", "opción", "artículo", "marca", "formato", "envases",
            "coste_semana", "precio_unidad_base", "sobra", "en_oferta", "valoración",
            "motivos", "revisar", "fecha", "url"]


def _dec(x: float | None) -> str:
    return "" if x is None else f"{x:.2f}".replace(".", ",")


def _num(x: float) -> str:
    return (str(int(x)) if x == int(x) else f"{x:.2f}").replace(".", ",")


def escribir_csv(informe: Informe, ruta: Path) -> Path:
    nombres = {p.id: p.producto for p in informe.productos + informe.basicos}
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(COLUMNAS)
        for o in informe.opciones:
            a, c = o.articulo, o.coste
            sobra = f"{_num(c.sobra.valor)} {c.sobra.unidad}" if c.sobra else ""
            w.writerow([
                nombres.get(o.producto_id, ""), o.tienda, o.tipo, a.nombre, a.marca or "",
                a.formato, c.envases, _dec(c.importe), _dec(a.precio_unidad_base), sobra,
                "sí" if a.en_oferta else "no", _num(o.valoracion.puntuacion)
                if o.valoracion.puntuacion is not None else "",
                " | ".join(o.valoracion.motivos), "sí" if c.revisar else "no", a.fecha, a.url])
    return ruta
