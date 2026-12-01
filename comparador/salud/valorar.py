"""Valoración saludable por ingredientes (docs/diseno.md, apartado 6.3)."""

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import yaml

from comparador.emparejar import categoria_excluida
from comparador.modelo import Articulo, ProductoLista

RUTA_DEFECTO = Path(__file__).resolve().parent.parent.parent / "config" / "penalizaciones.yaml"

Nivel = Literal["verde", "ambar", "rojo", "sin_datos"]


@dataclass
class Valoracion:
    puntuacion: float | None
    nivel: Nivel
    motivos: list[str] = field(default_factory=list)


@dataclass
class Categoria:
    clave: str
    peso: float
    motivo: str
    # (variante o None, patrón compilado)
    frases: list[tuple[str | None, re.Pattern]]
    excepto: list[re.Pattern]
    codigos: list[tuple[int, int]]
    con_variantes: bool
    excepto_despues: re.Pattern | None = None
    solo_si_integral_esperado: bool = False


@dataclass
class Reglas:
    categorias: list[Categoria]
    umbral_verde: float
    umbral_ambar: float
    peso_ingredientes: float
    maximo_ingredientes: int
    motivo_ingredientes: str
    secciones_frescas: set[str]
    elaborados: list[re.Pattern]
    negacion_continua: list[re.Pattern] = field(default_factory=list)


