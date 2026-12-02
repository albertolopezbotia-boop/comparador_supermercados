"""Coste de la semana de un artículo: envases enteros, sobrante y ofertas."""

import math
import re
import unicodedata
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Protocol

from smart_shopping.domain.modelo import Articulo, Cantidad
from smart_shopping.domain.ofertas import Oferta, parsear_oferta

_PIEZAS = [
    re.compile(r"(\d+)\s*x\s*\d"),
    re.compile(r"\b(?:l|lt|ml|cl|g|kg)\s*x\s*(\d+)\b"),  # «1,5 L x 6»
    re.compile(r"\bpack\s*(?:de\s*)?(\d+)\b"),  # «pack 6 botellas»
    re.compile(r"(\d+)\s*(?:unidades|uds?|unid)\b"),
]
# Palabras de la lista que designan un envase: 1 ud = 1 envase del artículo.
CONTENEDORES = {"bote", "lata", "brik", "botellín", "botellin", "tarrina", "bandeja",
                "bolsa", "paquete", "sobre", "malla"}
_DOCENA = re.compile(r"\bdocena\b")


@dataclass
class Coste:
    envases: int
    importe: float
    sobra: Cantidad | None
    oferta_aplicada: str | None
    aviso: str | None
    revisar: bool
    # Resultado de un ajuste externo opcional (hoy lo usan los cupones manuales de la capa
    # personal; el dominio solo guarda los datos, no sabe qué los produjo).
    cupon: str | None = None  # descripción del ajuste aplicado
    descuento_cupon: float = 0.0  # € que quita el ajuste
    cupon_motivo: str | None = None  # por qué un ajuste que casaba no se aplicó
    # Si el ajuste obliga a comprar unidades de más: € que se pagan de más hoy (puede ser 0);
    # entonces descuento_cupon es el ahorro a medio plazo (frente a comprar sin ajuste).
    cupon_mas_hoy: float | None = None


@dataclass(frozen=True)
class ResultadoAjuste:
    """Lo que devuelve un ajuste externo: aplicado si `descripcion` no es None; si no, `motivo`."""
    descripcion: str | None = None
    envases: int | None = None
    importe: float | None = None
    descuento: float = 0.0
    aviso: str | None = None
    mas_hoy: float | None = None
    motivo: str | None = None


class AjusteCoste(Protocol):
    """Punto de extensión de `coste_semana`: descuento externo que se compone sobre la oferta
    del estante. Devolver None significa «no hay ajuste que aplicar»."""

    def al_peso(self, importe: float) -> ResultadoAjuste | None: ...

    def sin_envases(self) -> ResultadoAjuste | None: ...

    def sobre_envases(self, envases: int, importe: float, c: float, necesario: Cantidad,
                      vida: float, importe_de) -> ResultadoAjuste | None: ...


