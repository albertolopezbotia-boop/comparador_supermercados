"""Adaptador de cupones: lee y crea `cupones.csv` en disco; la lógica vive en `smart_shopping.personal.cupones`."""

from pathlib import Path

from smart_shopping.personal.cupones import *  # noqa: F401,F403
from smart_shopping.personal.cupones import CABECERA, normalizar_nombre, cupones_desde_texto  # noqa: F401

EJEMPLO = Path(__file__).resolve().parent.parent / "cupones.ejemplo.csv"
_EJEMPLOS = (
    "# Una fila por cupón. Las líneas que empiezan por # no cuentan. Fechas: dd/mm/aaaa.",
    "# tienda: dia | lidl | condis | mercadona. tipo: porcentaje | euros_unidad | nxm | segunda_pct | importe_fijo",
    "# lidl,Tomate,,porcentaje,20,,01/12/2026,31/12/2026,si,Lidl Plus",
    "# condis,Huevos,,euros_unidad,1,2,,,no,1 € menos por cada docena si llevas 2",
    "# dia,,,importe_fijo,3,30,,31/12/2026,no,vale de 3 € al gastar 30 €",
)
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


def cargar_cupones(ruta: Path):
    """(cupones válidos, avisos). Una fila mala avisa con su línea y no impide leer las demás."""
    ruta = Path(ruta)
    if not ruta.exists():
        return [], []
    try:
        texto = ruta.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        return [], [f"No se pudo leer {ruta.name}: {exc}"]
    return cupones_desde_texto(texto, ruta.name)
