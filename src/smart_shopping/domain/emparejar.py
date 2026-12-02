"""Emparejamiento de productos de la lista con artículos de las tiendas.

Algoritmo por palabras: se normaliza, se quitan formatos y palabras vacías y se
comparan las palabras del producto con las del artículo (con plurales). La
primera palabra del producto (el «núcleo») debe aparecer en el artículo.
"""

import re
import unicodedata
from dataclasses import dataclass, field

from rapidfuzz import fuzz

from smart_shopping.domain.formatos import precio_base
from smart_shopping.domain.modelo import Articulo, ProductoLista

_DEFECTOS = {
    "umbral": 60.0,
    "umbral_revisar": 100.0,
    "fuzzy": 88.0,
    "penalizacion_excluyente": 50.0,
    "bonus_categoria": 5.0,
    "tope_conector_tras_nucleo": 70.0,
    "maximo_candidatos": 8.0,
}
_IGNORADAS_DEFECTO = ["muy", "maduro", "madura", "maduros", "maduras"]
_VACIAS = {"de", "del", "la", "el", "los", "las", "y", "en", "al", "a"}
_ARTICULOS = {"la", "el", "los", "las", "a"}
_LISTADO = {"y", "e"}  # «coco y lemon»; la «/» entre letras se trata igual
_CONECTORES = {"con", "de", "del", "sabor", "al"} | _LISTADO
_UNIDADES = r"(?:kg|g|gr|mg|l|lt|ml|cl|ud|uds|unidad|unidades|pack|x)"
_FORMATO = re.compile(rf"(?<!\w)\d+(?:[.,]\d+)?\s*{_UNIDADES}(?!\w)|(?<!\w)\d+(?:[.,]\d+)?(?!\w)")


