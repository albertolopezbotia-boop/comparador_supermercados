"""Lectura de la lista de la compra (lista.csv) y normalización de cantidades."""

import csv
import re
import unicodedata
from dataclasses import replace
from pathlib import Path

from comparador.costes import CONTENEDORES
from comparador.modelo import Cantidad, ProductoLista

_PESO_VOLUMEN = {"g": ("g", 1), "kg": ("g", 1000), "ml": ("ml", 1), "l": ("ml", 1000)}
_PIEZAS = {"ud", "pieza", "cabeza", "manojo"}
_GRAMOS_CUCHARADA = 15
_FRACCIONES = {"½": 0.5, "¼": 0.25, "¾": 0.75, "⅓": 1 / 3, "⅔": 2 / 3}


EJEMPLO = Path(__file__).resolve().parent.parent / "lista.ejemplo.csv"


def crear_lista_si_falta(ruta: Path, ejemplo: Path = EJEMPLO) -> bool:
    """Crea lista.csv copiando lista.ejemplo.csv si no existe; True si la ha creado."""
    ruta = Path(ruta)
    if ruta.exists():
        return False
    try:
        ruta.write_text(Path(ejemplo).read_text(encoding="utf-8"), encoding="utf-8")
    except OSError:
        return False
    return True


def cargar_pesos(ruta: Path) -> dict[str, float]:
    """Lee pesos_medios.csv (producto,gramos) con claves en minúsculas."""
    with open(ruta, newline="", encoding="utf-8-sig") as f:
        return {
            fila["producto"].strip().lower(): float(fila["gramos"])
            for fila in csv.DictReader(f)
        }


def _numero(texto: str) -> float:
    t = texto.strip().lstrip("~").strip()
    if "-" in t:  # rango: se usa el máximo
        t = t.split("-")[-1].strip()
    if t in _FRACCIONES:
        return _FRACCIONES[t]
    return float(t.replace(",", "."))


def _buscar_peso(producto: str, pesos: dict[str, float], prefijo: str = "") -> float | None:
    """Peso de la clave más larga que sea prefijo del producto por palabras completas."""
    palabras = producto.strip().lower().split()
    for n in range(len(palabras), 0, -1):
        peso = pesos.get(prefijo + " ".join(palabras[:n]))
        if peso is not None:
            return peso
    return None


def interpretar_cantidad(
    texto_cantidad: str, unidad: str, producto: str, pesos: dict[str, float]
) -> Cantidad:
    """Convierte cantidad y unidad de la lista a g, ml o ud."""
    if not texto_cantidad.strip():
        return Cantidad(0, "ud")
    valor = _numero(texto_cantidad)
    u = unidad.strip().lower() or "ud"
    if u in _PESO_VOLUMEN:
        base, factor = _PESO_VOLUMEN[u]
        return Cantidad(valor * factor, base)
    if u in CONTENEDORES:
        return Cantidad(valor, "ud")
    if u == "cucharada":
        return Cantidad(valor * _GRAMOS_CUCHARADA, "g")
    if u == "loncha":
        peso = _buscar_peso(producto, pesos, "loncha de ")
        if peso is None:
            peso = _buscar_peso(producto, pesos)
        return Cantidad(valor * peso, "g") if peso is not None else Cantidad(valor, "ud")
    if u in _PIEZAS:
        peso = _buscar_peso(producto, pesos)
        return Cantidad(valor * peso, "g") if peso is not None else Cantidad(valor, "ud")
    raise ValueError(f"Unidad desconocida: {unidad!r} (producto {producto!r})")


def leer_lista(ruta: Path, pesos: dict[str, float],
               avisos: list[str] | None = None) -> list[ProductoLista]:
    """Lee lista.csv; los ids son correlativos desde 1.

    Si se pasa `avisos`, se añaden ahí los valores de `en_casa` que no son si/no (se tratan como no).
    """
    productos = []
    with open(ruta, newline="", encoding="utf-8-sig") as f:
        for i, fila in enumerate(csv.DictReader(f), start=1):
            nombre = fila["producto"].strip()
            comprar = (fila.get("comprar") or "si").strip().lower() != "no"
            en_casa = (fila.get("en_casa") or "").strip().lower()
            if avisos is not None and en_casa not in ("", "si", "sí", "no"):
                avisos.append(f"lista.csv: «{nombre}» tiene en_casa = «{en_casa}» (se esperaba si o no); "
                              "se trata como no.")
            productos.append(
                ProductoLista(
                    id=i,
                    producto=nombre,
                    cantidad=interpretar_cantidad(
                        fila.get("cantidad") or "", fila.get("unidad") or "", nombre, pesos
                    ),
                    seccion=(fila.get("seccion") or "").strip(),
                    alternativa_tm7=(fila.get("alternativa_tm7") or "").strip() or None,
                    comprar=comprar,
                    notas=(fila.get("notas") or "").strip(),
                    unidad_lista=(fila.get("unidad") or "").strip().lower(),
                    en_casa=en_casa in ("si", "sí"),
                )
            )
    return productos


def _clave(nombre: str) -> str:
    """Nombre sin mayúsculas, tildes ni espacios sobrantes."""
    sin = unicodedata.normalize("NFD", nombre.strip().lower())
    return " ".join("".join(c for c in sin if not unicodedata.combining(c)).split())


def marcar_en_casa(
    productos: list[ProductoLista], nombres: list[str]
) -> tuple[list[ProductoLista], list[str]]:
    """Marca como «en casa» los productos con esos nombres (sin mayúsculas ni tildes).

    Devuelve (lista nueva, nombres que no coinciden con ningún producto).
    """
    pedidos = {_clave(n): n.strip() for n in nombres if n.strip()}
    conocidos = {_clave(p.producto) for p in productos}
    nuevos = [replace(p, en_casa=True) if _clave(p.producto) in pedidos else p
              for p in productos]
    return nuevos, [n for k, n in pedidos.items() if k not in conocidos]
