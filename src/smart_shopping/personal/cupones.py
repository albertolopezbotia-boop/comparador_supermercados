"""Cupones y descuentos apuntados a mano (los que no se leen solos): modelo, validación y ajuste.

Vive fuera del dominio base (`smart_shopping.domain`): el dominio solo ofrece los puntos de
extensión `AjusteCoste` (coste de un artículo) y el vale de cesta (`construir_cestas(vales=...)`).
"""

import csv
import math
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime

from smart_shopping.domain import costes as _costes
from smart_shopping.domain.costes import Coste, ResultadoAjuste, redondear
from smart_shopping.domain.modelo import Articulo, Cantidad

TIENDAS = ("dia", "lidl", "condis", "mercadona")
TIPOS = ("porcentaje", "euros_unidad", "nxm", "segunda_pct", "importe_fijo")
CABECERA = "tienda,producto,articulo,tipo,valor,minimo,desde,hasta,socio,notas"
OBLIGATORIAS = ("tienda", "producto", "tipo", "valor")
_NXM = re.compile(r"^(\d+)\s*x\s*(\d+)$", re.IGNORECASE)


@dataclass(frozen=True)
class Cupon:
    linea: int  # línea del csv (para los avisos)
    tienda: str
    producto: str  # nombre de un producto de lista.csv; vacío solo en importe_fijo
    articulo: str  # texto que debe contener el nombre (o la marca) del artículo; vacío = cualquiera
    tipo: str
    valor: float  # %, € por unidad o € del vale; en nxm, las unidades del grupo
    unidades: int = 1  # tamaño del grupo (nxm, segunda_pct)
    pago: float = 1.0  # precios completos que se pagan por grupo
    minimo: float | None = None  # unidades (tipos de unidad) o € de cesta (importe_fijo)
    desde: date | None = None
    hasta: date | None = None
    socio: bool = False
    notas: str = ""

    @property
    def descripcion(self) -> str:
        t = self.tienda.capitalize()
        p = self.producto
        extra: list[str] = []
        if self.socio:
            extra.append("con tarjeta de socio")
        if self.tipo == "porcentaje":
            cuerpo = f"{_n(self.valor)} % en {p}"
        elif self.tipo == "euros_unidad":
            cuerpo = f"{_eur(self.valor)} menos por unidad en {p}"
        elif self.tipo == "nxm":
            cuerpo = f"{self.unidades}x{_n(self.pago)} en {p}"
        elif self.tipo == "segunda_pct":
            cuerpo = f"{_n(self.valor)} % en la segunda unidad de {p}"
        else:
            cuerpo = f"vale de {_eur(self.valor)} en la cesta"
            if self.minimo:
                cuerpo += f" (al gastar {_eur(self.minimo)})"
        if self.tipo != "importe_fijo" and self.minimo:
            extra.append(f"mínimo {_n(self.minimo)} unidades")
        if self.articulo:
            extra.append(f"artículo con «{self.articulo}»")
        if self.notas:
            extra.append(self.notas)
        return f"{t}: {cuerpo}" + (f" ({', '.join(extra)})" if extra else "")


@dataclass
class EstadoCupon:
    """Qué pasó con un cupón en esta ejecución (para el bloque «Cupones manuales»)."""
    cupon: Cupon
    aplicado: bool = False
    motivo: str | None = None  # por qué no se aplicó
    articulos: list[str] = field(default_factory=list)  # «artículo (−0,60 €)» donde se aplicó
    info: bool = False  # solo informativo (Lidl no tiene cesta)


def _n(x: float) -> str:
    return (str(int(x)) if x == int(x) else f"{x:.2f}".rstrip("0")).replace(".", ",")


def _eur(x: float) -> str:
    return f"{x:.2f}".replace(".", ",") + " €"


def _fecha(d: date) -> str:
    return f"{d.day:02d}/{d.month:02d}/{d.year}"


def normalizar_nombre(texto: str | None) -> str:
    t = unicodedata.normalize("NFKD", (texto or "").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]", " ", t)).strip()


def _numero(texto: str) -> float:
    return float(texto.strip().rstrip("%").strip().replace(",", "."))


def _fecha_csv(texto: str, columna: str) -> date | None:
    if not texto:
        return None
    try:
        return datetime.strptime(texto, "%d/%m/%Y").date()
    except ValueError:
        raise ValueError(f"«{columna}» no es una fecha dd/mm/aaaa: «{texto}»") from None


