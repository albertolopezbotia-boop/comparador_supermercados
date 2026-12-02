"""Total de la cesta frente a semanas anteriores: comparación, frase y minigráfica SVG."""

from dataclasses import dataclass
from datetime import date

DIAS_MINIMOS = 6  # solo se compara con un total de hace al menos seis días
MAXIMO_PUNTOS = 8  # semanas que dibuja la minigráfica (contando la de hoy)
Anterior = tuple[str, float, int]  # (fecha aaaa-mm-dd, total, productos_incluidos)


@dataclass(frozen=True)
class Comparacion:
    dif: float  # total de hoy menos el de referencia
    dias: int  # días hasta el total de referencia
    distintos: int  # diferencia en el número de productos incluidos (0 si es el mismo)


def _eur(x: float) -> str:
    return f"{x:.2f}".replace(".", ",") + " €"


def comparar(total: float, productos: int, fecha: str, anteriores: list[Anterior]) -> Comparacion | None:
    """Compara con el total más reciente de hace `DIAS_MINIMOS` días o más.

    `anteriores` va del más reciente al más antiguo. Devuelve None sin referencia.
    """
    hoy = date.fromisoformat(fecha[:10])
    for f, t, n in anteriores:
        dias = (hoy - date.fromisoformat(f[:10])).days
        if dias >= DIAS_MINIMOS:
            return Comparacion(round(total - t, 2), dias, abs(productos - n))
    return None


def frase(c: Comparacion) -> str:
    """«+3,20 € que la semana pasada», «−1,10 € que hace 3 semanas» o «Igual que ...»."""
    semanas = max(1, round(c.dias / 7))
    cuando = "la semana pasada" if semanas == 1 else f"hace {semanas} semanas"
    if c.dif == 0:
        texto = f"Igual que {cuando}"
    else:
        signo = "+" if c.dif > 0 else "−"
        texto = f"{signo}{_eur(abs(c.dif))} que {cuando}"
    if c.distintos:
        texto += f" (con {c.distintos} producto{'s' if c.distintos != 1 else ''} distinto{'s' if c.distintos != 1 else ''})"
    return texto


def serie(total: float, fecha: str, anteriores: list[Anterior]) -> list[float]:
    """Totales de más antiguo a más reciente, terminando en el de hoy.

    Un punto por semana: se saltan los totales a menos de `DIAS_MINIMOS` días del punto
    anterior (el primero es el de la referencia de `comparar`). Máximo `MAXIMO_PUNTOS`.
    """
    previos = []
    ultima = date.fromisoformat(fecha[:10])
    for f, t, _ in anteriores:
        dia = date.fromisoformat(f[:10])
        if (ultima - dia).days >= DIAS_MINIMOS:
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
    return (f'<svg class="spark" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ancho} {alto}" '
            f'width="{ancho}" height="{alto}" role="img" aria-label="Total de las últimas semanas">'
            f'<polyline points="{linea}" fill="none" stroke="var(--navmut)" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round"/>'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="var(--onnav)"/></svg>')