def normalizar_texto(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def redondear(x: float) -> float:
    """Redondeo comercial a céntimos (evita 3.585 -> 3.58 por error binario)."""
    return float(Decimal(repr(round(x, 6))).quantize(Decimal("0.01"), ROUND_HALF_UP))


def _num(x: float) -> str:
    return (str(int(x)) if round(x, 1) == int(round(x, 1)) else f"{x:.1f}").replace(".", ",")


def _semanas(x: float) -> str:
    """«te dura 1 semana» / «te duran 8,8 semanas»."""
    if round(x, 1) == 1:
        return "te dura 1 semana"
    return f"te duran {_num(x)} semanas"


def _unir(*avisos: str | None) -> str | None:
    return "; ".join(a for a in avisos if a) or None


def _eur(x: float) -> str:
    return f"{x:.2f}".replace(".", ",") + " €"


def _techo(x: float) -> int:
    return math.ceil(round(x, 9))


def _piezas(articulo: Articulo) -> int | None:
    texto = normalizar_texto(f"{articulo.nombre} {articulo.formato}")
    for patron in _PIEZAS:
        if m := patron.search(texto):
            return int(m.group(1))
    return 12 if _DOCENA.search(texto) else None


def _peso_pieza(articulo: Articulo, pesos: dict) -> float | None:
    nombre = articulo.nombre.lower()
    return next((g for clave, g in pesos.items() if clave in nombre), None)


def cantidad_envase(unidad: str, articulo: Articulo, pesos: dict | None = None) -> float | None:
    """Cuánto trae un envase expresado en `unidad` (g, ml o ud); None si no se sabe."""
    c = articulo.contenido
    if c is None or c.valor <= 0:
        return None
    if c.unidad == unidad:
        return c.valor
    if unidad == "ud":
        # El pack trae g/ml pero se necesitan piezas: contar piezas; si no, 1 ud = 1 envase.
        return float(_piezas(articulo) or 1)
    if unidad == "g" and c.unidad == "ud" and pesos:
        peso = _peso_pieza(articulo, pesos)
        return c.valor * peso if peso else None
    return None


def _precio_oferta(oferta: Oferta, envases: int, precio: float) -> float:
    grupos, resto = divmod(envases, oferta.unidades)
    return grupos * oferta.pago * precio + resto * precio


def coste_semana(necesario: Cantidad, articulo: Articulo, vida_util_semanas: float,
                 pesos: dict | None = None, unidad_lista: str = "",
                 ajuste: AjusteCoste | None = None) -> Coste:
    """Coste de cubrir `necesario` con `articulo`.

    `unidad_lista` es la palabra de unidad original de la lista: si es un envase
    (bote, brik...) y el artículo viene en g/ml sin número de piezas, 1 ud = 1 envase;
    con cualquier otra (ud, pieza...) se hace lo mismo pero con revisar=True.
    `ajuste` es un descuento externo opcional (p. ej. un cupón manual de la capa personal): se
    aplica sobre el precio que deja la oferta del estante.
    """
    if articulo.al_peso:
        if necesario.unidad != "g":
            return Coste(1, redondear(articulo.precio), None, None, None, True)
        importe = redondear(necesario.valor / 1000 * articulo.precio)
        r = ajuste.al_peso(importe) if ajuste is not None else None
        if r is not None and r.descripcion is not None:
            return Coste(1, r.importe, None, None, r.aviso, False, r.descripcion, r.descuento)
        return Coste(1, importe, None, None, None, False,
                     cupon_motivo=r.motivo if r is not None else None)
    c = cantidad_envase(necesario.unidad, articulo, pesos)
    if c is None or necesario.valor <= 0:
        r = ajuste.sin_envases() if ajuste is not None else None
        return Coste(1, redondear(articulo.precio), None, None,
                     _aviso_oferta(articulo), True, cupon_motivo=r.motivo if r is not None else None)
    n = max(1, _techo(necesario.valor / c))
    aviso_uno = None
    revisar = False
    if (necesario.unidad == "ud" and articulo.contenido.unidad != "ud"
            and _piezas(articulo) is None
            and unidad_lista.strip().lower() not in CONTENEDORES):
        aviso_uno, revisar = "1 unidad = 1 envase, revisar", True
    precio = articulo.precio
    oferta = parsear_oferta(articulo.texto_oferta)
    envases, importe, aplicada, aviso = n, n * precio, None, None
    if oferta is not None:
        if oferta.tipo == "descuento_unidad":
            if oferta.descuento > precio:
                importe = 0.0
                aviso = f"Descuento mayor que el precio, revisar: «{oferta.texto}»"
                revisar = True
            else:
                importe = n * (precio - oferta.descuento)
                aplicada = oferta.texto
        elif oferta.tipo == "multiunidad":
            envases, importe, aplicada, aviso = _multiunidad(
                oferta, n, c, necesario, precio, vida_util_semanas)
        elif oferta.tipo == "desconocida":
            aviso = f"Oferta no interpretada, no se aplica: «{oferta.texto}»"
    res = (ajuste.sobre_envases(envases, importe, c, necesario, vida_util_semanas,
                                _importe_de(oferta, aplicada is not None, precio))
           if ajuste is not None else None)
    aviso_cupon = None
    desc_cupon, ahorro_cupon, motivo, mas_hoy = None, 0.0, None, None
    if res is not None and res.descripcion is not None:
        envases, importe, ahorro_cupon, aviso_cupon, mas_hoy = (
            res.envases, res.importe, res.descuento, res.aviso, res.mas_hoy)
        desc_cupon = res.descripcion
    elif res is not None:
        motivo = res.motivo
    sobra = envases * c - necesario.valor
    return Coste(
        envases, redondear(importe),
        Cantidad(round(sobra, 6), necesario.unidad) if sobra > 1e-9 else None,
        aplicada, _unir(aviso_uno, aviso, aviso_cupon), revisar,
        desc_cupon, ahorro_cupon, motivo, mas_hoy,
    )


def _importe_de(oferta: Oferta | None, activa: bool, precio: float):
    """Importe de k envases con la oferta del estante (si estaba aplicada)."""
    def importe(k: int) -> float:
        if oferta is not None and activa:
            if oferta.tipo == "multiunidad":
                return _precio_oferta(oferta, k, precio)
            if oferta.tipo == "descuento_unidad":
                return k * max(0.0, precio - oferta.descuento)
        return k * precio
    return importe


def _multiunidad(oferta, n, c, necesario, precio, vida):
    """(envases, importe, oferta_aplicada, aviso) de una promoción por unidades."""
    sin_oferta = (n, n * precio, None)
    m = max(n, oferta.unidades)
    semanas = m * c / necesario.valor
    if n < oferta.unidades and semanas > vida:
        return (*sin_oferta, (
            f"{oferta.texto}: no aplicada, {m} envases: {_semanas(semanas)} "
            f"y caducan antes ({_num(vida)} de vida útil)"))
    importe = _precio_oferta(oferta, m, precio)
    ahorro = m * precio - importe
    if m == n:  # no se compra nada de más: basta con decir cuánto se ahorra
        return (m, importe, oferta.texto, f"{oferta.texto}: ahorras {_eur(ahorro)}")
    return (m, importe, oferta.texto, (
        f"{oferta.texto}: compra {m}, {_semanas(semanas)}, ahorras {_eur(ahorro)}"))


def _aviso_oferta(articulo: Articulo) -> str | None:
    oferta = parsear_oferta(articulo.texto_oferta)
    if oferta is not None and oferta.tipo in ("multiunidad", "descuento_unidad", "desconocida"):
        return f"Oferta no aplicada (formato no interpretable): «{oferta.texto}»"
    return None


@dataclass(frozen=True)
class ReglaVida:
    palabra: str
    semanas: float
    prioridad: int
    orden: int


def reglas_vida_desde_filas(filas) -> list[ReglaVida]:
    """Reglas de vida útil desde filas con `palabra`, `semanas` y `prioridad` (ya sin comentarios)."""
    return [ReglaVida(normalizar_texto(r["palabra"].strip()), float(r["semanas"]),
                      int(r["prioridad"]), i) for i, r in enumerate(filas)]


def vida_util_para(seccion: str | None, categoria: str | None, nombre: str,
                   tabla: list[ReglaVida], defecto: float = 1.0) -> float:
    """Semanas de vida útil: primero por el nombre, luego por categoría y por sección.

    Las palabras son raíces (por inicio de palabra). Gana la regla de mayor prioridad
    y, a igual prioridad, la palabra más larga. En categoría y sección solo cuentan
    las reglas base (prioridad <= 10), porque el calificador («fresca», «UHT») va en el nombre.
    """
    for texto, solo_base in ((nombre, False), (categoria, True), (seccion, True)):
        if not texto:
            continue
        t = normalizar_texto(texto)
        casan = []
        for r in tabla:
            if solo_base and r.prioridad > 10:
                continue
            fin = r"\b" if len(r.palabra) <= 3 else ""
            if re.search(rf"\b{re.escape(r.palabra)}{fin}", t):
                casan.append(r)
        if casan:
            return max(casan, key=lambda r: (r.prioridad, len(r.palabra), -r.orden)).semanas
    return defecto
