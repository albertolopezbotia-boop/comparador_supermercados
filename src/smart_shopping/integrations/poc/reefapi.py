"""ReefAPI: peticiones y traductor (PoC, no producción).

POR VALIDAR en la primera ejecución real (la documentación pública no lo da completo):
la URL base y las rutas exactas, los nombres de los parámetros de búsqueda y la forma de las
respuestas. Se dejan en constantes para ajustarlas sin tocar la lógica. La clave se manda en
`x-api-key`.
"""

from datetime import datetime

from smart_shopping.integrations.poc.traduccion import Traduccion, leer_meta, traducir_items

PROVEEDOR = "reefapi"
VARIABLE_CLAVE = "REEFAPI_API_KEY"
BASE_URL = "https://reefapi.com"  # POR VALIDAR
LIMITE_CREDITOS = 80
SUBLIMITES = {"mercadona": 35, "alcampo": 35, "lidl": 10}
PAUSA_S = 1  # entre peticiones; una sola a la vez

# (grupo, endpoint) -> (ruta, parámetro de la consulta, coste). Rutas POR VALIDAR.
RUTAS = {
    ("mercadona", "lookup"): ("/api/mercadona/warehouse/lookup", None, 1),
    ("mercadona", "search"): ("/api/mercadona/search", "q", 1),
    ("mercadona", "detail"): ("/api/mercadona/product/detail", "id", 1),
    ("alcampo", "search"): ("/api/alcampo/search", "q", 3),
    ("alcampo", "detail"): ("/api/alcampo/product", "id", 1),
    ("lidl", "search"): ("/api/lidl/search", "q", 1),
    ("lidl", "deals"): ("/api/lidl/deals", None, 1),
}


def construir(paso, zona: str, coordenadas: tuple[str, str] | None) -> tuple[str, dict]:
    ruta, nombre, _ = RUTAS[(paso.grupo, paso.endpoint)]
    params = {}
    if nombre:
        params[nombre] = paso.valor
    if paso.grupo == "mercadona":
        params["postal_code"] = zona
    elif paso.grupo == "alcampo" and coordenadas:
        params.update(latitude=coordenadas[0], longitude=coordenadas[1], postal_code=zona)
    return ruta, params


def _zona_respetada(cuerpo, tienda: str, zona: str | None) -> bool | None:
    if not isinstance(cuerpo, dict) or zona is None:
        return None
    if tienda == "alcampo":
        if cuerpo.get("store_defaulted") is True or (
                isinstance(cuerpo.get("data"), dict) and cuerpo["data"].get("store_defaulted") is True):
            return False
    if tienda == "lidl":
        return None
    for fuente in (cuerpo, cuerpo.get("data"), cuerpo.get("meta")):
        if isinstance(fuente, dict) and fuente.get("postal_code") is not None:
            return str(fuente["postal_code"]) == zona
    return None


def traducir(cuerpo, *, tienda: str, zona: str | None, ahora: datetime) -> Traduccion:
    respetada = _zona_respetada(cuerpo, tienda, zona)
    # Solo se afirma la zona en la observación si la propia respuesta la confirma.
    t = traducir_items(cuerpo, proveedor=PROVEEDOR, tienda=tienda,
                       zona=zona if respetada else None, ahora=ahora)
    t.zona_respetada = respetada
    return t


def respuesta_zona(cuerpo, tienda: str, zona: str | None) -> tuple[Traduccion, bool | None]:
    """Para pasos sin productos (p. ej. lookup): solo zona y créditos."""
    t = Traduccion()
    leer_meta(cuerpo, t)
    return t, _zona_respetada(cuerpo, tienda, zona)