def _cupon(n: int, f: dict[str, str]) -> Cupon:
    tienda = f["tienda"].lower()
    if tienda not in TIENDAS:
        raise ValueError(f"«tienda» no válida: «{f['tienda']}» (usa {', '.join(TIENDAS)})")
    tipo = f["tipo"].lower()
    if tipo not in TIPOS:
        raise ValueError(f"«tipo» no válido: «{f['tipo']}» (usa {', '.join(TIPOS)})")
    producto, articulo = f["producto"], f["articulo"]
    if tipo == "importe_fijo" and (producto or articulo):
        raise ValueError("importe_fijo es un vale sobre la cesta de la tienda: "
                         "deja «producto» y «articulo» vacíos")
    if tipo != "importe_fijo" and not producto:
        raise ValueError("falta «producto» (solo importe_fijo puede dejarlo vacío)")
    unidades, pago = 1, 1.0
    try:
        if tipo == "nxm":
            m = _NXM.match(f["valor"].strip())
            if not m:
                raise ValueError
            unidades, pago, valor = int(m.group(1)), float(m.group(2)), float(m.group(1))
            if not 1 <= pago < unidades:
                raise ValueError
        else:
            valor = _numero(f["valor"])
            if valor <= 0 or (tipo in ("porcentaje", "segunda_pct") and valor > 100):
                raise ValueError
            if tipo == "segunda_pct":
                unidades, pago = 2, 2 - valor / 100
    except ValueError:
        esperado = {"nxm": "algo como 2x1 o 3x2", "porcentaje": "un porcentaje entre 0 y 100",
                    "segunda_pct": "un porcentaje entre 0 y 100"}.get(tipo, "un número mayor que 0")
        raise ValueError(f"«valor» no válido: «{f['valor']}» (se espera {esperado})") from None
    minimo = None
    if f["minimo"]:
        try:
            minimo = _numero(f["minimo"])
            if minimo < 0:
                raise ValueError
        except ValueError:
            raise ValueError(f"«minimo» no es un número: «{f['minimo']}»") from None
    desde, hasta = _fecha_csv(f["desde"], "desde"), _fecha_csv(f["hasta"], "hasta")
    if desde and hasta and hasta < desde:
        raise ValueError("«hasta» es anterior a «desde»")
    socio = f["socio"].lower()
    if socio not in ("", "si", "sí", "no"):
        raise ValueError(f"«socio» debe ser si o no: «{f['socio']}»")
    return Cupon(n, tienda, producto, articulo, tipo, valor, unidades, pago, minimo, desde, hasta,
                 socio in ("si", "sí"), f["notas"])


def cupones_desde_texto(texto: str, nombre: str = "cupones.csv") -> tuple[list[Cupon], list[str]]:
    """(cupones válidos, avisos) a partir del texto del csv. Una fila mala avisa con su línea
    (usando `nombre` en el aviso) y no impide leer las demás."""
    lineas = texto.splitlines()
    utiles = [(i, x) for i, x in enumerate(lineas, start=1)
              if x.strip() and not x.lstrip().startswith("#")]
    if not utiles:
        return [], []
    delim = ";" if utiles[0][1].count(";") > utiles[0][1].count(",") else ","
    cabecera = [c.strip().lower() for c in next(csv.reader([utiles[0][1]], delimiter=delim))]
    faltan = [c for c in OBLIGATORIAS if c not in cabecera]
    if faltan:
        return [], [f"{nombre}, línea {utiles[0][0]}: la cabecera no tiene las columnas "
                    f"{', '.join(faltan)}; no se usa ningún cupón (cabecera esperada: {CABECERA})."]
    cupones, avisos = [], []
    for n, texto in utiles[1:]:
        fila = next(csv.reader([texto], delimiter=delim))
        f = {c: "" for c in CABECERA.split(",")}
        f.update({c: v.strip() for c, v in zip(cabecera, fila)})
        try:
            cupones.append(_cupon(n, f))
        except ValueError as exc:
            avisos.append(f"{nombre}, línea {n}: {exc}; el cupón se ignora.")
    return cupones, avisos


def motivo_no_vigente(cupon: Cupon, hoy: date) -> str | None:
    """None si el cupón vale hoy (las dos fechas son inclusivas); si no, el motivo."""
    if cupon.hasta and hoy > cupon.hasta:
        return f"caducó el {_fecha(cupon.hasta)}"
    if cupon.desde and hoy < cupon.desde:
        return f"vale desde el {_fecha(cupon.desde)}"
    return None


