"""Adaptador reversible entre `Articulo` y (`Product`, `PriceObservation`, `ProductMatch`).

Paso 2 de la migración del Hito 2 (docs/hito2/diseno_producto_observacion.md). Nada del flujo
actual lo usa todavía: `Articulo` sigue siendo el tipo del prototipo.

Supuestos de migración (D8), solo cuando el dato falta y siempre registrados en `supuestos`:
- moneda EUR: `Articulo` no tiene moneda (`moneda_eur_asumida`);
- zona horaria Europe/Madrid para fechas sin zona (`zona_horaria_asumida`);
- fecha sin hora («2026-12-01»): se usa la medianoche local (`fecha_sin_hora`).
Una fecha con zona no se toca. Una fecha ilegible, ambigua o inexistente por el cambio de hora
falla con ValueError en lugar de inventarse un instante.
"""

import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone, tzinfo
from decimal import Decimal

from smart_shopping.domain.modelo import Articulo
from smart_shopping.domain.productos import (
    DecisionEmparejamiento, PriceObservation, Product, ProductMatch, ReferenciaProducto, TipoPrecio,
)

MONEDA_MIGRACION = "EUR"
ZONA_MIGRACION = "Europe/Madrid"
PREFIJO_PROVEEDOR = "prototipo:"
MOTIVO_HEURISTICA = "puntuación de la heurística actual de emparejar (experimental)"
_PRIMER_ANIO_UE = 1996  # las reglas de horario de verano de la UE son las actuales desde 1996


# --- Europe/Madrid sin depender de tzdata (no está instalado en Windows) ---

def _ultimo_domingo(anio: int, mes: int) -> date:
    d = date(anio, mes, 31)
    return d - timedelta(days=(d.weekday() + 1) % 7)


class _MadridUE(tzinfo):
    """CET/CEST con las reglas de la UE: del último domingo de marzo al último de octubre,
    a las 01:00 UTC. Válido desde 1996."""

    def _limites_utc(self, anio: int) -> tuple[datetime, datetime]:
        h = timedelta(hours=1)
        inicio = datetime.combine(_ultimo_domingo(anio, 3), datetime.min.time()) + h
        fin = datetime.combine(_ultimo_domingo(anio, 10), datetime.min.time()) + h
        return inicio, fin

    def _en_verano_local(self, dt: datetime) -> bool:
        inicio, fin = self._limites_utc(dt.year)
        local = dt.replace(tzinfo=None)
        if local < inicio + timedelta(hours=1):  # 02:00 hora local (CET) del cambio de marzo
            return False
        fin_local = fin + timedelta(hours=2)  # 03:00 CEST = 02:00 CET (octubre)
        if local >= fin_local:
            return False
        if local >= fin_local - timedelta(hours=1):  # hora repetida: fold decide
            return dt.fold == 0
        return True

    def utcoffset(self, dt):
        return timedelta(hours=2) if self._en_verano_local(dt) else timedelta(hours=1)

    def dst(self, dt):
        return timedelta(hours=1) if self._en_verano_local(dt) else timedelta(0)

    def tzname(self, dt):
        return "CEST" if self._en_verano_local(dt) else "CET"

    def fromutc(self, dt):
        u = dt.replace(tzinfo=None)
        inicio, fin = self._limites_utc(u.year)
        if inicio <= u < fin:
            return (u + timedelta(hours=2)).replace(tzinfo=self)
        local = (u + timedelta(hours=1)).replace(tzinfo=self)
        if fin <= u < fin + timedelta(hours=1):
            local = local.replace(fold=1)
        return local


_MADRID = _MadridUE()


def madrid_ue() -> tzinfo:
    return _MADRID


def madrid_a_aware(naive: datetime) -> datetime:
    """Hora local de Madrid -> datetime con zona. ValueError si es ambigua o no existe."""
    if naive.tzinfo is not None:
        raise ValueError("se esperaba una fecha sin zona")
    if naive.year < _PRIMER_ANIO_UE:
        raise ValueError(f"fecha anterior a {_PRIMER_ANIO_UE}: reglas horarias no soportadas")
    a = naive.replace(tzinfo=_MADRID, fold=0)
    if a.utcoffset() != naive.replace(tzinfo=_MADRID, fold=1).utcoffset():
        raise ValueError(f"fecha ambigua por el cambio de hora: {naive.isoformat()}")
    if a.astimezone(timezone.utc).astimezone(_MADRID).replace(tzinfo=None) != naive:
        raise ValueError(f"fecha inexistente por el cambio de hora: {naive.isoformat()}")
    return a


