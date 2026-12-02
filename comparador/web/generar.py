"""Generación de la página HTML autocontenida (plantilla Jinja2, CSS y JS en línea)."""

import json
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader
from markupsafe import Markup

from comparador.alertas import Alerta, claves_habituales, resumen_habituales
from comparador.cestas import Cesta, Cestas, Opcion, elegir_linea
from comparador.cupones import EstadoCupon
from comparador.costes import cantidad_envase, cargar_vida_util, vida_util_para
from comparador.formatos import precio_base
from comparador.historico import Comparacion, comparar, frase, ids_texto, serie, sparkline
from comparador.lista import cargar_pesos
from comparador.modelo import Articulo, Cantidad, ProductoLista
from comparador.ofertas import parsear_oferta

DIRECTORIO = Path(__file__).resolve().parent
DIR_CONFIG = DIRECTORIO.parent.parent / "config"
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
    alertas: dict[tuple[str, str], list[Alerta]] = field(default_factory=dict)
    # «clave:modo» -> totales de días anteriores (fecha, total, ids, fiable), del más reciente al más antiguo
    historial_cestas: dict[str, list[tuple[str, float, str, bool]]] = field(default_factory=dict)
    # «clave:modo» -> si el total de hoy es comparable (sin tiendas caídas, sin precios antiguos, tiendas habituales)
    cestas_fiables: dict[str, bool] = field(default_factory=dict)
    cupones: list[EstadoCupon] = field(default_factory=list)  # cupones manuales y su estado

    def comparacion(self, clave_modo: str) -> Comparacion | None:
        """Total de la cesta frente al de la semana pasada (o anterior); None sin historial."""
        clave, modo = clave_modo.split(":")
        origen = self.cestas.combinada if clave == "combinada" else self.cestas.por_tienda.get(clave)
        cesta = (origen or {}).get(modo)
        if cesta is None:
            return None
        return comparar(cesta.total, ids_texto(o.producto_id for o in cesta.lineas), self.fecha,
                        self.historial_cestas.get(clave_modo, []),
                        fiable=self.cestas_fiables.get(clave_modo, True))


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


def nombre_tienda(clave: str, con_coche: frozenset[str] | set[str] = frozenset()) -> str:
    """Nombre para mostrar; las tiendas «con coche» llevan la marca en todas partes."""
    nombre = clave.capitalize()
    return f"{nombre} (con coche)" if clave in con_coche else nombre


def unidad_base(a: Articulo) -> str:
    """Texto «x,xx €/kg» calculado del precio y el contenido; vacío si no se puede."""
    base = precio_base(a)
    if base is None:
        return ""
    valor, sufijo = base
    return f"{euros(valor)}/{sufijo}" if sufijo else euros(valor)


# --- Vista ------------------------------------------------------------------------------

def _val(o: Opcion) -> dict:
    clase, icono, texto = ICONOS[o.valoracion.nivel]
    return {"clase": clase, "icono": icono, "texto": texto, "punt": o.valoracion.puntuacion}


def partes_articulo(nombre: str, marca: str | None, formato: str | None) -> tuple[str, str]:
    """(título, detalle) sin repetir el formato: muchos nombres de tienda ya lo traen al final
    («Brócoli 500 g»). Espejo de `partesArticulo` en edicion.js."""
    nombre = (nombre or "").strip()
    formato = (formato or "").strip()
    n = len(formato)
    if (formato and nombre.lower().endswith(formato.lower())
            and (len(nombre) == n or not nombre[-n - 1].isalnum())):
        nombre = nombre[: len(nombre) - len(formato)].rstrip(" ,-·") or nombre
    titulo = " ".join(p for p in (nombre, marca) if p)
    ya = formato and formato.lower() in titulo.lower()
    return titulo, " ".join(p for p in (titulo, "" if ya else formato) if p)


def _linea(o: Opcion, nombres: dict[int, str], ids: dict[int, str]) -> dict:
    a = o.articulo
    titulo, detalle = partes_articulo(a.nombre, a.marca, a.formato)
    return {"producto": nombres.get(o.producto_id, ""), "detalle": detalle,
            "articulo": titulo, "formato": a.formato or "",
            "envases": o.coste.envases, "importe": o.coste.importe,
            "antiguo": None, "tipo": o.tipo, "pid": o.producto_id, "oid": ids[id(o)],
            "cupon": o.coste.cupon is not None}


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