def casa_con(cupon: Cupon, tienda: str, producto: str, nombre_articulo: str,
             marca: str | None) -> bool:
    """El cupón es de esa tienda, de ese producto de la lista y de ese artículo."""
    if cupon.tienda != tienda:
        return False
    if cupon.producto and normalizar_nombre(cupon.producto) != normalizar_nombre(producto):
        return False
    if cupon.articulo:
        return normalizar_nombre(cupon.articulo) in normalizar_nombre(f"{nombre_articulo} {marca or ''}")
    return True


class AjusteCupon:
    """Cupón manual de producto (ya filtrado por tienda, producto y vigencia) como `AjusteCoste`."""

    def __init__(self, cupon: Cupon):
        self.cupon = cupon

    def al_peso(self, importe: float) -> ResultadoAjuste | None:
        cupon = self.cupon
        if cupon.tipo == "porcentaje":
            nuevo = redondear(importe * (1 - cupon.valor / 100))
            return ResultadoAjuste(cupon.descripcion, 1, nuevo, redondear(importe - nuevo),
                                   f"cupón manual: {cupon.descripcion}: "
                                   f"ahorras {_costes._eur(importe - nuevo)}")
        if cupon.tipo == "importe_fijo":
            return None
        return ResultadoAjuste(motivo="producto al peso: solo admite cupones en %")

    def sin_envases(self) -> ResultadoAjuste | None:
        if self.cupon.tipo == "importe_fijo":
            return None
        return ResultadoAjuste(motivo="no se puede calcular cuántos envases hacen falta")

    def sobre_envases(self, envases, importe, c, necesario, vida, importe_de) -> ResultadoAjuste | None:
        cupon = self.cupon
        if cupon.tipo == "importe_fijo":
            return None
        _eur, _num, _semanas = _costes._eur, _costes._num, _costes._semanas
        en_grupo = cupon.tipo in ("nxm", "segunda_pct")
        minimo = max(cupon.unidades if en_grupo else 1, math.ceil(cupon.minimo or 0))
        m, extra, base0, envases0 = envases, "", importe, envases
        if envases < minimo:
            if not en_grupo:
                return ResultadoAjuste(motivo=f"mínimo {minimo} unidades (la cesta lleva {envases})")
            m = minimo
            semanas = m * c / necesario.valor
            if semanas > vida:
                return ResultadoAjuste(motivo=(
                    f"{m} envases: {_semanas(semanas)} y caducan antes "
                    f"({_num(vida)} de vida útil)"))
            importe, extra = importe_de(m), f"compras {m}, {_semanas(semanas)}, "
        p = importe / m
        if cupon.tipo == "porcentaje":
            nuevo = importe * (1 - cupon.valor / 100)
        elif cupon.tipo == "euros_unidad":
            nuevo = m * max(0.0, p - cupon.valor)
        elif cupon.tipo == "nxm":
            nuevo = importe - (m // cupon.unidades) * (cupon.unidades - cupon.pago) * p
        else:
            nuevo = importe - (m // 2) * (cupon.valor / 100) * p
        nuevo = max(0.0, nuevo)
        if m > envases0:
            # compra de más: se compara con lo que costaría lo mismo sin cupón (a precio de hoy)
            mas_hoy = redondear(nuevo - base0)
            ahorro = redondear(m * base0 / envases0 - nuevo)
            if ahorro <= 0:
                return ResultadoAjuste(motivo="no rebaja nada sobre el precio actual")
            signo = "+" if mas_hoy >= 0 else "−"
            return ResultadoAjuste(cupon.descripcion, m, nuevo, ahorro, (
                f"cupón manual: {cupon.descripcion}: {extra}pagas {signo}{_eur(abs(mas_hoy))} "
                f"hoy, ahorras {_eur(ahorro)} a medio plazo"), mas_hoy)
        ahorro = redondear(importe - nuevo)
        if ahorro <= 0:
            return ResultadoAjuste(motivo="no rebaja nada sobre el precio actual")
        return ResultadoAjuste(cupon.descripcion, m, nuevo, ahorro,
                               f"cupón manual: {cupon.descripcion}: ahorras {_eur(ahorro)}")


def coste_semana(necesario: Cantidad, articulo: Articulo, vida_util_semanas: float,
                 pesos: dict | None = None, unidad_lista: str = "",
                 cupon: Cupon | None = None) -> Coste:
    """`domain.costes.coste_semana` con un cupón manual de producto opcional."""
    return _costes.coste_semana(necesario, articulo, vida_util_semanas, pesos, unidad_lista,
                                ajuste=AjusteCupon(cupon) if cupon is not None else None)
