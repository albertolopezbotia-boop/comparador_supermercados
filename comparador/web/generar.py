"""Generación de la página HTML autocontenida (plantilla Jinja2, CSS y JS en línea)."""

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from comparador.cestas import Cesta, Cestas, Opcion
from comparador.modelo import Articulo, Cantidad, ProductoLista

DIRECTORIO = Path(__file__).resolve().parent
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
ICONOS = {"verde": ("ok", "✓", "Buena"), "ambar": ("mid", "▲", "Regular"),
          "rojo": ("bad", "✖", "Mala"), "sin_datos": ("nod", "?", "Sin datos")}
TIPOS = {"normal": "", "tm7": "Alternativa TM7", "casera": "Casero"}


@dataclass
class Informe:
    fecha: str  # ISO aaaa-mm-dd
    tiendas: list[str]
    fallidas: dict[str, str]
    productos: list[ProductoLista]
    opciones: list[Opcion]
    cestas: Cestas
    no_encontrados: list[int]
    basicos: list[ProductoLista]
    avisos: list[str] = field(default_factory=list)
    articulos_antiguos: set[tuple[str, str]] = field(default_factory=set)  # (tienda, id_tienda)


# --- Formato español ----------------------------------------------------------------

def _miles(x: float, decimales: int) -> str:
    texto = f"{x:,.{decimales}f}"
    return texto.replace(",", "\0").replace(".", ",").replace("\0", ".")


def euros(x: float | None) -> str:
    return "" if x is None else _miles(x, 2) + " €"


def num(x: float | None) -> str:
    if x is None:
        return ""
    return _miles(x, 0 if round(x, 2) == int(round(x, 2)) else 2)


def fecha_es(texto: str) -> str:
    """aaaa-mm-dd (o ISO con hora) -> dd/mm/aaaa."""
    d = date.fromisoformat(texto[:10])
    return f"{d.day:02d}/{d.month:02d}/{d.year}"


def cantidad(c: Cantidad | None) -> str:
    if c is None:
        return ""
    if c.unidad == "g" and c.valor >= 1000:
        return f"{num(c.valor / 1000)} kg"
    if c.unidad == "ml" and c.valor >= 1000:
        return f"{num(c.valor / 1000)} l"
    return f"{num(c.valor)} {c.unidad}"


def nombre_tienda(clave: str) -> str:
    return clave.capitalize()


def unidad_base(a: Articulo) -> str:
    """Texto «x,xx €/kg» según el contenido; vacío si no hay precio por unidad base."""
    if a.precio_unidad_base is None:
        return ""
    if a.al_peso or (a.contenido and a.contenido.unidad == "g"):
        sufijo = "kg"
    elif a.contenido and a.contenido.unidad == "ml":
        sufijo = "l"
    else:
        sufijo = "ud"
    return f"{euros(a.precio_unidad_base)}/{sufijo}"


# --- Vista ------------------------------------------------------------------------------

def _val(o: Opcion) -> dict:
    clase, icono, texto = ICONOS[o.valoracion.nivel]
    return {"clase": clase, "icono": icono, "texto": texto, "punt": o.valoracion.puntuacion}


def _linea(o: Opcion, nombres: dict[int, str]) -> dict:
    a = o.articulo
    detalle = " ".join(p for p in (a.nombre, a.marca, a.formato) if p)
    return {"producto": nombres.get(o.producto_id, ""), "detalle": detalle,
            "envases": o.coste.envases, "importe": o.coste.importe,
            "antiguo": None, "tipo": o.tipo}


def _fecha_antigua(o: Opcion, antiguos: set[tuple[str, str]]) -> str | None:
    """Fecha para mostrar si el artículo viene de un respaldo antiguo (no por comparar fechas)."""
    if (o.tienda, o.articulo.id_tienda) in antiguos:
        return fecha_es(o.articulo.fecha)
    return None


def url_segura(url: str | None) -> str | None:
    """Solo enlaces http(s); cualquier otro esquema (javascript:, data:...) se descarta."""
    if not url:
        return None
    url = url.strip()
    return url if url.lower().startswith(("http://", "https://")) else None


def _listas(informe: Informe, nombres: dict[int, str]) -> list[dict]:
    """Una lista por cesta (agrupada por tienda); la plantilla muestra solo la elegida."""
    cestas: list[tuple[str, str, Cesta, str]] = []
    for modo, cesta in informe.cestas.combinada.items():
        cestas.append(("combinada", modo, cesta, "Combinación de tiendas"))
    for tienda, por_modo in informe.cestas.por_tienda.items():
        for modo, cesta in por_modo.items():
            cestas.append((tienda, modo, cesta, nombre_tienda(tienda)))
    listas = []
    for clave, modo, cesta, titulo in cestas:
        grupos: dict[str, list[dict]] = {}
        for o in cesta.lineas:
            linea = _linea(o, nombres)
            linea["antiguo"] = _fecha_antigua(o, informe.articulos_antiguos)
            grupos.setdefault(o.tienda, []).append(linea)
        listas.append({
            "clave": f"{clave}:{modo}", "titulo": f"{titulo}, la más "
            + ("barata" if modo == "barata" else "saludable"), "total": cesta.total,
            "tiendas": [{"tienda": t, "lineas": ls, "total": round(sum(x["importe"] for x in ls), 2)}
                        for t, ls in grupos.items()]})
    return listas