MODOS_ES = {"saludable": "Más sana", "barata": "Más barata"}
ORDEN_MODOS = ("saludable", "barata")


def _tiendas_de(informe: Informe, clave: str) -> list[str]:
    """Tiendas de las que puede salir una cesta (la combinada: solo las cercanas)."""
    if clave != "combinada":
        return [clave]
    return [t for t in informe.cestas.por_tienda if t not in informe.cestas.con_coche]


def _en_casa_en_cesta(informe: Informe, clave: str, modo: str) -> list[tuple[ProductoLista, Opcion]]:
    """Productos en casa que se podrían volver a añadir a esa cesta, con su opción (misma regla de cestas)."""
    tiendas = _tiendas_de(informe, clave)
    res = []
    for p in informe.productos:
        if not (p.en_casa and p.comprar):
            continue
        propias = [o for o in informe.opciones if o.producto_id == p.id
                   and o.tipo == "normal" and o.tienda in tiendas]
        elegida = elegir_linea(propias, modo)
        if elegida:
            res.append((p, elegida))
    return res


def _comparacion_vista(informe: Informe, key: str, cesta: Cesta) -> dict | None:
    """Frase «+3,20 € que la semana pasada» y minigráfica del total frente a semanas anteriores."""
    anteriores = informe.historial_cestas.get(key, [])
    c = informe.comparacion(key)
    fiable = informe.cestas_fiables.get(key, True)
    svg = sparkline(serie(cesta.total, informe.fecha, anteriores)) if fiable else ""
    if c is None and not svg:
        return None
    return {"frase": frase(c) if c else "", "svg": Markup(svg)}


def _vista_cesta(informe: Informe, clave: str, titulo: str, modo: str, cesta: Cesta,
                 otra: Cesta, nombres: dict[int, str], ids: dict[int, str]) -> dict:
    grupos: dict[str, list[dict]] = {}
    for o in cesta.lineas:
        linea = _linea(o, nombres, ids)
        linea["antiguo"] = _fecha_antigua(o, informe.articulos_antiguos)
        grupos.setdefault(o.tienda, []).append(linea)
    tiendas = []
    for t, ls in grupos.items():
        vales = [{"texto": texto, "importe": imp} for tv, texto, imp in cesta.vales if tv == t]
        tiendas.append({"tienda": t, "lineas": ls, "vales": vales, "total": round(
            sum(x["importe"] for x in ls) - sum(v["importe"] for v in vales), 2)})
    if modo == "saludable":
        dif = round(cesta.total - otra.total, 2)
        nota = (f"Son {euros(dif)} más que la más barata." if dif > 0
                else "Cuesta lo mismo que la más barata.")
    else:
        dif = round(otra.total - cesta.total, 2)
        nota = (f"Ahorras {euros(dif)} frente a la más sana." if dif > 0
                else "Cuesta lo mismo que la más sana.")
    media = cesta.valoracion_media
    return {
        "comparacion": _comparacion_vista(informe, f"{clave}:{modo}", cesta),
        "en_casa": [{"pid": p.id, "nombre": p.producto, "tienda": o.tienda}
                    for p, o in _en_casa_en_cesta(informe, clave, modo)],
        "key": f"{clave}:{modo}", "clave": clave, "modo": modo, "titulo": titulo,
        "modo_es": MODOS_ES[modo], "cesta": cesta, "total": cesta.total, "tiendas": tiendas,
        "etiquetas": [e for e in informe.cestas.etiquetas.get(f"{clave}:{modo}", [])
                      if not e.startswith("valoración")],
        "faltan": [nombres.get(i, str(i)) for i in cesta.faltan], "nota": nota,
        "val_clase": None if media is None else ("ok" if media >= 8 else "mid" if media >= 5 else "bad"),
        "val_texto": None if media is None else ("Buena" if media >= 8 else "Regular" if media >= 5 else "Mala"),
        "n_lineas": len(cesta.lineas),
        "n_antiguos": sum(1 for o in cesta.lineas
                          if (o.tienda, o.articulo.id_tienda) in informe.articulos_antiguos),
    }