# --- adaptador ---

@dataclass(frozen=True)
class Descomposicion:
    """Resultado de separar un `Articulo`.

    `observaciones[0]` es la principal (el `precio` del artículo); después, como mucho una `SOCIO`
    y una `POR_UNIDAD_MEDIDA` (de `precio_unidad_base`). `fecha_original` es el texto de `fecha`
    tal cual, para que la vuelta sea exacta.
    """
    producto: Product
    observaciones: tuple[PriceObservation, ...]
    fecha_original: str
    supuestos: tuple[str, ...]
    match: ProductMatch | None = None

    def a_articulo(self) -> Articulo:
        return a_articulo(self.producto, self.observaciones, fecha_original=self.fecha_original)


def _interpretar_fecha(texto: str) -> tuple[datetime, tuple[str, ...]]:
    if not isinstance(texto, str):
        raise ValueError(f"fecha no válida: {texto!r}")
    try:
        solo_dia = date.fromisoformat(texto)
    except ValueError:
        solo_dia = None
    try:
        dt = datetime.fromisoformat(texto)
    except ValueError:
        raise ValueError(f"fecha no ISO 8601: {texto!r}") from None
    if solo_dia is not None:
        return madrid_a_aware(dt), ("fecha_sin_hora", "zona_horaria_asumida")
    if dt.tzinfo is None or dt.utcoffset() is None:
        return madrid_a_aware(dt), ("zona_horaria_asumida",)
    return dt, ()


def _a_decimal(nombre: str, valor) -> Decimal:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        raise TypeError(f"{nombre} debe ser numérico")
    if isinstance(valor, float) and not math.isfinite(valor):
        raise ValueError(f"{nombre} no es finito")
    # repr() da la representación más corta que reproduce el float: float(Decimal(repr(x))) == x.
    return Decimal(repr(valor))


def _o_none(texto: str | None) -> str | None:
    return texto if texto else None


def a_producto_y_observacion(a: Articulo, *, producto_lista_id: int | None = None,
                             puntuacion: float | None = None,
                             revisar: bool | None = None) -> Descomposicion:
    """`Articulo` -> producto + observaciones (+ `ProductMatch` si se da la puntuación)."""
    dados = (producto_lista_id is not None, puntuacion is not None, revisar is not None)
    if any(dados) and not all(dados):
        raise ValueError("producto_lista_id, puntuacion y revisar van juntos")
    observado_en, supuestos = _interpretar_fecha(a.fecha)
    producto = Product(
        id=f"{a.tienda}:{a.id_tienda}", retailer=a.tienda, id_externo=a.id_tienda, nombre=a.nombre,
        marca=_o_none(a.marca), formato=a.contenido, formato_texto=_o_none(a.formato),
        al_peso=a.al_peso, ean=_o_none(a.ean), url=_o_none(a.url), categoria=_o_none(a.categoria))
    comunes = dict(product_ref=producto.ref, retailer=a.tienda, moneda=MONEDA_MIGRACION,
                   observado_en=observado_en, proveedor=PREFIJO_PROVEEDOR + a.tienda,
                   referencia_origen=_o_none(a.url), disponible=a.disponible)
    if a.en_oferta:
        tipo = TipoPrecio.OFERTA
    elif a.al_peso:
        tipo = TipoPrecio.POR_UNIDAD_MEDIDA  # el precio es €/kg
    else:
        tipo = TipoPrecio.LINEAL
    observaciones = [PriceObservation(precio=_a_decimal("precio", a.precio), tipo_precio=tipo,
                                      promocion=_o_none(a.texto_oferta), **comunes)]
    if a.precio_socio is not None:
        observaciones.append(PriceObservation(
            precio=_a_decimal("precio_socio", a.precio_socio), tipo_precio=TipoPrecio.SOCIO,
            **comunes))
    if a.precio_unidad_base is not None:
        observaciones.append(PriceObservation(
            precio=_a_decimal("precio_unidad_base", a.precio_unidad_base),
            tipo_precio=TipoPrecio.POR_UNIDAD_MEDIDA, **comunes))
    match = None
    if all(dados):
        match = ProductMatch(
            producto_lista_id=producto_lista_id, product_ref=producto.ref, puntuacion=puntuacion,
            motivo=MOTIVO_HEURISTICA,
            decision=DecisionEmparejamiento.REVISAR if revisar else DecisionEmparejamiento.ACEPTADA)
    return Descomposicion(producto, tuple(observaciones),
                          a.fecha, supuestos + ("moneda_eur_asumida",), match)