def _tarjetas(informe: Informe, nombres: dict[int, str]) -> dict:
    def tarjeta(clave: str, modo: str, cesta: Cesta) -> dict:
        et = informe.cestas.etiquetas.get(f"{clave}:{modo}", [])
        return {"clave": f"{clave}:{modo}", "modo": modo, "cesta": cesta, "etiquetas": et,
                "faltan": [nombres.get(i, str(i)) for i in cesta.faltan],
                "resumen": {t: [nombres.get(o.producto_id, "") for o in cesta.lineas if o.tienda == t]
                            for t in dict.fromkeys(o.tienda for o in cesta.lineas)}}
    return {
        "combinada": [tarjeta("combinada", m, c) for m, c in informe.cestas.combinada.items()],
        "tiendas": {t: [tarjeta(t, m, c) for m, c in modos.items()]
                    for t, modos in informe.cestas.por_tienda.items()},
    }


def _lidl(informe: Informe, nombres: dict[int, str]) -> list[dict]:
    filas = []
    for o in informe.cestas.ofertas_solo:
        rivales = [r for r in informe.opciones
                   if r.producto_id == o.producto_id and r.tienda in informe.cestas.por_tienda]
        mejor = min(rivales, key=lambda r: r.coste.importe, default=None)
        dif = round(o.coste.importe - mejor.coste.importe, 2) if mejor else None
        filas.append({"producto": nombres.get(o.producto_id, ""), "opcion": o, "mejor": mejor,
                      "dif": dif, "val": _val(o)})
    return filas


def _secciones(informe: Informe, elegida: Cesta | None) -> list[dict]:
    en_cesta = {id(o) for o in elegida.lineas} if elegida else set()
    solo_info = lambda o: o.tienda not in informe.cestas.por_tienda  # noqa: E731
    secciones: dict[str, list[dict]] = {}
    for p in informe.productos:
        ops = [{"o": o, "val": _val(o), "en_cesta": id(o) in en_cesta, "info": solo_info(o),
                "antiguo": _fecha_antigua(o, informe.articulos_antiguos), "tipo": TIPOS[o.tipo]}
               for o in informe.opciones if o.producto_id == p.id]
        secciones.setdefault(p.seccion, []).append({
            "p": p, "opciones": ops, "no_encontrado": p.id in informe.no_encontrados})
    return [{"nombre": n, "productos": ps} for n, ps in secciones.items()]


def _antiguos_por_tienda(informe: Informe) -> dict[str, int]:
    cuenta: dict[str, int] = {}
    for o in informe.opciones:
        if (o.tienda, o.articulo.id_tienda) in informe.articulos_antiguos:
            cuenta[o.tienda] = cuenta.get(o.tienda, 0) + 1
    return cuenta


def _entorno() -> Environment:
    entorno = Environment(loader=FileSystemLoader(DIRECTORIO), autoescape=True,
                          trim_blocks=True, lstrip_blocks=True)
    entorno.filters.update(euros=euros, num=num, fecha=fecha_es, cant=cantidad,
                           tienda=nombre_tienda, unidad_base=unidad_base, url_segura=url_segura)
    return entorno


def generar_pagina(informe: Informe, ruta: Path,
                   cesta_lista: tuple[str, str] = ("combinada", "saludable")) -> Path:
    """Escribe la página en `ruta`. `cesta_lista` = (tienda o «combinada», modo)."""
    nombres = {p.id: p.producto for p in informe.productos + informe.basicos}
    clave, modo = cesta_lista
    elegida = (informe.cestas.combinada if clave == "combinada"
               else informe.cestas.por_tienda.get(clave, {})).get(modo)
    d = date.fromisoformat(informe.fecha[:10])
    contexto = {
        "informe": informe, "dia_semana": DIAS[d.weekday()], "nombres": nombres,
        "tarjetas": _tarjetas(informe, nombres), "listas": _listas(informe, nombres),
        "elegida": f"{clave}:{modo}", "secciones": _secciones(informe, elegida),
        "lidl": _lidl(informe, nombres), "val": _val,
        "no_encontrados": [nombres.get(i, str(i)) for i in informe.no_encontrados],
        "revisar": [nombres.get(o.producto_id, "") for o in informe.opciones if o.coste.revisar],
        "antiguos": _antiguos_por_tienda(informe),
    }
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(_entorno().get_template("plantilla.html.j2").render(**contexto),
                    encoding="utf-8")
    return ruta
