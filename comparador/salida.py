"""resultado.csv: una fila por producto × tienda × opción (Excel en español)."""

import csv
from pathlib import Path

from comparador.formatos import precio_base
from comparador.web.generar import Informe, url_segura

COLUMNAS = ["producto", "tienda", "opción", "artículo", "marca", "formato", "envases",
            "coste_semana", "precio_unidad_base", "sobra", "en_oferta", "valoración",
            "motivos", "revisar", "fecha", "url", "precio_anterior", "variacion_pct", "cupon",
            "descuento_cupon"]


def _dec(x: float | None) -> str:
    return "" if x is None else f"{x:.2f}".replace(".", ",")


def _base(a) -> float | None:
    b = precio_base(a)
    return None if b is None else b[0]


def _num(x: float) -> str:
    return (str(int(x)) if x == int(x) else f"{x:.2f}").replace(".", ",")


def _texto(valor: str) -> str:
    """Evita que Excel interprete texto como fórmula (=, +, -, @, tab, CR)."""
    return "'" + valor if valor.startswith(("=", "+", "-", "@", chr(9), chr(13))) else valor


def _alerta_csv(informe: Informe, o) -> tuple[str, str]:
    """(precio_anterior, variacion_pct) de la alerta principal del artículo, o vacíos."""
    lista = informe.alertas.get((o.tienda, o.articulo.id_tienda), [])
    for tipo in ("bajada", "minimo", "subida"):
        a = next((x for x in lista if x.tipo == tipo), None)
        if a:
            return _dec(a.precio_anterior), _dec(a.variacion_pct)
    return "", ""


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
                _texto(nombres.get(o.producto_id, "")), o.tienda, o.tipo, _texto(a.nombre),
                _texto(a.marca or ""), _texto(a.formato), c.envases, _dec(c.importe), _dec(_base(a)), sobra,
                "sí" if a.en_oferta else "no", _num(o.valoracion.puntuacion)
                if o.valoracion.puntuacion is not None else "",
                _texto(" | ".join(o.valoracion.motivos)), "sí" if c.revisar else "no", a.fecha, url_segura(a.url) or "",
                *_alerta_csv(informe, o), _texto(c.cupon or ""),
                _dec(c.descuento_cupon) if c.cupon else ""])
    return ruta
