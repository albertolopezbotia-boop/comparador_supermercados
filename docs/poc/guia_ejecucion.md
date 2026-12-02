# Guía de ejecución de la PoC del Hito 0 (ReefAPI y Superfudis)

Todo el código de la PoC es **código de PoC, no un adaptador de producción**: `src/smart_shopping/integrations/poc/` (se eligió dentro del paquete para poder importarlo y probarlo con pytest; `scripts/` no es un paquete) y la CLI `scripts/poc_proveedores.py`. Aún no se ha ejecutado ninguna petición real: todas las pruebas usan un transporte falso y respuestas sintéticas.

## Qué se garantiza

- Solo cuentas gratuitas, 0 € de gasto. No continuar si el registro pide tarjeta (ver `proveedores_limites.md`).
- La clave solo se lee de la variable de entorno `REEFAPI_API_KEY`, viaja en la cabecera `x-api-key` y no aparece en URL, logs, errores ni `repr`. El transporte no sigue redirecciones: toda respuesta 3xx es un error del contrato (`RespuestaInvalida`) y la clave nunca se envía a otro host.
- No se persisten respuestas reales (regla de `terminos_uso.md`): todo queda en memoria. Solo se escribe un **resumen** y el contador.

## Plan de consultas

| Proveedor | Peticiones | Gasto | Límite operativo |
|---|---|---|---|
| ReefAPI, Mercadona (CP 08830) | 1 `warehouse/lookup` + 23 `search` + 5 `product/detail` = 29 | 29 créditos | 35 |
| ReefAPI, Alcampo (muestra) | 10 `search` x 3 + 3 `product` = 13 | 33 créditos | 35 |
| ReefAPI, Lidl (opcional) | 10 `search` + 2 `deals` = 12 | 12 créditos | 10 (la 2.ª oferta se corta por el sublímite) |
| ReefAPI total | 54 peticiones | 74 créditos | 80 en total |
| Superfudis | 3 (10 productos por petición) | 3 peticiones | 15, con 25 s de pausa |

Los `product/detail` usan ids obtenidos en las búsquedas de esa misma tienda (si no hay ids, se omiten). Alcampo solo se ejecuta si se pasan `--alcampo-lat` y `--alcampo-lon` (las coordenadas de Sant Boi no están verificadas: ponerlas Alberto). Sin coordenadas, ReefAPI usaría Madrid. Entre peticiones hay pausa (1 s en ReefAPI, 25 s en Superfudis) y nunca hay dos a la vez.

## Paso a paso (cuando Alberto confirme)

1. Registrarse en ReefAPI con el plan **Free** (pasos y paradas en `proveedores_limites.md`). Si aparece checkout o se pide tarjeta, parar.
2. En PowerShell, solo para esa sesión (no escribirla en ningún fichero del repo):
   `$env:REEFAPI_API_KEY = "<clave>"`
3. Ver el plan sin red (es el modo por defecto):
   `.venv\Scripts\python scripts\poc_proveedores.py --proveedor reefapi`
4. Prueba mínima real, p. ej. 3 créditos:
   `.venv\Scripts\python scripts\poc_proveedores.py --proveedor reefapi --ejecutar --tiendas mercadona --limite 3`
5. Revisar el resumen. Si la URL base, las rutas o los parámetros no son correctos (ver «Por validar»), ajustar las constantes de `poc/reefapi.py` antes de gastar más.
6. Ejecución completa: `... --proveedor reefapi --ejecutar [--alcampo-lat X --alcampo-lon Y]`.
7. Superfudis (desactivado por defecto): primero contrastar `/docs` del endpoint, luego `... --proveedor superfudis --ejecutar --activar-superfudis`. Tarda ~1 min por las pausas y el servidor puede tener arranque en frío.
8. Al terminar, `Remove-Item Env:REEFAPI_API_KEY`.

## Dónde se guarda y qué

Todo fuera del repo, en `%LOCALAPPDATA%\comparador_super\poc\`:

- `contador_<proveedor>.json`: solo cifras (consumido, por tienda, límite, fecha). Persiste entre ejecuciones; la PoC para antes de enviar la petición que superaría el límite. Si se corrompe, se considera agotado hasta que se borre a mano. Para reiniciarlo, borrar el fichero (decisión de Alberto).
- `resumen_<proveedor>.json` (o la ruta de `--salida`, que se rechaza si está dentro del repo): consultas, créditos, productos encontrados y con EAN por tienda, **nombres** de los campos recibidos, errores por tipo, latencias, si se respetó la zona 08830 y si llegó `meta.credits`.

**No se guarda** ninguna respuesta, nombre de producto, id, EAN ni precio, ni la clave. `--limite` solo puede bajar el tope de la ejecución, nunca subir el operativo.

## Errores

401/403 y 5xx son `NoDisponible`, 429 es `LimiteExcedido`, timeout es `TiempoAgotado` y JSON o forma no reconocida es `RespuestaInvalida`. Un 401/403 o un 429 detiene la PoC (`detenido_por: error_fatal`). Los créditos reservados de una llamada fallida no se devuelven al contador.

## Por validar en la primera ejecución real

- URL base y rutas de ReefAPI (`RUTAS` en `poc/reefapi.py`), nombres de parámetros (`q`, `id`, `postal_code`) y forma de las respuestas. El traductor busca campos por nombres alternativos (`id/sku/...`, `name/title`, `price/amount`, `ean/gtin`) y no inventa ninguno: lo que no reconoce se descarta y se cuenta (`descartados`). La moneda se asume EUR si el artículo no la trae.
- Significado de `meta.credits`: solo se usa para cuadrar el gasto si es un objeto con `charged/cost/used/consumed`; si es un entero suelto (¿saldo o coste?) no se ajusta nada y el resumen lo indica.
- Superfudis: nombre del campo del cuerpo (`products`) y forma de la respuesta; si hace falta clave (`SUPERFUDIS_API_KEY` es opcional y, si existe, se envía en `x-api-key`).
- Que ReefAPI respete el CP 08830 en Mercadona (el resumen lo reporta solo si la respuesta lo confirma); Lidl no admite CP.
