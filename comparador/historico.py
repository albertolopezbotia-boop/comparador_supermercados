"""Total de la cesta frente a semanas anteriores: comparación, frase y minigráfica SVG."""

from dataclasses import dataclass
from datetime import date

DIAS_MINIMOS = 6  # solo se compara con un total de hace al menos seis días
MAXIMO_PUNTOS = 8  # semanas que dibuja la minigráfica (contando la de hoy)
Anterior = tuple[str, float, str, bool]  # (fecha aaaa-mm-dd, total, ids de productos, fiable)


@dataclass(frozen=True)
class Comparacion:
    dif: float  # total de hoy menos el de referencia
    dias: int  # días hasta el total de referencia
    distintos: int  # productos que están en una cesta y no en la otra
    disponible: bool = True  # False si la ejecución de hoy no es fiable (faltan tiendas)


def ids_texto(ids) -> str:
    """Ids de producto ordenados y sin repetir, como «1,3,7»."""
    return ",".join(str(i) for i in sorted(set(ids)))


def _conjunto(ids: str) -> set[str]:
    return {i for i in ids.split(",") if i}


def _eur(x: float) -> str:
    return f"{x:.2f}".replace(".", ",") + " €"


def _referencia(fecha: str, anteriores: list[Anterior]) -> Anterior | None:
    hoy = date.fromisoformat(fecha[:10])
    for fila in anteriores:
        if fila[3] and (hoy - date.fromisoformat(fila[0][:10])).days >= DIAS_MINIMOS:
            return fila
    return None


def comparar(total: float, ids_hoy: str, fecha: str, anteriores: list[Anterior],
             fiable: bool = True) -> Comparacion | None:
    """Compara con el total fiable más reciente de hace `DIAS_MINIMOS` días o más.

    `anteriores` va del más reciente al más antiguo; las filas no fiables se ignoran.
    Sin referencia devuelve None. Si hoy no es fiable, no hay cifra (`disponible=False`).
    """
    ref = _referencia(fecha, anteriores)
    if ref is None:
        return None
    dias = (date.fromisoformat(fecha[:10]) - date.fromisoformat(ref[0][:10])).days
    if not fiable:
        return Comparacion(0.0, dias, 0, disponible=False)
    antes = _conjunto(ref[2])
    distintos = len(_conjunto(ids_hoy) ^ antes) if antes else 0
    return Comparacion(round(total - ref[1], 2), dias, distintos)


def frase(c: Comparacion) -> str:
    """«+3,20 € que la semana pasada», «−1,10 € que hace 3 semanas» o «Igual que ...»."""
    if not c.disponible:
        return "(comparación no disponible: hoy faltan tiendas)"
    semanas = max(1, round(c.dias / 7))
    cuando = "la semana pasada" if semanas == 1 else f"hace {semanas} semanas"
    if c.dif == 0:
        texto = f"Igual que {cuando}"
    else:
        signo = "+" if c.dif > 0 else "−"
        texto = f"{signo}{_eur(abs(c.dif))} que {cuando}"
    if c.distintos:
        plural = "s" if c.distintos != 1 else ""
        texto += f" (con {c.distintos} producto{plural} distinto{plural})"
    return texto


def serie(total: float, fecha: str, anteriores: list[Anterior]) -> list[float]:
    """Totales de más antiguo a más reciente, terminando en el de hoy.

    Un punto por semana y solo de ejecuciones fiables: se saltan los totales a menos de
    `DIAS_MINIMOS` días del punto anterior (el primero es el de la referencia de `comparar`).
    Máximo `MAXIMO_PUNTOS` contando hoy.
    """
    previos = []
    ultima = date.fromisoformat(fecha[:10])
    for f, t, _, fiable in anteriores:
        dia = date.fromisoformat(f[:10])
        if fiable and (ultima - dia).days >= DIAS_MINIMOS:
            previos.append(t)
            ultima = dia
        if len(previos) == MAXIMO_PUNTOS - 1:
            break
    return previos[::-1] + [total]


def sparkline(valores: list[float], ancho: int = 96, alto: int = 28) -> str:
    """SVG en línea (sin librerías) con los colores de los tokens de la página; vacío con < 2 puntos."""
    if len(valores) < 2:
        return ""
    margen = 3
    minimo, maximo = min(valores), max(valores)
    rango = (maximo - minimo) or 1.0
    paso = (ancho - 2 * margen) / (len(valores) - 1)
    puntos = [(margen + i * paso, margen + (alto - 2 * margen) * (1 - (v - minimo) / rango))
              for i, v in enumerate(valores)]
    if maximo == minimo:  # línea plana, a media altura
        puntos = [(x, alto / 2) for x, _ in puntos]
    linea = " ".join(f"{x:.1f},{y:.1f}" for x, y in puntos)
    x, y = puntos[-1]
    etiqueta = f"Total de las últimas semanas: de {_eur(valores[0])} a {_eur(valores[-1])}"
    return (f'<svg class="spark" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ancho} {alto}" '
            f'width="{ancho}" height="{alto}" role="img" aria-label="{etiqueta}">'
            f'<polyline points="{linea}" fill="none" stroke="var(--navmut)" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round"/>'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="var(--onnav)"/></svg>')