def _cestas_vista(informe: Informe, nombres: dict[int, str],
                  ids: dict[int, str]) -> tuple[list[dict], list[dict]]:
    """(cestas elegibles, una vista por cesta × modo). Con una sola tienda no hay «combinada»."""
    por_tienda = informe.cestas.por_tienda
    elegibles = informe.cestas.elegibles()
    cercanas = [t for t in por_tienda if t not in informe.cestas.con_coche]
    if por_tienda and len(cercanas) <= 1:
        elegibles = [e for e in elegibles if e[0] != "combinada"]
    vistas = []
    for clave, titulo in elegibles:
        origen = informe.cestas.combinada if clave == "combinada" else por_tienda[clave]
        for modo in ORDEN_MODOS:
            otro = "barata" if modo == "saludable" else "saludable"
            vistas.append(_vista_cesta(informe, clave, titulo, modo, origen[modo], origen[otro],
                                       nombres, ids))
    return [{"clave": c, "titulo": t} for c, t in elegibles], vistas


def _clave_elegida(elegibles: list[dict], vistas: list[dict],
                   cesta_lista: tuple[str, str]) -> str:
    clave, modo = cesta_lista
    if modo not in ORDEN_MODOS:
        modo = "saludable"
    if f"{clave}:{modo}" in {v["key"] for v in vistas}:
        return f"{clave}:{modo}"
    return f"{elegibles[0]['clave']}:{modo}" if elegibles else f"{clave}:{modo}"


def _tarjetas_cestas(vistas: list[dict]) -> list[dict]:
    grupos: dict[str, dict] = {}
    for v in vistas:
        g = grupos.setdefault(v["clave"], {"clave": v["clave"], "titulo": v["titulo"], "modos": []})
        g["modos"].append(v)
    return list(grupos.values())


def _lidl(informe: Informe, nombres: dict[int, str]) -> list[dict]:
    filas = []
    for o in informe.cestas.ofertas_solo:
        rivales = [r for r in informe.opciones
                   if r.producto_id == o.producto_id and r.tienda in informe.cestas.por_tienda
                   and r.tienda not in informe.cestas.con_coche]
        mejor = min(rivales, key=lambda r: r.coste.importe, default=None)
        dif = round(o.coste.importe - mejor.coste.importe, 2) if mejor else None
        socio = o.articulo.precio_socio
        filas.append({"producto": nombres.get(o.producto_id, ""), "opcion": o, "mejor": mejor,
                      "titulo": partes_articulo(o.articulo.nombre, o.articulo.marca,
                                                o.articulo.formato)[0],
                      "cupon": o.coste.cupon,
                      "dif": dif, "val": _val(o),
                      "socio": None if socio is None else round(socio * o.coste.envases, 2)})
    return filas


def _cercanas(informe: Informe) -> list[str]:
    """Tiendas con cesta completa a las que se va andando (sin las «con coche»), en orden estable."""
    return [k for k, _ in informe.cestas.elegibles()[1:] if k not in informe.cestas.con_coche]


def _alerta_vista(alerta: Alerta | None) -> dict | None:
    if alerta is None:
        return None
    return {"pct": num(round(abs(alerta.variacion_pct))), "antes": euros(alerta.precio_anterior),
            "oferta": alerta.en_oferta}


def _alertas_de(o: Opcion, informe: Informe,
                habituales: set[tuple[str, str]] | None = None) -> tuple[dict | None, dict | None]:
    """(bajada, subida) del artículo de la opción, listas para la plantilla.

    La bajada solo se muestra en los artículos de tus productos habituales.
    """
    lista = informe.alertas.get((o.tienda, o.articulo.id_tienda), [])
    bajada = next((a for a in lista if a.tipo == "bajada"), None)
    if bajada is not None:
        habituales = claves_habituales(informe) if habituales is None else habituales
    if bajada is not None and (o.tienda, o.articulo.id_tienda) not in habituales:
        bajada = None
    return (_alerta_vista(bajada),
            _alerta_vista(next((a for a in lista if a.tipo == "subida"), None)))


