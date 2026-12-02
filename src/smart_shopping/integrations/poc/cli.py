"""CLI de la PoC del Hito 0 (PoC, no producción). Ver scripts/poc_proveedores.py.

Por defecto no hace nada de red: muestra el plan. Para peticiones reales hace falta
`--ejecutar` y la clave en la variable de entorno; Superfudis exige además
`--activar-superfudis`.
"""

import argparse
import json
import os
import time
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path

from smart_shopping.integrations.poc import reefapi, superfudis
from smart_shopping.integrations.poc.cliente_http import ClienteHttp, transporte_urllib
from smart_shopping.integrations.poc.contador import ContadorPersistente
from smart_shopping.integrations.poc.ejecucion import ejecutar_plan
from smart_shopping.integrations.poc.plan import (
    plan_reefapi, plan_superfudis, productos_referencia, resumen_plan,
)

ZONA = "08830"
RAIZ_REPO = Path(__file__).resolve().parents[4]
CSV_REFERENCIA = RAIZ_REPO / "docs" / "poc" / "lista_referencia.csv"
TIENDAS = ("mercadona", "alcampo", "lidl")


def _directorio_poc(entorno: Mapping[str, str]) -> Path:
    base = entorno.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "comparador_super" / "poc"


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="poc_proveedores", description=__doc__)
    p.add_argument("--proveedor", choices=("reefapi", "superfudis"), required=True)
    p.add_argument("--en-seco", action="store_true", help="solo muestra el plan (por defecto)")
    p.add_argument("--ejecutar", action="store_true", help="hace peticiones reales")
    p.add_argument("--limite", type=int, help="tope de esta ejecución (créditos/peticiones)")
    p.add_argument("--salida", type=Path, help="ruta del resumen JSON (fuera del repo)")
    p.add_argument("--tiendas", default=",".join(TIENDAS), help="solo ReefAPI")
    p.add_argument("--alcampo-lat")
    p.add_argument("--alcampo-lon")
    p.add_argument("--activar-superfudis", action="store_true")
    return p


def principal(argv=None, *, entorno: Mapping[str, str] | None = None,
              transporte=transporte_urllib, dormir: Callable[[float], None] = time.sleep,
              reloj: Callable[[], float] = time.monotonic,
              imprimir: Callable[[str], None] = print) -> int:
    entorno = os.environ if entorno is None else entorno
    a = _parser().parse_args(argv)
    if a.en_seco and a.ejecutar:
        imprimir("Error: --en-seco y --ejecutar son incompatibles")
        return 2
    reef = a.proveedor == "reefapi"
    mod = reefapi if reef else superfudis
    unidad = "creditos" if reef else "peticiones"
    limite_operativo = mod.LIMITE_CREDITOS if reef else mod.LIMITE_PETICIONES
    if a.limite is not None and not 1 <= a.limite <= limite_operativo:
        imprimir(f"Error: --limite debe estar entre 1 y {limite_operativo} ({unidad})")
        return 2

    tiendas = tuple(t for t in a.tiendas.split(",") if t) if reef else ()
    if any(t not in TIENDAS for t in tiendas):
        imprimir(f"Error: --tiendas admite {', '.join(TIENDAS)}")
        return 2
    salida = (a.salida or _directorio_poc(entorno) / f"resumen_{a.proveedor}.json").resolve()
    if salida.is_relative_to(RAIZ_REPO):
        imprimir("Error: --salida debe estar FUERA del repositorio")
        return 2

    productos = productos_referencia(CSV_REFERENCIA)
    plan = plan_reefapi(productos, tiendas) if reef else plan_superfudis(productos)
    r = resumen_plan(plan)
    imprimir(f"Plan {a.proveedor}: {r['peticiones']} peticiones, "
             f"{r['creditos']} {unidad} (límite operativo {limite_operativo}); "
             f"por grupo: {r['creditos_por_grupo']}")
    pausa = mod.PAUSA_S
    imprimir(f"Pausa entre peticiones: {pausa} s; una sola petición a la vez")
    sin_coordenadas = reef and "alcampo" in tiendas and not (a.alcampo_lat and a.alcampo_lon)
    if sin_coordenadas:
        imprimir("Aviso: Alcampo necesita --alcampo-lat y --alcampo-lon (sin ellas se omite)")

    if not a.ejecutar:
        imprimir("Modo en seco: no se ha hecho ninguna petición")
        return 0

    if not reef and not a.activar_superfudis:
        imprimir("Superfudis está desactivado por defecto: añada --activar-superfudis")
        return 2
    clave = entorno.get(mod.VARIABLE_CLAVE) or None
    if reef and not clave:
        imprimir(f"Falta la variable de entorno {mod.VARIABLE_CLAVE}: no se ejecuta")
        return 2

    directorio = _directorio_poc(entorno)
    contador = ContadorPersistente(directorio / f"contador_{a.proveedor}.json", limite_operativo,
                                   unidad, mod.SUBLIMITES if reef else None)
    cliente = ClienteHttp(mod.BASE_URL, transporte, clave=clave)
    coords = (a.alcampo_lat, a.alcampo_lon) if a.alcampo_lat and a.alcampo_lon else None
    ahora = lambda: datetime.now(timezone.utc)  # noqa: E731

    if reef:
        def enviar(paso):
            ruta, params = reefapi.construir(paso, ZONA, coords)
            return cliente.get_json(ruta, params)

        def traducir(paso, cuerpo):
            if paso.endpoint == "lookup":
                t, zr = reefapi.respuesta_zona(cuerpo, paso.grupo, ZONA)
                t.zona_respetada = zr
                return t
            return reefapi.traducir(cuerpo, tienda=paso.grupo, zona=ZONA, ahora=ahora())
        omitir = lambda p: p.grupo == "alcampo" and coords is None  # noqa: E731
    else:
        def enviar(paso):
            return cliente.post_json(superfudis.RUTA,
                                     {superfudis.CAMPO_PRODUCTOS: paso.valor.split("\n")})

        def traducir(paso, cuerpo):
            return superfudis.traducir(cuerpo, ahora=ahora())
        omitir = lambda p: False  # noqa: E731

    resumen = ejecutar_plan(plan, proveedor=a.proveedor, enviar=enviar, traducir=traducir,
                            contador=contador, pausa_s=pausa, dormir=dormir, reloj=reloj,
                            zona=ZONA, ahora=ahora, limite_ejecucion=a.limite, omitir=omitir)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(resumen, indent=2, ensure_ascii=False), encoding="utf-8")
    imprimir(f"Resumen escrito en {salida}")
    imprimir(json.dumps(resumen, ensure_ascii=False))
    return 1 if resumen["detenido_por"] == "error_fatal" else 0