def normalizar(texto: str) -> str:
    """Minúsculas, sin acentos, sin símbolos y con espacios colapsados."""
    t = unicodedata.normalize("NFKD", texto.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[^a-z0-9\s.,]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _palabras(texto: str) -> list[str]:
    """Palabras normalizadas, sin pesos ni formatos (conserva palabras vacías)."""
    texto = re.sub(r"(?<=[^\W\d])/(?=[^\W\d])", " y ", texto)
    t = _FORMATO.sub(" ", normalizar(texto))
    return re.sub(r"[.,]", " ", t).split()


def _formas(p: str) -> set[str]:
    """Formas posibles del singular de una palabra (limones -> limon, nueces -> nuez)."""
    formas = {p}
    if len(p) > 3:
        if p.endswith("ces"):
            formas.add(p[:-3] + "z")
        if p.endswith("es"):
            formas.add(p[:-2])
            formas.add(p[:-1])
        elif p.endswith("s"):
            formas.add(p[:-1])
    return formas


def _raiz(p: str) -> str:
    for fin in ("as", "os", "es", "a", "o", "s"):
        if p.endswith(fin) and len(p) > len(fin) + 2:
            return p[: -len(fin)]
    return p


@dataclass(frozen=True)
class ReglasEmparejamiento:
    """Reglas ya cargadas (de `sinonimos.yaml` u otra fuente); el núcleo no lee ficheros."""

    sinonimos: dict[str, list[str]] = field(default_factory=dict)
    excluyentes: list[list[str]] = field(default_factory=list)
    parametros: dict[str, float] = field(default_factory=lambda: dict(_DEFECTOS))
    tipos: frozenset[str] = frozenset()  # sustantivos de tipo de producto (yogur, queso...)
    presentaciones: frozenset[str] = frozenset()  # brotes, lomos...: «brotes de espinaca» es espinaca
    categorias_excluidas: dict[str, list[list[str]]] = field(default_factory=dict)
    ignoradas: frozenset[str] = frozenset(_IGNORADAS_DEFECTO)
    adjetivos_variedad: frozenset[str] = frozenset()


def construir_reglas(datos: dict | None) -> ReglasEmparejamiento:
    """Reglas a partir del diccionario con la estructura de `sinonimos.yaml`."""
    datos = datos or {}
    params = {**_DEFECTOS, **(datos.get("emparejamiento") or {})}
    lista_ignoradas = (datos.get("emparejamiento") or {}).get(
        "palabras_ignoradas", _IGNORADAS_DEFECTO)
    palabras_de = lambda clave: frozenset(
        p for e in datos.get(clave) or [] for p in _palabras(str(e)))
    return ReglasEmparejamiento(
        sinonimos={
            " ".join(_palabras(k)): [" ".join(_palabras(v)) for v in vs]
            for k, vs in (datos.get("sinonimos") or {}).items()
        },
        excluyentes=[[_raiz(p) for p in _palabras(e)] for e in datos.get("excluyentes") or []],
        parametros={k: float(v) for k, v in params.items() if k in _DEFECTOS},
        tipos=palabras_de("tipos_producto"),
        presentaciones=palabras_de("presentaciones"),
        categorias_excluidas={
            " ".join(_palabras(str(seccion))) or "*": [_palabras(str(e)) for e in palabras]
            for seccion, palabras in (datos.get("categorias_excluidas") or {}).items()
        },
        ignoradas=frozenset(p for e in lista_ignoradas for p in _palabras(str(e))),
        adjetivos_variedad=palabras_de("adjetivos_variedad"),
    )


def _contiene_frase(tokens: list[str], frase: list[str]) -> bool:
    n = len(frase)
    return bool(frase) and any(
        all(_formas(tokens[i + k]) & _formas(frase[k]) for k in range(n))
        for i in range(len(tokens) - n + 1)
    )


def categoria_excluida(reglas: ReglasEmparejamiento, categoria: str | None,
                       seccion: str | None = None, producto: str = "") -> bool:
    """La categoría de la tienda delata otro tipo de artículo (bebida, droguería, hogar...).

    Con `seccion` se aplican las palabras de «*» y de esa sección; sin ella, las de todas
    (para saber si algo no es un alimento fresco). Una palabra que el propio producto
    de la lista lleve no descarta («Zumo de naranja» con categoría «Zumos»).
    """
    if not categoria:
        return False
    config = reglas.categorias_excluidas
    if seccion is None:
        listas = [f for fs in config.values() for f in fs]
    else:
        clave = " ".join(_palabras(seccion))
        listas = config.get("*", []) + config.get(clave, [])
    tokens = _palabras(categoria)
    del_producto = _palabras(producto)
    return any(
        _contiene_frase(tokens, frase) and not _contiene_frase(del_producto, frase)
        for frase in listas
    )


def _tipo_inicial_ajeno(reglas: ReglasEmparejamiento, ptoks: list[str], palabras: list[str],
                        fuzzy: float) -> bool:
    """«Tortitas de arroz»: el artículo empieza por un tipo de producto que no es el pedido.

    «Queso parmesano» (el producto justo después del tipo) sí vale.
    """
    contenido = [i for i, w in enumerate(palabras) if w not in _VACIAS]
    if not contenido:
        return False
    primera = palabras[contenido[0]]
    if not (_formas(primera) & reglas.tipos) or _mejor(primera, ptoks, fuzzy):
        return False
    siguiente = palabras[contenido[0] + 1 : contenido[0] + 2]
    return not (siguiente and _mejor(siguiente[0], ptoks, fuzzy))


def _variantes(reglas: ReglasEmparejamiento, producto: str) -> list[tuple[list[str], bool, list[str]]]:
    """(palabras clave, usa sinónimo, todas las palabras) del producto y de sus versiones con sinónimos."""
    texto = " ".join(_palabras(producto))
    # «Merluza o dorada»: cada lado es una alternativa completa (como en la búsqueda)
    partes = [t for t in re.split(r"\s+o\s+", texto) if t]
    variantes: list[tuple[str, bool]] = [(texto, False)]
    if len(partes) > 1:
        # un lado de una sola palabra («pimiento rojo o verde») hereda el núcleo del otro;
        # los que siguen sueltos («merluza o dorada») valen, pero para revisar
        largas = [t for t in partes if len(t.split()) > 1]
        cabeza = largas[0].split()[0] if largas else ""
        adjetivos = reglas.adjetivos_variedad
        variantes = []
        for t in partes:
            if len(t.split()) > 1:
                variantes.append((t, False))
            elif cabeza and partes[0] != t and _formas(t) & adjetivos:  # «rojo o verde»
                variantes.append((f"{cabeza} {t}", False))
            else:
                variantes.append((t, True))
    sinonimos = reglas.sinonimos
    for parte, _ in list(variantes):
        for clave, alternativas in sinonimos.items():
            if clave and re.search(rf"\b{re.escape(clave)}\b", parte):
                variantes += [(re.sub(rf"\b{re.escape(clave)}\b", alt, parte), True)
                              for alt in alternativas]
    return [
        ([p for p in v.split() if p not in _VACIAS and p not in reglas.ignoradas], sinonimo, v.split())
        for v, sinonimo in variantes
    ]


def _coincide(a: str, b: str, fuzzy: float) -> int:
    """2 = exacta (con plurales), 1 = aproximada por erratas, 0 = no coincide."""
    if _formas(a) & _formas(b):
        return 2
    return 1 if fuzz.ratio(a, b) >= fuzzy else 0


def _mejor(palabra: str, otras: list[str], fuzzy: float) -> int:
    return max((_coincide(palabra, o, fuzzy) for o in otras), default=0)


def _es_ingrediente(reglas: ReglasEmparejamiento, ptoks: list[str], palabras: list[str], fuzzy: float) -> bool:
    """El producto aparece solo como ingrediente («arroz con leche», «puré de patata»)."""
    for i, w in enumerate(palabras):
        es_conector = w in _CONECTORES or (w == "a" and palabras[i + 1 : i + 2] == ["la"])
        if not es_conector or i == 0 or _formas(palabras[i - 1]) & reglas.presentaciones:
            continue
        j = i + 1
        while j < len(palabras) and palabras[j] in _ARTICULOS:
            j += 1
        if j >= len(palabras):
            continue
        if (
            _mejor(palabras[i - 1], ptoks, fuzzy)
            or not _mejor(palabras[j], ptoks, fuzzy)
            or _mejor(ptoks[0], palabras[:i], fuzzy)
        ):
            continue
        return True
    return False


def _conector_tras_nucleo(ptoks: list[str], palabras: list[str], fuzzy: float) -> bool:
    """«Café con leche»: tras el núcleo y un conector vienen palabras ajenas al producto."""
    for i, w in enumerate(palabras):
        es_conector = w in _CONECTORES or (w == "a" and palabras[i + 1 : i + 2] == ["la"])
        if not es_conector or i == 0 or not _mejor(ptoks[0], palabras[:i], fuzzy):
            continue
        j = i + 1
        while j < len(palabras) and palabras[j] in _ARTICULOS:
            j += 1
        if j < len(palabras) and not _mejor(palabras[j], ptoks, fuzzy):
            return True
    return False


def _mezcla(reglas: ReglasEmparejamiento, ptoks: list[str], palabras: list[str], fuzzy: float) -> bool:
    """«Coco y lemon», «arroz y coco»: el producto es uno de los dos lados de una mezcla."""
    for i, w in enumerate(palabras):
        if w not in _LISTADO or i == 0:
            continue
        j = i + 1
        while j < len(palabras) and palabras[j] in _ARTICULOS:
            j += 1
        if j >= len(palabras):
            continue
        antes, despues = _mejor(palabras[i - 1], ptoks, fuzzy), _mejor(palabras[j], ptoks, fuzzy)
        if bool(antes) != bool(despues) and not _variantes_del_nucleo(reglas, ptoks, palabras, i, fuzzy):
            return True
    return False


def _variantes_del_nucleo(reglas: ReglasEmparejamiento, ptoks: list[str], palabras: list[str],
                          i: int, fuzzy: float) -> bool:
    """«Pimientos rojos y verdes»: el núcleo va antes y «y» une dos adjetivos de variedad
    (colores, lista `adjetivos_variedad`); «Leche entera y nata» no es una variante."""
    j = i + 1
    while j < len(palabras) and palabras[j] in _ARTICULOS:
        j += 1
    adjetivos = reglas.adjetivos_variedad
    return (i >= 2 and j < len(palabras) and bool(_mejor(palabras[i - 2], ptoks[:1], fuzzy))
            and bool(_formas(palabras[i - 1]) & adjetivos)
            and bool(_formas(palabras[j]) & adjetivos))


def sinonimos_de_busqueda(reglas: ReglasEmparejamiento, termino: str) -> list[str]:
    """Versiones del término con el primer sinónimo de la clave que lo encabeza («Cuscús
    integral» -> [«cous cous integral»]; «Harina de avena» no cambia); sirven para
    reintentar una búsqueda sin resultados."""
    texto = " ".join(_palabras(termino))
    res: list[str] = []
    for clave, alternativas in reglas.sinonimos.items():
        if clave and alternativas and (texto == clave or texto.startswith(clave + " ")):
            nuevo = alternativas[0] + texto[len(clave):]
            if nuevo != texto and nuevo not in res:
                res.append(nuevo)
    return res


_PORCENTAJE = re.compile(r"(\d+(?:[.,]\d+)?)\s*%")


def _falta_porcentaje(producto: str, articulo: str) -> bool:
    """El producto pide «0 %» y el artículo no lo dice: puede ser la versión equivocada."""
    pedidos = {m.replace(",", ".") for m in _PORCENTAJE.findall(producto)}
    dados = {m.replace(",", ".") for m in _PORCENTAJE.findall(articulo)}
    return bool(pedidos - dados)


def _porcentaje_ajeno(producto: str, articulo: str) -> bool:
    """El artículo trae un porcentaje que no es del producto ni 0 % ni 100 % («pechuga 95 %»)."""
    pedidos = {m.replace(",", ".") for m in _PORCENTAJE.findall(producto)}
    dados = {m.replace(",", ".") for m in _PORCENTAJE.findall(articulo)}
    return any(float(d) not in (0.0, 100.0) for d in dados - pedidos)


def _variantes_juntas(reglas: ReglasEmparejamiento, ptoks: list[str], palabras: list[str], fuzzy: float) -> bool:
    """El artículo une varias variantes del producto con «y» («Pimientos rojos y verdes»)."""
    return any(
        w in _LISTADO and i > 1 and _variantes_del_nucleo(reglas, ptoks, palabras, i, fuzzy)
        for i, w in enumerate(palabras)
    )


def _fruta_congelada(producto: ProductoLista, articulo: Articulo) -> bool:
    """Fruta o verdura congelada pedida como fresca: vale, pero para revisar."""
    if " ".join(_palabras(producto.seccion)) != "verdura y fruta":
        return False
    congelado = lambda t: any(w.startswith("congelad") for w in _palabras(t or ""))
    return congelado(f"{articulo.categoria or ''} {articulo.nombre}") and not congelado(producto.producto)


def _penalizacion(
    reglas: ReglasEmparejamiento, prod_palabras: list[str], art_palabras: list[str], ptoks: list[str], fuzzy: float
) -> float:
    prod_raices = [_raiz(p) for p in prod_palabras]
    art_raices = [_raiz(p) for p in art_palabras]
    total = 0.0
    for exc in reglas.excluyentes:
        n = len(exc)
        if not exc or any(prod_raices[i : i + n] == exc for i in range(len(prod_raices))):
            continue
        for k in range(len(art_raices) - n + 1):
            if art_raices[k : k + n] != exc:
                continue
            # «naranjas de zumo»: el producto precede a «de» y el excluyente lo califica
            if k >= 2 and art_palabras[k - 1] == "de" and _mejor(art_palabras[k - 2], ptoks, fuzzy):
                continue
            total += reglas.parametros["penalizacion_excluyente"]
            break
    return total


def _evaluar(reglas: ReglasEmparejamiento, producto: ProductoLista,
             articulo: Articulo) -> tuple[float, bool]:
    """Devuelve (puntuación, aproximada): aproximada si hubo sinónimo o erratas."""
    p = reglas.parametros
    fuzzy = p["fuzzy"]
    art_palabras = _palabras(articulo.nombre)
    art_toks = [w for w in art_palabras if w not in _VACIAS]
    if categoria_excluida(reglas, articulo.categoria, producto.seccion, producto.producto):
        return 0.0, False
    mejor, aprox_mejor = 0.0, False
    for ptoks, sinonimo, prod_palabras in _variantes(reglas, producto.producto):
        if not ptoks or not art_toks:
            continue
        niveles = [_mejor(t, art_toks, fuzzy) for t in ptoks]
        if (
            niveles[0] == 0
            or _es_ingrediente(reglas, ptoks, art_palabras, fuzzy)
            or _mezcla(reglas, ptoks, art_palabras, fuzzy)
            or _tipo_inicial_ajeno(reglas, ptoks, art_palabras, fuzzy)
            or _porcentaje_ajeno(producto.producto, articulo.nombre)
        ):
            continue
        cobertura = sum(1 for n in niveles if n) / len(ptoks)
        score = 100.0 * cobertura - _penalizacion(reglas, prod_palabras, art_palabras, ptoks, fuzzy)
        if cobertura == 1 and articulo.categoria:
            cat = normalizar(articulo.categoria)
            if any(t[:5] in cat for t in ptoks if len(t) > 3):
                score += p["bonus_categoria"]
        score = max(0.0, min(100.0, score))
        if _falta_porcentaje(producto.producto, articulo.nombre):
            score = min(score, p["tope_conector_tras_nucleo"])
        if _conector_tras_nucleo(ptoks, art_palabras, fuzzy):
            score = min(score, p["tope_conector_tras_nucleo"])
        if _variantes_juntas(reglas, ptoks, art_palabras, fuzzy) or _fruta_congelada(producto, articulo):
            score = min(score, p["tope_conector_tras_nucleo"])
        if score > mejor:
            mejor, aprox_mejor = score, sinonimo or 1 in niveles
    return mejor, aprox_mejor


def puntuar(reglas: ReglasEmparejamiento, producto: ProductoLista,
            articulo: Articulo) -> float:
    """Puntuación 0-100 de lo bien que el artículo corresponde al producto."""
    return _evaluar(reglas, producto, articulo)[0]


_RE_PIEZAS = re.compile(r"(?<![\w.,+])(\d+)\s*(?:unidades|unidad|uds?|unid)\b", re.IGNORECASE)


def _piezas(articulo: Articulo) -> float:
    """Número de piezas del envase (0 si no consta): su contenido en ud o «12 unidades» del nombre."""
    c = articulo.contenido
    if c is not None and c.unidad == "ud" and c.valor > 0:
        return c.valor
    m = _RE_PIEZAS.search(articulo.nombre)
    return float(m.group(1)) if m and int(m.group(1)) > 0 else 0.0


def candidatos(
    reglas: ReglasEmparejamiento,
    producto: ProductoLista,
    articulos: list[Articulo],
    umbral: float | None = None,
    maximo: int | None = None,
) -> list[tuple[Articulo, float, bool]]:
    """Mejores artículos (artículo, puntuación, revisar), de mayor a menor puntuación.

    `umbral` por defecto sale de `emparejamiento.umbral` (60) y `maximo` de
    `emparejamiento.maximo_candidatos` (8). Revisar si la puntuación es menor que
    `umbral_revisar` o hubo sinónimo/erratas. Los de puntuación completa
    (>= `umbral_revisar`) van antes y entre ellos, por precio comparable (así el
    recorte no deja fuera al más barato); el resto, por puntuación y luego precio.
    """
    p = reglas.parametros
    umbral = p["umbral"] if umbral is None else umbral
    maximo = int(p["maximo_candidatos"]) if maximo is None else maximo
    evaluados = [(a, *_evaluar(reglas, producto, a)) for a in articulos]
    validos = [(a, s, ap) for a, s, ap in evaluados if s >= umbral and s > 0]
    unidades = {a.contenido.unidad if a.contenido else None for a, _, _ in validos}
    por_unidad = (len(unidades) == 1 and None not in unidades
                  and all(a.contenido.valor > 0 for a, _, _ in validos))
    # necesidad en piezas y todos los envases con su recuento: precio por pieza
    por_pieza = (not por_unidad and producto.cantidad.unidad == "ud" and bool(validos)
                 and all(_piezas(a) for a, _, _ in validos))

    def precio(a: Articulo) -> float:
        if por_pieza:
            return a.precio / _piezas(a)
        return precio_base(a)[0] if por_unidad else a.precio

    def clave(x: tuple[Articulo, float, bool]) -> tuple:
        a, s, _ = x
        if s >= p["umbral_revisar"]:
            return (0, precio(a), 0.0)
        return (1, -s, precio(a))

    validos.sort(key=clave)  # estable: el empate conserva el orden de entrada
    return [(a, s, s < p["umbral_revisar"] or ap) for a, s, ap in validos[:maximo]]