def _vista_opcion(o: Opcion, ids: dict[int, str], informe: Informe,
                  habituales: set[tuple[str, str]] | None = None) -> dict:
    bajada, subida = _alertas_de(o, informe, habituales)
    return {"o": o, "id": ids[id(o)], "val": _val(o), "tipo": TIPOS[o.tipo],
            "bajada": bajada, "subida": subida,
            "info": o.tipo == "normal" and o.tienda not in informe.cestas.por_tienda,
            "antiguo": _fecha_antigua(o, informe.articulos_antiguos)}


def _ptos(x: dict) -> float | None:
    return x["val"]["punt"]


def _tarjeta_producto(p: ProductoLista, ops: list[dict], informe: Informe) -> dict:
    """Tarjeta «cara a cara»: las dos mejores opciones de compra y todo lo demás aparte."""
    todas_normales = [x for x in ops if x["o"].tipo == "normal" and not x["info"]]
    # El titular compara primero las tiendas cercanas; las «con coche» solo si no hay otra.
    coche = informe.cestas.con_coche
    normales = [x for x in todas_normales if x["o"].tienda not in coche] or todas_normales
    resto_info = [x for x in ops if x["o"].tipo == "normal" and x["info"]]
    sugerencias = [x for x in ops if x["o"].tipo != "normal"]
    def orden_precio(xs):
        return sorted(xs, key=lambda x: (x["o"].coste.importe, _ptos(x) is None, -(_ptos(x) or 0)))

    por_precio = orden_precio(normales)
    tags: list[str] = []
    tarjeta: dict = {"p": p, "ganador": None, "rival": None, "banda": "b2", "grande": "",
                     "titulo_banda": "", "pildora": "", "mas": [], "sugerencias": [],
                     "ofertas": [], "motivos": [], "con_coche_linea": None, "sin_normales": not normales,
                     "no_encontrado": p.id in informe.no_encontrados or not ops}
    if por_precio:
        barato = por_precio[0]
        sano = min(normales, key=lambda x: (_ptos(x) is None, -(_ptos(x) or 0), x["o"].coste.importe))
        imp = lambda x: x["o"].coste.importe  # noqa: E731
        if sano is barato:
            ganador, rival = barato, (por_precio[1] if len(por_precio) > 1 else None)
            tags.append("barato")
            tarjeta["banda"] = "b2"
            if rival:
                dif = round(imp(rival) - imp(ganador), 2)
                tarjeta["grande"] = f"−{euros(dif)}" if dif > 0 else euros(0)
                tarjeta["titulo_banda"] = f"Más barato en {nombre_tienda(ganador['o'].tienda, coche)}"
                extra = (" y además es más sana" if (_ptos(ganador) or 0) > (_ptos(rival) or 0)
                         and _ptos(rival) is not None
                         else " y la calidad es la misma" if _ptos(ganador) == _ptos(rival)
                         and _ptos(ganador) is not None else "")
                tarjeta["pildora"] = (f"Pagas {euros(dif)} menos{extra}" if dif > 0
                                      else "Mismo precio en las dos opciones")
            else:
                tarjeta["grande"] = euros(imp(ganador))
                tarjeta["titulo_banda"] = f"Única opción: {nombre_tienda(ganador['o'].tienda, coche)}"
                tarjeta["pildora"] = "Solo hay una opción de compra en " + (
                    "/".join(nombre_tienda(t) for t in _cercanas(informe)) or "Dia/Condis")
        else:
            ganador, rival = sano, barato
            tags.append("sano")
            tarjeta["banda"] = "b1"
            dif = round(imp(ganador) - imp(rival), 2)
            if _ptos(ganador) is not None and _ptos(rival) is not None:
                tarjeta["grande"] = f"+{num(_ptos(ganador) - _ptos(rival))} pts"
                tarjeta["pildora"] = (f"Pagas {euros(dif)} más por una valoración de "
                                      f"{num(_ptos(ganador))}/10 en vez de {num(_ptos(rival))}/10")
            else:
                tarjeta["grande"] = f"+{euros(dif)}"
                tarjeta["pildora"] = f"Pagas {euros(dif)} más por la opción que sí se puede valorar"
            tarjeta["titulo_banda"] = f"Más sano en {nombre_tienda(ganador['o'].tienda, coche)}"
        tarjeta["ganador"], tarjeta["rival"] = ganador, rival
        mostradas = [x for x in (ganador, rival) if x]
        tarjeta["motivos"] = [
            {"tienda": x["o"].tienda, "punt": _ptos(x),
             "texto": " ".join(x["o"].valoracion.motivos)} for x in mostradas]
        tarjeta["ofertas"] = [x for x in todas_normales if x["o"].articulo.en_oferta
                              or x["o"].articulo.texto_oferta]
        if tarjeta["ofertas"]:
            tags.append("oferta")
        if any(x["bajada"] for x in normales + resto_info):
            tags.append("bajada")
        if any(x["o"].coste.revisar or x["antiguo"] for x in mostradas):
            tags.append("revisar")
        tarjeta["mas"] = [x for x in orden_precio(todas_normales) if x not in mostradas] + resto_info
        con_coche_ops = orden_precio([x for x in todas_normales if x["o"].tienda in coche])
        if con_coche_ops and normales is not todas_normales:
            mejor, barato_cerca = con_coche_ops[0], por_precio[0]["o"].coste.importe
            dif = round(mejor["o"].coste.importe - barato_cerca, 2)
            if dif < 0:  # solo si ganaría a las cercanas: línea aparte, nunca titular
                tarjeta["con_coche_linea"] = (
                    f"Con coche: {nombre_tienda(mejor['o'].tienda)} "
                    f"{euros(mejor['o'].coste.importe)} (−{euros(-dif)})")
    else:
        tarjeta["banda"] = "b3"
        tarjeta["grande"] = "—"
        tarjeta["titulo_banda"] = "Sin opción de compra"
        tarjeta["mas"] = resto_info
    if tarjeta["no_encontrado"]:
        tags.append("revisar")
    barato_ref = por_precio[0]["o"].coste.importe if por_precio else None
    for x in sugerencias:
        dif = None if barato_ref is None else round(x["o"].coste.importe - barato_ref, 2)
        tarjeta["sugerencias"].append({**x, "dif": dif})
    tarjeta["tags"] = " ".join(dict.fromkeys(tags))
    return tarjeta


