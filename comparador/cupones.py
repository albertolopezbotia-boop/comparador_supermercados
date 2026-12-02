"""Cupones y descuentos que Alberto apunta a mano en cupones.csv (los que no se leen solos)."""

import csv
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

EJEMPLO = Path(__file__).resolve().parent.parent / "cupones.ejemplo.csv"
TIENDAS = ("dia", "lidl", "condis", "mercadona")
TIPOS = ("porcentaje", "euros_unidad", "nxm", "segunda_pct", "importe_fijo")
CABECERA = "tienda,producto,articulo,tipo,valor,minimo,desde,hasta,socio,notas"
OBLIGATORIAS = ("tienda", "producto", "tipo", "valor")
_EJEMPLOS = (
    "# Una fila por cupón. Las líneas que empiezan por # no cuentan. Fechas: dd/mm/aaaa.",
    "# tienda: dia | lidl | condis | mercadona. tipo: porcentaje | euros_unidad | nxm | segunda_pct | importe_fijo",
    "# lidl,Tomate,,porcentaje,20,,01/12/2026,31/12/2026,si,Lidl Plus",
    "# condis,Huevos,,euros_unidad,1,2,,,no,1 € menos por cada docena si llevas 2",
    "# dia,,,importe_fijo,3,30,,31/12/2026,no,vale de 3 € al gastar 30 €",
)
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


def _norm(texto: str | None) -> str:
    t = unicodedata.normalize("NFKD", (texto or "").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]", " ", t)).strip()


def _numero(texto: str) -> float:
    return float(texto.strip().rstrip("%").strip().replace(",", "."))


def crear_si_falta(ruta: Path, ejemplo: Path = EJEMPLO) -> bool:
    """Crea cupones.csv copiando cupones.ejemplo.csv (o la cabecera y ejemplos incorporados)."""
    ruta = Path(ruta)
    if ruta.exists():
        return False
    try:
        texto = Path(ejemplo).read_text(encoding="utf-8")
    except OSError:
        texto = "\n".join([CABECERA, *_EJEMPLOS]) + "\n"
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(texto, encoding="utf-8")
    except OSError:
        return False
    return True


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


def cargar_cupones(ruta: Path) -> tuple[list[Cupon], list[str]]:
    """(cupones válidos, avisos). Una fila mala avisa con su línea y no impide leer las demás."""
    ruta = Path(ruta)
    if not ruta.exists():
        return [], []
    nombre = ruta.name
    try:
        lineas = ruta.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        return [], [f"No se pudo leer {nombre}: {exc}"]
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
    if cupon.producto and _norm(cupon.producto) != _norm(producto):
        return False
    if cupon.articulo:
        return _norm(cupon.articulo) in _norm(f"{nombre_articulo} {marca or ''}")
    return True