def _exigir_representable(producto: Product, principal: PriceObservation, resto) -> None:
    """Rechaza (sin descartar en silencio) lo que `Articulo` no puede representar.

    La ida escribe `proveedor = "prototipo:<tienda>"` y `referencia_origen = url`; esos valores
    (o None) se aceptan porque se reconstruyen. Cualquier otro valor, y zona o valido_hasta, no.
    """
    for o in (principal, *resto):
        if o.moneda != MONEDA_MIGRACION:
            raise ValueError(f"moneda {o.moneda!r} no representable en Articulo (solo {MONEDA_MIGRACION})")
        if o.zona is not None:
            raise ValueError("zona no representable en Articulo")
        if o.valido_hasta is not None:
            raise ValueError("valido_hasta no representable en Articulo")
        if o.proveedor not in (None, PREFIJO_PROVEEDOR + producto.retailer):
            raise ValueError("proveedor no representable en Articulo")
        if o.referencia_origen not in (None, producto.url):
            raise ValueError("referencia_origen no representable en Articulo")
    for o in resto:
        if o.promocion is not None:
            raise ValueError("promocion no representable en una observación SOCIO o POR_UNIDAD_MEDIDA")
        if o.observado_en != principal.observado_en:
            raise ValueError("observado_en distinto del de la observación principal")
        if o.disponible != principal.disponible:
            raise ValueError("disponible distinto del de la observación principal")


def a_articulo(producto: Product, observaciones, *, fecha_original: str | None = None) -> Articulo:
    """Vuelta: producto + observaciones -> `Articulo`. Falla si algo no encaja."""
    observaciones = tuple(observaciones)
    if not observaciones:
        raise ValueError("hace falta al menos la observación principal")
    principal, resto = observaciones[0], observaciones[1:]
    if principal.tipo_precio not in (TipoPrecio.LINEAL, TipoPrecio.OFERTA,
                                     TipoPrecio.POR_UNIDAD_MEDIDA):
        raise ValueError(f"la observación principal no puede ser {principal.tipo_precio.name}")
    socio = base = None
    for o in resto:
        if o.tipo_precio is TipoPrecio.SOCIO and socio is None:
            socio = o
        elif o.tipo_precio is TipoPrecio.POR_UNIDAD_MEDIDA and base is None:
            base = o
        else:
            raise ValueError(f"observación no representable en Articulo: {o.tipo_precio.name}")
    for o in observaciones:
        if o.product_ref != producto.ref:
            raise ValueError("una observación es de otro producto")
    _exigir_representable(producto, principal, resto)
    if principal.disponible is None:
        raise ValueError("la observación no dice si hay disponibilidad (Articulo la exige)")
    if fecha_original is None:
        fecha = principal.observado_en.isoformat()
    else:
        if _interpretar_fecha(fecha_original)[0] != principal.observado_en:
            raise ValueError("fecha_original no coincide con observado_en")
        fecha = fecha_original
    return Articulo(
        tienda=producto.retailer, id_tienda=producto.id_externo, nombre=producto.nombre,
        marca=producto.marca, formato=producto.formato_texto or "", contenido=producto.formato,
        al_peso=producto.al_peso, precio=float(principal.precio),
        precio_unidad_base=float(base.precio) if base is not None else None,
        en_oferta=principal.tipo_precio is TipoPrecio.OFERTA, texto_oferta=principal.promocion,
        precio_socio=float(socio.precio) if socio is not None else None,
        disponible=principal.disponible, url=producto.url or "", categoria=producto.categoria,
        ean=producto.ean, fecha=fecha)


def a_candidato(d: Descomposicion) -> tuple[Articulo, float, bool]:
    """Vuelta al formato de `emparejar.candidatos`: (artículo, puntuación, revisar)."""
    if d.match is None or d.match.decision is None:
        raise ValueError("la descomposición no lleva ProductMatch con decisión")
    return d.a_articulo(), d.match.puntuacion, d.match.decision is DecisionEmparejamiento.REVISAR