def _productos(informe: Informe, ids: dict[int, str]) -> list[dict]:
    habituales = claves_habituales(informe)  # una vez por página
    return [_tarjeta_producto(
        p, [_vista_opcion(o, ids, informe, habituales) for o in informe.opciones if o.producto_id == p.id],
        informe) for p in informe.productos]


def _conteos(tarjetas: list[dict]) -> dict[str, int]:
    cuenta = {f: 0 for f in ("sano", "barato", "oferta", "revisar", "bajada")}
    for t in tarjetas:
        for f in t["tags"].split():
            cuenta[f] += 1
    return {"todos": len(tarjetas), **cuenta}


# --- Pestaña «Comparativa»: una fila por producto, una columna por tienda ---------------------

def _clave_barata(o: Opcion) -> tuple[float, float]:
    """Orden de «mejor opción de la tienda»: más barata y, a igual precio, mejor valorada.
    Espejo de `celdaComp` en edicion.js."""
    punt = o.valoracion.puntuacion
    return (o.coste.importe, 1 if punt is None else -punt)


def texto_cupon(coste) -> str:
    """«compras 6, pagas +1,20 € hoy, ahorras 2 € a medio plazo»; vacío si no es compra de más."""
    if coste.cupon_mas_hoy is None:
        return ""
    signo = "+" if coste.cupon_mas_hoy >= 0 else "−"
    return (f"compras {coste.envases}, pagas {signo}{euros(abs(coste.cupon_mas_hoy))} hoy, "
            f"ahorras {euros(coste.descuento_cupon)} a medio plazo")


def marcar_celdas(celdas: dict[str, dict]) -> None:
    """Marca la más barata («barato») y la mejor valorada por ingredientes («sano») de una fila.

    No se marca nada si no hay con qué comparar o si todas empatan. Espejo de `marcarComp`."""
    if len(celdas) >= 2:
        importes = [round(c["importe"], 2) for c in celdas.values()]
        if max(importes) > min(importes):
            for c in celdas.values():
                c["barato"] = round(c["importe"], 2) == min(importes)
    con_punt = [c["punt"] for c in celdas.values() if c["punt"] is not None]
    if len(con_punt) >= 2 and max(con_punt) > min(con_punt):
        for c in celdas.values():
            c["sano"] = c["punt"] == max(con_punt)


