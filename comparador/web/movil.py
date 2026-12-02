"""Lista para llevar en el móvil: un HTML autocontenido, de una pantalla, solo lectura."""

import unicodedata
from datetime import date
from pathlib import Path

from comparador.web.generar import (
    DIAS, Informe, _clave_elegida, _cestas_vista, _en_casa_en_cesta, _entorno, json_para_html,
)

# Orden del paseo por la tienda; el resto de secciones va después, por nombre.
ORDEN_SECCIONES = ("verdura y fruta", "carne pescado y huevos", "lacteos", "despensa")


def _norm(texto: str) -> str:
    sin = unicodedata.normalize("NFD", texto or "")
    return "".join(c for c in sin if not unicodedata.combining(c)).lower().replace(",", "").strip()


def _clave_seccion(nombre: str) -> tuple[int, str]:
    n = _norm(nombre)
    return (ORDEN_SECCIONES.index(n), "") if n in ORDEN_SECCIONES else (len(ORDEN_SECCIONES), n)


def _secciones(lineas: list[dict], secciones: dict[int, str]) -> list[dict]:
    """Líneas de una tienda agrupadas por sección, en el orden del paseo por la tienda."""
    grupos: dict[str, list[dict]] = {}
    for ln in lineas:
        grupos.setdefault(secciones.get(ln["pid"]) or "Otros", []).append(ln)
    return [{"nombre": n, "lineas": ls} for n, ls in sorted(grupos.items(), key=lambda g: _clave_seccion(g[0]))]


def generar_lista_movil(informe: Informe, ruta: Path,
                        cesta_lista: tuple[str, str] = ("combinada", "saludable")) -> Path:
    """Escribe la lista para el móvil en `ruta`. Se genera de las cestas calculadas (sin ediciones)."""
    nombres = {p.id: p.producto for p in informe.productos + informe.basicos}
    secciones = {p.id: p.seccion for p in informe.productos}
    ids = {id(o): f"o{i}" for i, o in enumerate(informe.opciones)}
    elegibles, vistas = _cestas_vista(informe, nombres, ids)
    elegida = _clave_elegida(elegibles, vistas, cesta_lista)
    cestas = []
    for v in vistas:
        tiendas = [{"tienda": t["tienda"], "total": t["total"], "vales": t["vales"],
                    "secciones": _secciones(t["lineas"], secciones)} for t in v["tiendas"]]
        cestas.append({"key": v["key"], "titulo": f"{v['titulo']} · {v['modo_es'].lower()}",
                       "tiendas": tiendas, "total": v["total"], "faltan": v["faltan"],
                       "en_casa": [x["nombre"] for x in v["en_casa"]],
                       "n_antiguos": v["n_antiguos"]})
    d = date.fromisoformat(informe.fecha[:10])
    contexto = {
        "informe": informe, "dia_semana": DIAS[d.weekday()], "cestas": cestas, "elegida": elegida,
        "fallidas": informe.fallidas,
        "datos_json": json_para_html({
            "fecha": informe.fecha[:10], "defecto": elegida,
            "cestas": [c["key"] for c in cestas]}),
    }
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(_entorno(informe.cestas.con_coche).get_template("movil.html.j2").render(**contexto),
                    encoding="utf-8")
    return ruta
