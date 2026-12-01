# Fase 2 (parte local): diseño y plan

Fecha: 01/12/2026 · Aprobado por Alberto (a través del coordinador) el 01/12/2026 a las 23:06: avanzar con la tarea semanal del domingo y con el histórico de precios con alertas, en local y sin cuentas.
Las tarjetas de fidelización, Mercadona/Alcampo y el plan dietético quedan para después de enseñarle esto.

## F2-1 Histórico de precios y alertas de bajadas

**Qué hace.** Cada ejecución ya guarda los precios con fecha en SQLite. Con eso, el comparador detecta para cada artículo candidato:
- **Bajada frente a la última vez**: el precio de hoy es al menos un 10 % menor que el de la ejecución anterior con al menos 6 días de diferencia (por defecto).
- **Mínimo de las últimas 8 semanas**: el precio de hoy es el más bajo registrado en ese periodo y hay al menos 3 registros.
- **Subida notable**: al menos un 15 % más que la última vez. Se muestra solo como información.

Los umbrales se ajustan en `config/ajustes.toml`, sección `[alertas]`.

**Dónde se ve.**
- Una sección «Bajadas» en la pestaña Productos y un chip «Bajó de precio» en las tarjetas.
- Un resumen en la cabecera (por ejemplo, «3 bajadas esta semana»).
- Dos columnas nuevas en el CSV: `precio_anterior` y `variacion_pct`.
- En consola, al final, las 5 bajadas mayores.
- Las alertas solo cuentan precios de lineal: los precios de socio no entran, como en la fase 1.

**Decisiones mías:**
- El artículo se identifica por tienda e id_tienda.
- Una oferta temporal cuenta como bajada, con la etiqueta «en oferta».
- No hay notificaciones fuera del PC: nada de email ni móvil.

## F2-2 Tarea semanal del domingo

**Qué hace.** Cada domingo a las 18:00 (configurable), sin intervención:
- Ejecuta el comparador con `lista.csv`.
- Guarda la página y el CSV en `salidas/`.
- Abre la página al terminar si Alberto tiene la sesión iniciada.
- Deja un log en `%LOCALAPPDATA%\comparador_super\logs\`.

Si una tienda pide verificación anti-robot y nadie la resuelve en 2 minutos, esa tienda se marca como fallida y la página se genera igual con el aviso, como en la fase 1.

**Cómo se instala.**
- `scripts/tarea_semanal.ps1` lanza el comparador y gestiona el log.
- `scripts/registrar_tarea.ps1` crea la tarea programada de Windows (`schtasks`), y `scripts/quitar_tarea.ps1` la elimina.
- **Registrar la tarea modifica la configuración del PC de Alberto, así que no lo hago yo**: lo ejecuta él o me da el sí explícito. Hasta entonces, el script se prueba en seco con `-WhatIf` y con una ejecución manual.

**Notificación.** Un aviso del sistema de Windows (toast) al terminar, con el total de la cesta elegida por defecto y el número de bajadas, creado con PowerShell sin módulos de terceros. Si falla, solo queda en el log.

## Reglas que siguen valiendo
- Solo Sonnet o Haiku, sin credenciales ni tokens en el repo.
- Pocas peticiones con pausa y caché; TDD.
- Commits con rutas explícitas y nada subido a GitHub sin el sí de Alberto.