def _celda_comp(o: Opcion, informe: Informe) -> dict:
    a = o.articulo
    titulo, _ = partes_articulo(a.nombre, a.marca, a.formato)
    return {"titulo": titulo, "formato": a.formato or "", "envases": o.coste.envases,
            "importe": o.coste.importe, "base": unidad_base(a), "cupon": o.coste.cupon is not None,
            "extra": texto_cupon(o.coste),
            "antiguo": _fecha_antigua(o, informe.articulos_antiguos), "punt": o.valoracion.puntuacion,
            "barato": False, "sano": False}


def _tiendas_comparativa(informe: Informe, productos: list[ProductoLista]) -> list[dict]:
    """Columnas: las tiendas con cesta (comparables) y después cualquier otra que traigan los datos
    (informativas, como Lidl: no suman en los totales). Una tienda nueva sale sola."""
    ids = {p.id for p in productos}
    claves = list(informe.cestas.por_tienda)
    for o in informe.opciones:
        if o.tipo == "normal" and o.producto_id in ids and o.tienda not in claves:
            claves.append(o.tienda)
    coche = informe.cestas.con_coche
    orden = {t: i for i, t in enumerate(informe.tiendas)}  # el de la consulta (dia, condis, lidl...)
    claves.sort(key=lambda t: orden.get(t, len(orden)))
    return [{"clave": t, "nombre": nombre_tienda(t, coche),
             "informativa": t not in informe.cestas.por_tienda} for t in claves]


def _comparativa(informe: Informe) -> dict:
    """Tabla inicial (sin ediciones); el JS la recalcula con las ediciones de la lista."""
    productos = [p for p in informe.productos if p.comprar]
    tiendas = _tiendas_comparativa(informe, productos)
    claves = [t["clave"] for t in tiendas]
    comparables = [t["clave"] for t in tiendas if not t["informativa"]]
    filas, casa = [], []
    for p in productos:
        celdas = {}
        for t in claves:
            cands = [o for o in informe.opciones
                     if o.producto_id == p.id and o.tipo == "normal" and o.tienda == t]
            if cands:
                celdas[t] = _celda_comp(min(cands, key=_clave_barata), informe)
        fila = {"p": p, "pid": p.id, "nombre": p.producto, "cantidad": cantidad(p.cantidad),
                "seccion": p.seccion, "celdas": celdas}
        if p.en_casa:
            casa.append(fila)
        else:
            marcar_celdas(celdas)
            filas.append(fila)
    secciones: dict[str, list[dict]] = {}
    for f in filas:
        secciones.setdefault(f["seccion"], []).append(f)
    comunes = [f for f in filas if comparables and all(t in f["celdas"] for t in comparables)]
    tiene = {t: {"total": round(sum(f["celdas"][t]["importe"] for f in filas if t in f["celdas"]), 2),
                 "faltan": sum(1 for f in filas if t not in f["celdas"])} for t in comparables}
    en_comunes = {t: round(sum(f["celdas"][t]["importe"] for f in comunes), 2) for t in comparables}
    return {"tiendas": tiendas, "secciones": [{"nombre": n, "filas": fs} for n, fs in secciones.items()],
            "casa": casa, "tiene": tiene, "comunes": en_comunes, "n_comunes": len(comunes)}



# --- Datos incrustados para la edición (JSON seguro dentro de HTML) -------------------------

def json_para_html(datos) -> str:
    """JSON compacto que no puede cerrar el <script>: «<», «>» y «&» van como \\uXXXX."""
    texto = json.dumps(datos, ensure_ascii=False, separators=(",", ":"))
    return texto.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _cant_json(c: Cantidad | None) -> dict | None:
    return None if c is None else {"valor": c.valor, "unidad": c.unidad}


