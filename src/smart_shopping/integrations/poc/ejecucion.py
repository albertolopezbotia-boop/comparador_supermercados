"""Ejecución secuencial del plan (PoC, no producción).

Una sola petición a la vez, con pausa entre ellas. Reserva en el contador ANTES de enviar.
Todo queda en memoria; el resumen devuelto no contiene datos de producto (solo cifras y
nombres de campo).
"""

import dataclasses
import logging
from collections.abc import Callable
from datetime import datetime

from smart_shopping.integrations.contrato import (
    ErrorProveedor, LimiteExcedido, NoDisponible, RespuestaInvalida, TiempoAgotado,
)
from smart_shopping.integrations.poc.cliente_http import AutenticacionRechazada
from smart_shopping.integrations.poc.contador import ContadorPersistente
from smart_shopping.integrations.poc.plan import Paso
from smart_shopping.integrations.poc.traduccion import Traduccion

registro = logging.getLogger("poc")
_CLASES = (TiempoAgotado, LimiteExcedido, RespuestaInvalida, NoDisponible)


def _nombre_contrato(e: ErrorProveedor) -> str:
    return next((c.__name__ for c in _CLASES if isinstance(e, c)), type(e).__name__)


def ejecutar_plan(plan: list[Paso], *, proveedor: str, enviar: Callable[[Paso], object],
                  traducir: Callable[[Paso, object], Traduccion],
                  contador: ContadorPersistente, pausa_s: float, dormir: Callable[[float], None],
                  reloj: Callable[[], float], zona: str | None, ahora: Callable[[], datetime],
                  limite_ejecucion: int | None = None,
                  omitir: Callable[[Paso], bool] = lambda p: False) -> dict:
    por_tienda: dict[str, dict] = {}
    errores: dict[str, int] = {}
    latencias: list[float] = []
    zona_resp: dict[str, bool | None] = {}
    ids: dict[str, list[str]] = {}
    gasto = consultas = omitidos = 0
    detenido = None
    meta_visto = False
    primera = True

    for paso in plan:
        t = por_tienda.setdefault(paso.grupo, {
            "consultas": 0, "creditos": 0, "productos_encontrados": 0, "con_ean": 0,
            "descartados": 0, "campos": set()})
        if omitir(paso):
            omitidos += 1
            continue
        if paso.dependiente:
            if not ids.get(paso.grupo):
                omitidos += 1
                continue
            paso = dataclasses.replace(paso, valor=ids[paso.grupo].pop(0))
        if limite_ejecucion is not None and gasto + paso.coste > limite_ejecucion:
            detenido = "limite_ejecucion"
            break
        try:
            contador.reservar(paso.coste, grupo=paso.grupo)
        except LimiteExcedido:
            detenido = "limite_operativo"
            break
        if not primera:
            dormir(pausa_s)
        primera = False
        gasto += paso.coste
        consultas += 1
        t["consultas"] += 1
        t["creditos"] += paso.coste
        registro.info("%s %s/%s coste=%s acumulado=%s", proveedor, paso.grupo, paso.endpoint,
                      paso.coste, contador.consumido)
        inicio = reloj()
        try:
            cuerpo = enviar(paso)
            latencias.append((reloj() - inicio) * 1000)
            tr = traducir(paso, cuerpo)
        except ErrorProveedor as e:
            latencias.append((reloj() - inicio) * 1000)
            nombre = _nombre_contrato(e)
            errores[nombre] = errores.get(nombre, 0) + 1
            registro.warning("%s %s/%s fallo: %s", proveedor, paso.grupo, paso.endpoint, nombre)
            if isinstance(e, (AutenticacionRechazada, LimiteExcedido)):
                detenido = "error_fatal"
                break
            continue
        if tr.meta_credits_crudo is not None:
            meta_visto = True
        if tr.creditos_cobrados is not None and tr.creditos_cobrados > paso.coste:
            contador.corregir(paso.coste, tr.creditos_cobrados, grupo=paso.grupo)
            extra = tr.creditos_cobrados - paso.coste
            gasto += extra
            t["creditos"] += extra
        if tr.zona_respetada is not None:
            zona_resp[paso.grupo] = tr.zona_respetada and zona_resp.get(paso.grupo, True)
        t["productos_encontrados"] += len(tr.productos)
        t["con_ean"] += tr.con_ean
        t["descartados"] += tr.descartados
        t["campos"].update(tr.campos)
        if paso.endpoint == "search":
            ids.setdefault(paso.grupo, []).extend(p.producto.id_externo for p in tr.productos)

    for t in por_tienda.values():
        t["campos"] = sorted(t["campos"])
    return {
        "proveedor": proveedor,
        "unidad": contador.unidad,
        "consultas": consultas,
        "creditos": gasto if contador.unidad == "creditos" else None,
        "omitidos": omitidos,
        "por_tienda": por_tienda,
        "errores": errores,
        "latencias_ms": {
            "n": len(latencias),
            "media": round(sum(latencias) / len(latencias), 1) if latencias else None,
            "max": round(max(latencias), 1) if latencias else None},
        "zona": {"esperada": zona, "respetada": zona_resp},
        "meta_credits_visto": meta_visto,
        "detenido_por": detenido,
        "generado": ahora().isoformat(timespec="seconds"),
    }
