"""Traducción tolerante de respuestas JSON a DTO (PoC, no producción).

Los formatos reales de ReefAPI y Superfudis están POR VALIDAR: la documentación pública
no los detalla del todo. El traductor busca los campos por nombres alternativos y NO
inventa ninguno: lo que no encuentra queda a None; el artículo sin id, nombre o precio
se descarta y se cuenta.
"""

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation

from smart_shopping.domain.productos import RE_EAN
from smart_shopping.integrations.contrato import RespuestaInvalida
from smart_shopping.integrations.dto import (
    ObservacionPrecio, Origen, ProductoObservado, ProductoProveedor, TipoPrecio,
)

_LISTAS = ("results", "products", "items", "data", "hits")
_ID = ("id", "product_id", "sku", "code", "external_id")
_NOMBRE = ("name", "display_name", "title", "nombre")
_PRECIO = ("price", "current_price", "unit_price", "precio")
_FORMATO = ("size", "format", "packaging", "unit_size")


@dataclass
class Traduccion:
    productos: list[ProductoObservado] = field(default_factory=list)
    descartados: int = 0
    campos: set[str] = field(default_factory=set)  # solo nombres de campo, nunca valores
    con_ean: int = 0
    zona_respetada: bool | None = None  # None = no verificable
    creditos_cobrados: int | None = None
    meta_credits_crudo: object = None


def _primero(d: dict, claves):
    for k in claves:
        if d.get(k) is not None:
            return d[k]
    return None


def extraer_items(cuerpo) -> list[dict]:
    if isinstance(cuerpo, list):
        return [x for x in cuerpo if isinstance(x, dict)]
    if not isinstance(cuerpo, dict):
        raise RespuestaInvalida("forma de respuesta no reconocida")
    for k in _LISTAS:
        v = cuerpo.get(k)
        if isinstance(v, list):
            return [x for x in v if isinstance(x, dict)]
        if isinstance(v, dict):
            try:
                return extraer_items(v)
            except RespuestaInvalida:
                if _primero(v, _ID) is not None:  # ficha de un solo producto
                    return [v]
    raise RespuestaInvalida("no se encontró una lista de productos en la respuesta")


def _decimal(v) -> Decimal | None:
    if isinstance(v, dict):
        v = _primero(v, ("amount", "value", "current", "price"))
    if v is None or isinstance(v, bool):
        return None
    try:
        d = Decimal(str(v))
    except InvalidOperation:
        return None
    return d if d.is_finite() and d >= 0 else None


def leer_meta(cuerpo, traduccion: Traduccion) -> None:
    meta = cuerpo.get("meta") if isinstance(cuerpo, dict) else None
    if not isinstance(meta, dict) or "credits" not in meta:
        return
    c = meta["credits"]
    traduccion.meta_credits_crudo = c
    if isinstance(c, dict):  # un entero suelto es ambiguo (¿coste o saldo?): por validar
        coste = _primero(c, ("charged", "cost", "used", "consumed"))
        if isinstance(coste, int) and not isinstance(coste, bool) and coste >= 0:
            traduccion.creditos_cobrados = coste


def traducir_items(cuerpo, *, proveedor: str, tienda: str | None, zona: str | None,
                   ahora: datetime, referencia: str | None = None) -> Traduccion:
    """`tienda=None`: la tienda se toma de cada artículo (campo store/supermarket/tienda)."""
    t = Traduccion()
    leer_meta(cuerpo, t)
    for it in extraer_items(cuerpo):
        t.campos.update(it)
        id_ = _primero(it, _ID)
        nombre = _primero(it, _NOMBRE)
        precio = _decimal(_primero(it, _PRECIO))
        tienda_it = tienda or _primero(it, ("store", "supermarket", "tienda"))
        if (id_ is None or not isinstance(nombre, str) or precio is None
                or not isinstance(tienda_it, str) or not tienda_it.strip()):
            t.descartados += 1
            continue
        ean = _primero(it, ("ean", "gtin"))
        ean = str(ean) if ean is not None and RE_EAN.fullmatch(str(ean)) else None
        marca = it.get("brand") if isinstance(it.get("brand"), str) else None
        formato = _primero(it, _FORMATO)
        formato = formato if isinstance(formato, str) and formato.strip() else None
        try:
            prod = ProductoProveedor(proveedor, str(id_), nombre, ean=ean,
                                     marca=marca or None, formato=formato)
        except ValueError:  # formato que el dominio no interpreta: se guarda sin él
            prod = ProductoProveedor(proveedor, str(id_), nombre, ean=ean, marca=marca or None)
        original = _decimal(it.get("original_price"))
        tipo = TipoPrecio.OFERTA if original is not None and original > precio else TipoPrecio.LINEAL
        promo = it.get("promotion")
        moneda = it.get("currency") if isinstance(it.get("currency"), str) else "EUR"  # supuesto
        try:
            obs = ObservacionPrecio(proveedor, str(id_), tienda_it, zona, precio, moneda, tipo,
                                    ahora, promocion=promo if isinstance(promo, str) and promo.strip() else None,
                                    origen=Origen(proveedor, referencia))
            t.productos.append(ProductoObservado(prod, obs))
        except (ValueError, TypeError):
            t.descartados += 1
            continue
        t.con_ean += ean is not None
    return t