def _config(dir_config: Path) -> tuple[dict, list, list[str]]:
    """(pesos medios, reglas de vida útil, avisos) para recalcular costes en la página.

    Si no se puede leer algún fichero se sigue con valores vacíos y se avisa en la página:
    la edición recalcula igual, pero con menos precisión.
    """
    avisos: list[str] = []

    def leer(cargar, nombre, vacio):
        try:
            return cargar(Path(dir_config) / nombre)
        except (OSError, ValueError, KeyError) as exc:
            avisos.append(f"No se pudo leer config/{nombre} ({exc}): al editar la lista, "
                          "los recálculos pueden no coincidir con los del informe.")
            return vacio
    return (leer(cargar_pesos, "pesos_medios.csv", {}),
            leer(cargar_vida_util, "vida_util.csv", []), avisos)


def _cupon_json(c) -> dict | None:
    if c is None:
        return None
    return {"tipo": c.tipo, "valor": c.valor, "unidades": c.unidades, "pago": c.pago,
            "minimo": c.minimo, "descripcion": c.descripcion}


def _vales_json(informe: Informe) -> dict[str, list[dict]]:
    """Vales de cesta vigentes por tienda con cesta (la edición los recalcula con el subtotal)."""
    res: dict[str, list[dict]] = {}
    for v in informe.cestas.vales:
        if v.tienda in informe.cestas.por_tienda:
            res.setdefault(v.tienda, []).append(
                {"valor": v.valor, "minimo": v.minimo, "texto": v.descripcion})
    return res


def _opcion_json(o: Opcion, p: ProductoLista, ids: dict[int, str], informe: Informe,
                 pesos: dict, reglas_vida: list) -> dict:
    """Todo lo que el JS necesita para recalcular el coste de la opción con otra cantidad."""
    a = o.articulo
    oferta = parsear_oferta(a.texto_oferta)
    datos = {
        "id": ids[id(o)], "tienda": o.tienda, "tipo": o.tipo, "nombre": a.nombre,
        "marca": a.marca, "formato": a.formato, "precio": a.precio,
        "contenido": _cant_json(a.contenido), "al_peso": a.al_peso,
        "por_envase": None if a.al_peso else cantidad_envase(p.cantidad.unidad, a, pesos),
        "oferta": asdict(oferta) if oferta else None,
        "vida_util_semanas": vida_util_para(p.seccion, a.categoria, a.nombre, reglas_vida),
        "valoracion": {"puntuacion": o.valoracion.puntuacion, "nivel": o.valoracion.nivel},
        "cupon": _cupon_json(o.cupon), "cupon_aplicado": o.coste.cupon is not None,
        "cupon_extra": (None if o.coste.cupon_mas_hoy is None else
                        {"hoy": o.coste.cupon_mas_hoy, "ahorro": o.coste.descuento_cupon}),
        "preparacion": o.preparacion, "envases": o.coste.envases, "importe": o.coste.importe,
        "antiguo": _fecha_antigua(o, informe.articulos_antiguos),
        "precio_base": unidad_base(a),
        "solo_informativa": o.tipo == "normal" and o.tienda not in informe.cestas.por_tienda}
    if o.tipo == "casera" and o.importe_por_lote is not None and o.rendimiento:
        # varios lotes de receta: el coste es por lote, no por envase
        datos["lote"] = {"rendimiento": o.rendimiento, "coste": o.importe_por_lote}
    return datos


def _datos(informe: Informe, ids: dict[int, str], vistas: list[dict],
           pesos: dict, reglas_vida: list) -> dict:
    productos = []
    for p in informe.productos:
        opciones = [_opcion_json(o, p, ids, informe, pesos, reglas_vida)
                    for o in informe.opciones if o.producto_id == p.id]
        productos.append({"id": p.id, "nombre": p.producto, "cantidad": _cant_json(p.cantidad),
                          "unidad_lista": p.unidad_lista, "en_casa": p.en_casa,
                          "seccion": p.seccion, "comprar": p.comprar, "opciones": opciones})
    cestas = {v["key"]: [{"producto": ln["pid"], "opcion": ln["oid"]}
                         for t in v["tiendas"] for ln in t["lineas"]] for v in vistas}
    tiendas = {v["clave"]: _tiendas_de(informe, v["clave"]) for v in vistas}
    for v in vistas:  # lo que ya hay en casa: opción base por si se vuelve a añadir
        for p, o in _en_casa_en_cesta(informe, v["clave"], v["modo"]):
            cestas[v["key"]].append({"producto": p.id, "opcion": ids[id(o)], "en_casa": True})
    return {"fecha": informe.fecha[:10], "productos": productos, "cestas": cestas,
            "tiendas_cesta": tiendas, "vales": _vales_json(informe),
            "comparativa": {"tiendas": _tiendas_comparativa(
                informe, [p for p in informe.productos if p.comprar])}}