def _norm(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def _patron(frase: str) -> re.Pattern:
    """Frase normalizada -> regex con límites de palabra; «*» = cualquier terminación."""
    partes = [re.escape(p).replace(r"\*", "[a-z]*") for p in _norm(frase).split()]
    return re.compile(r"(?<![a-z0-9])" + r"\s+".join(partes) + r"(?![a-z0-9])")


def _rango(texto: str) -> tuple[int, int]:
    a, _, b = str(texto).partition("-")
    return int(a), int(b or a)


def _despues(frases: list[str]) -> re.Pattern | None:
    """Patrón de lo que, justo tras la coincidencia, la anula («azúcares naturales»)."""
    if not frases:
        return None
    alt = "|".join(r"\s+".join(re.escape(p) for p in _norm(f).split()) for f in frases)
    return re.compile(rf"[\s(]*(?:{alt})(?![a-z0-9])")


def cargar_reglas(ruta: Path) -> Reglas:
    d = yaml.safe_load(Path(ruta).read_text(encoding="utf-8"))
    cats = []
    for clave, c in d["categorias"].items():
        frases = [(None, _patron(p)) for p in c.get("palabras", [])]
        for variante, lista in (c.get("variantes") or {}).items():
            frases += [(variante, _patron(p)) for p in lista]
        cats.append(Categoria(
            clave=clave, peso=c["peso"], motivo=c["motivo"], frases=frases,
            excepto=[_patron(p) for p in c.get("excepto", [])],
            codigos=[_rango(r) for r in c.get("codigos", [])],
            con_variantes=bool(c.get("variantes")),
            excepto_despues=_despues(c.get("excepto_despues", [])),
            solo_si_integral_esperado=bool(c.get("solo_si_integral_esperado", False)),
        ))
    im = d["ingredientes_max"]
    return Reglas(
        categorias=cats,
        umbral_verde=d["niveles"]["verde"], umbral_ambar=d["niveles"]["ambar"],
        peso_ingredientes=im["peso"], maximo_ingredientes=im["maximo"],
        motivo_ingredientes=im["motivo"],
        secciones_frescas={_norm(s).strip() for s in d["secciones_frescas"]},
        elaborados=[_patron(p) for p in d["elaborados"]],
        negacion_continua=[_patron(p) for p in d.get("negacion_continua", [])],
    )


_PORCENTAJE = re.compile(r"\d+(?:[.,]\d+)?\s*%")
_CODIGO_E = re.compile(r"(?<![a-z0-9])(?<!vitamina )e\s?(\d{3})[a-z]?(?![a-z0-9])")
# «sin», «libre de», «no contiene»... niegan lo que sigue (ver _zonas_negadas).
_NEGACION = re.compile(r"(?<![a-z])(?:sin|libre de|no contiene|no lleva)(?![a-z])")
_FIN_FRASE = re.compile(r"[.;]")
_SEPARADOR = re.compile(r",|(?<![a-z])(?:ni|y|o)(?![a-z])")


def _limpiar(texto: str) -> str:
    t = _PORCENTAJE.sub(" ", _norm(texto))
    t = t.replace("-", " ")
    t = re.sub(r"[^a-z0-9,;:.()\s]", " ", t)
    return re.sub(r"\s+", " ", t)


def _contar_ingredientes(t: str) -> int:
    t = re.sub(r"^\s*ingredientes\s*:", "", t)
    nivel, actual, n = 0, "", 0
    for c in t:
        if c == "(":
            nivel += 1
        elif c == ")":
            nivel = max(0, nivel - 1)
        if nivel == 0 and c in ",;":
            n += bool(actual.strip(" .:"))
            actual = ""
        else:
            actual += c
    return n + bool(actual.strip(" .:"))


def _segmento(t: str, ini: int, fin: int) -> str:
    """Trozo del ingrediente (hasta separadores) que contiene la coincidencia."""
    a = max(t.rfind(s, 0, ini) for s in ",;(")
    cortes = [i for i in (t.find(s, fin) for s in ",;()") if i != -1]
    return t[a + 1:(min(cortes) if cortes else len(t))]


def _zonas_negadas(t: str, reglas: "Reglas") -> list[tuple[int, int]]:
    """Zonas anuladas por «sin», «no contiene»...: el elemento siguiente y, tras él, los
    elementos separados por coma, «ni», «y» u «o» mientras sean palabras genéricas de
    `negacion_continua` («colorantes», «gluten»...). Un ingrediente concreto detiene la
    negación y se evalúa con normalidad."""
    zonas = []
    for m in _NEGACION.finditer(t):
        fin = _FIN_FRASE.search(t, m.end())
        limite = fin.start() if fin else len(t)
        ini = m.end()
        for sep in list(_SEPARADOR.finditer(t, ini, limite)) + [None]:
            fin_item = sep.start() if sep else limite
            if ini == m.end() or any(p.search(t, ini, fin_item) for p in reglas.negacion_continua):
                zonas.append((ini, fin_item))
            else:
                break
            if sep is None:
                break
            ini = sep.end()
    return zonas


def _negado(pos: int, negados: list[tuple[int, int]]) -> bool:
    return any(a <= pos < b for a, b in negados)


def _detectar(cat: Categoria, t: str, negados: list[tuple[int, int]]) -> list[str | None]:
    """Variantes (None si no tiene) encontradas en el texto, en orden de configuración."""
    halladas: list[str | None] = []
    for variante, pat in cat.frases:
        for m in pat.finditer(t):
            if _negado(m.start(), negados):
                continue
            if cat.excepto_despues and cat.excepto_despues.match(t, m.end()):
                continue
            if any(e.search(_segmento(t, m.start(), m.end())) for e in cat.excepto):
                continue
            if variante not in halladas:
                halladas.append(variante)
            break
    return halladas


def valorar(ingredientes: str | None, fresco: bool, reglas: Reglas,
            esperado_integral: bool = False) -> Valoracion:
    if not ingredientes or not ingredientes.strip():
        if fresco:
            return Valoracion(10, "verde", [])
        return Valoracion(None, "sin_datos", [])
    t = _limpiar(ingredientes)
    negados = _zonas_negadas(t, reglas)
    codigos = {int(m.group(1)) for m in _CODIGO_E.finditer(t)
               if not _negado(m.start(), negados)}
    puntos, motivos = 10.0, []
    asignados: set[int] = set()
    for cat in reglas.categorias:
        if cat.solo_si_integral_esperado and not esperado_integral:
            continue
        halladas = _detectar(cat, t, negados)
        propios = {c for c in codigos - asignados if any(a <= c <= b for a, b in cat.codigos)}
        asignados |= propios
        if not halladas and not propios:
            continue
        puntos -= cat.peso
        variantes = [v for v in halladas if v]
        motivos.append(f"{cat.motivo} ({', '.join(variantes)})" if variantes else cat.motivo)
    if _contar_ingredientes(t) > reglas.maximo_ingredientes:
        puntos -= reglas.peso_ingredientes
        motivos.append(reglas.motivo_ingredientes)
    puntos = max(0.0, puntos)
    if puntos >= reglas.umbral_verde:
        nivel = "verde"
    elif puntos >= reglas.umbral_ambar:
        nivel = "ambar"
    else:
        nivel = "rojo"
    return Valoracion(puntos, nivel, motivos)


_reglas_defecto: Reglas | None = None


def es_fresco(articulo: Articulo, producto: ProductoLista, reglas: Reglas | None = None) -> bool:
    """Sección fresca y nombre del artículo sin señales de elaboración."""
    global _reglas_defecto
    if reglas is None:
        if _reglas_defecto is None:
            _reglas_defecto = cargar_reglas(RUTA_DEFECTO)
        reglas = _reglas_defecto
    if _norm(producto.seccion).strip() not in reglas.secciones_frescas:
        return False
    if categoria_excluida(articulo.categoria):  # un refresco o un gel nunca es «fresco»
        return False
    nombre = _norm(articulo.nombre)
    return not any(p.search(nombre) for p in reglas.elaborados)
