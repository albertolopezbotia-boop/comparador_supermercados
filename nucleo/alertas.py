"""Alertas de precio a partir del histórico: bajadas, mínimos y subidas notables.

Solo cuentan precios de lineal (nunca el de socio). Todo es puro: recibe el historial
ya leído y el reloj, y devuelve las alertas del artículo.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

BAJADA_PCT = 10.0
SUBIDA_PCT = 15.0
DIAS_MINIMOS = 6
SEMANAS_MINIMO = 8
REGISTROS_MINIMOS = 3


@dataclass(frozen=True)
class Alerta:
    tienda: str
    id_tienda: str
    tipo: Literal["bajada", "minimo", "subida"]
    precio: float
    precio_anterior: float
    variacion_pct: float  # negativo si baja
    en_oferta: bool


def _fecha(valor) -> datetime:
    return valor if isinstance(valor, datetime) else datetime.fromisoformat(valor)


def _por_dia(historial, hasta_dia) -> list[tuple[datetime, float, bool]]:
    """Un registro por día (el último), solo de días anteriores a `hasta_dia`, ascendente."""
    dias: dict = {}
    for fecha, precio, oferta in sorted(((_fecha(f), p, o) for f, p, o in historial),
                                        key=lambda r: r[0]):
        if fecha.date() < hasta_dia:
            dias[fecha.date()] = (fecha, precio, oferta)
    return list(dias.values())


def semanas_minimo(ajustes: dict | None) -> int:
    """Semanas de historial mínimas (y ventana de consulta) según `ajustes["alertas"]`."""
    cfg = (ajustes or {}).get("alertas", {})
    return int(cfg.get("semanas_minimo", SEMANAS_MINIMO))


def detectar(historial, precio_hoy: float, ahora: datetime, ajustes: dict, *,
             tienda: str = "", id_tienda: str = "",
             en_oferta_hoy: bool = False) -> list[Alerta]:
    """Alertas de un artículo. `historial` = [(fecha, precio_lineal, en_oferta)].

    Los registros del propio día de `ahora` se ignoran (son los de la ejecución actual).
    Umbrales en `ajustes["alertas"]` (bajada_pct, subida_pct, dias_minimos,
    semanas_minimo, registros_minimos).
    """
    cfg = ajustes.get("alertas", {}) if ajustes else {}
    bajada_pct = float(cfg.get("bajada_pct", BAJADA_PCT))
    subida_pct = float(cfg.get("subida_pct", SUBIDA_PCT))
    dias_min = int(cfg.get("dias_minimos", DIAS_MINIMOS))
    semanas = semanas_minimo(ajustes)
    registros_min = int(cfg.get("registros_minimos", REGISTROS_MINIMOS))

    previos = _por_dia(historial, ahora.date())
    alertas: list[Alerta] = []

    def crear(tipo, anterior) -> Alerta:
        pct = round((precio_hoy - anterior) / anterior * 100, 2)
        return Alerta(tienda, id_tienda, tipo, precio_hoy, anterior, pct, en_oferta_hoy)

    referencia = next((p for f, p, _ in reversed(previos)
                       if (ahora.date() - f.date()).days >= dias_min), None)
    if referencia is not None and referencia > 0:
        pct = (precio_hoy - referencia) / referencia * 100
        if round(pct, 6) <= -bajada_pct:
            alertas.append(crear("bajada", referencia))
        elif round(pct, 6) >= subida_pct:
            alertas.append(crear("subida", referencia))

    ventana = [p for f, p, _ in previos if f >= ahora - timedelta(weeks=semanas)]
    if len(ventana) + 1 >= registros_min and ventana:
        minimo = min(ventana)
        if precio_hoy < minimo and minimo > 0:
            alertas.append(crear("minimo", minimo))
    return alertas


# --- Bajadas de los productos habituales --------------------------------------------------

MAX_NOMBRADAS = 3
MAX_CARACTERES_AVISO = 120


@dataclass(frozen=True)
class Bajada:
    producto: str  # nombre en lista.csv
    producto_id: int
    tienda: str
    articulo: str
    precio: float
    precio_anterior: float
    variacion_pct: float
    ahorro: float  # euros que se ahorran esta semana: (anterior - hoy) x envases
    en_oferta: bool


def _tiendas_con_cesta(informe, incluir_con_coche: bool) -> set[str]:
    coche = set(informe.cestas.con_coche)
    return {t for t in informe.cestas.por_tienda if incluir_con_coche or t not in coche}


def _candidatos_habituales(informe, incluir_con_coche: bool):
    """(producto, opción) de los productos habituales en tiendas con cesta completa."""
    tiendas = _tiendas_con_cesta(informe, incluir_con_coche)
    productos = {p.id: p for p in informe.productos if p.comprar and not p.en_casa}
    for o in informe.opciones:
        p = productos.get(o.producto_id)
        if p is not None and o.tipo == "normal" and o.tienda in tiendas:
            yield p, o


def claves_habituales(informe, incluir_con_coche: bool = False) -> set[tuple[str, str]]:
    """(tienda, id_tienda) de los artículos candidatos de los productos habituales."""
    return {(o.tienda, o.articulo.id_tienda)
            for _, o in _candidatos_habituales(informe, incluir_con_coche)}


def resumen_habituales(informe, maximo: int | None = None, *,
                       incluir_con_coche: bool = False) -> list[Bajada]:
    """Bajadas de lineal de los productos habituales, de más a menos ahorro.

    Habituales: productos de la lista que se compran (ni «en casa» ni sin comprar).
    Cuentan los candidatos «normales» de las tiendas con cesta completa (no Lidl solo
    ofertas; no las «con coche» salvo `incluir_con_coche`). Un producto aparece una vez,
    con su mejor bajada. Orden: euros ahorrados (anterior - hoy) x envases y, a igualdad, mayor %.
    """
    mejores: dict[int, Bajada] = {}
    for p, o in _candidatos_habituales(informe, incluir_con_coche):
        for a in informe.alertas.get((o.tienda, o.articulo.id_tienda), []):
            if a.tipo != "bajada":
                continue
            ahorro = round((a.precio_anterior - a.precio) * o.coste.envases, 2)
            b = Bajada(p.producto, p.id, o.tienda, o.articulo.nombre, a.precio,
                       a.precio_anterior, a.variacion_pct, ahorro, a.en_oferta)
            actual = mejores.get(p.id)
            if actual is None or _orden(b) < _orden(actual):
                mejores[p.id] = b
    ordenadas = sorted(mejores.values(), key=_orden)
    return ordenadas if maximo is None else ordenadas[:maximo]


def _orden(b: Bajada) -> tuple[float, float]:
    return (-b.ahorro, b.variacion_pct)


def _detalle(b: Bajada) -> str:
    return f"{b.producto} −{round(abs(b.variacion_pct))} % ({b.tienda.capitalize()})"


def frase_bajadas(bajadas: list[Bajada], maximo_caracteres: int = MAX_CARACTERES_AVISO) -> str:
    """«Bajadas: Tomate −12 % (Dia), Huevos −8 % (Condis) y 2 más»; vacío sin bajadas.

    Nombra hasta tres y reduce los nombrados hasta que cabe en `maximo_caracteres`.
    """
    if not bajadas:
        return ""
    for n in range(min(MAX_NOMBRADAS, len(bajadas)), 0, -1):
        texto = "Bajadas: " + ", ".join(_detalle(b) for b in bajadas[:n])
        resto = len(bajadas) - n
        if resto:
            texto += f" y {resto} más"
        if len(texto) <= maximo_caracteres:
            return texto
    # Ni siquiera cabe una: se acorta el nombre en el último espacio y se conserva el resto.
    b = bajadas[0]
    resto = len(bajadas) - 1
    cola = f" −{round(abs(b.variacion_pct))} % ({b.tienda.capitalize()})"
    if resto:
        cola += f" y {resto} más"
    sitio = max(maximo_caracteres - len("Bajadas: ") - len(cola) - 1, 1)
    nombre = b.producto[:sitio]
    if len(b.producto) > sitio and " " in nombre:
        nombre = nombre.rsplit(" ", 1)[0]
    return "Bajadas: " + nombre.rstrip() + "…" + cola