def _avisos_con_coche(informe: Informe) -> list[str]:
    if "mercadona" not in informe.cestas.por_tienda:
        return []
    return ["Mercadona (con coche): la fruta y la verdura suelta se calcula por pieza o bandeja "
            "aproximada, con su peso aproximado; el importe real puede variar al pesarla."]


def _bajadas_habituales(informe: Informe) -> list[str]:
    """«Tomate −12 % (Dia)» de las cinco bajadas de tus habituales que más ahorran."""
    return [f"{b.producto} −{num(round(abs(b.variacion_pct)))} % ({b.tienda.capitalize()})"
            for b in resumen_habituales(informe, 5)]


def _cupones_vista(informe: Informe) -> list[dict]:
    return [{"descripcion": e.cupon.descripcion, "aplicado": e.aplicado, "info": e.info,
             "motivo": e.motivo, "articulos": e.articulos[:3],
             "mas": max(0, len(e.articulos) - 3), "tienda": e.cupon.tienda}
            for e in informe.cupones]


def _antiguos_por_tienda(informe: Informe) -> dict[str, int]:
    cuenta: dict[str, int] = {}
    for o in informe.opciones:
        if (o.tienda, o.articulo.id_tienda) in informe.articulos_antiguos:
            cuenta[o.tienda] = cuenta.get(o.tienda, 0) + 1
    return cuenta


def _entorno(con_coche: frozenset[str] | set[str] = frozenset()) -> Environment:
    entorno = Environment(loader=FileSystemLoader(DIRECTORIO), autoescape=True,
                          trim_blocks=True, lstrip_blocks=True)
    entorno.filters.update(euros=euros, num=num, fecha=fecha_es, cant=cantidad,
                           tienda=lambda c: nombre_tienda(c, con_coche), unidad_base=unidad_base, url_segura=url_segura)
    return entorno


def generar_pagina(informe: Informe, ruta: Path,
                   cesta_lista: tuple[str, str] = ("combinada", "saludable"),
                   dir_config: Path = DIR_CONFIG) -> Path:
    """Escribe la página en `ruta`. `cesta_lista` = (tienda o «combinada», modo) elegida al abrir."""
    nombres = {p.id: p.producto for p in informe.productos + informe.basicos}
    ids = {id(o): f"o{i}" for i, o in enumerate(informe.opciones)}
    pesos, reglas_vida, avisos_config = _config(dir_config)
    elegibles, vistas = _cestas_vista(informe, nombres, ids)
    elegida = _clave_elegida(elegibles, vistas, cesta_lista)
    tarjetas = _productos(informe, ids)
    d = date.fromisoformat(informe.fecha[:10])
    contexto = {
        "informe": informe, "dia_semana": DIAS[d.weekday()], "nombres": nombres,
        "elegibles": elegibles, "vistas": vistas, "grupos": _tarjetas_cestas(vistas),
        "elegida": elegida, "elegida_clave": elegida.split(":")[0],
        "elegida_modo": elegida.split(":")[1],
        "productos": tarjetas, "conteos": _conteos(tarjetas),
        "lidl": _lidl(informe, nombres), "modos_es": MODOS_ES,
        "no_encontrados": [nombres.get(i, str(i)) for i in informe.no_encontrados],
        "revisar": [nombres.get(o.producto_id, "") for o in informe.opciones if o.coste.revisar],
        "cupones": _cupones_vista(informe), "comp": _comparativa(informe),
        "antiguos": _antiguos_por_tienda(informe), "n_bajadas": len(resumen_habituales(informe)),
        "bajadas_habituales": _bajadas_habituales(informe),
        "avisos": list(informe.avisos) + avisos_config + _avisos_con_coche(informe),
        "datos_json": json_para_html(_datos(informe, ids, vistas, pesos, reglas_vida)),
    }
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(_entorno(informe.cestas.con_coche).get_template("plantilla.html.j2").render(**contexto),
                    encoding="utf-8")
    return ruta
