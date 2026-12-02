# Proveedores candidatos del Hito 0: cuotas, límites y condiciones

Investigación de solo lectura de documentación pública (2026-12-02). No se creó cuenta, no se pidió clave ni se llamó a ninguna API. «no consta» = no aparece en la documentación pública leída. Los datos son afirmaciones del propio proveedor.

Contexto de consumo: `docs/poc/lista_referencia.csv` (23 productos), tiendas Dia, Condis, Lidl y Mercadona, CP 08830 (Sant Boi de Llobregat).

## 1. Superfudis (candidato principal)

Homónimo descartado: «Superfüds» (superfuds.com) es un distribuidor colombiano/mexicano de comida saludable, no relacionado (https://superfuds.com/). Aquí se trata solo de superfudis.com.

| Campo | Dato | Fuente |
|---|---|---|
| Identificación | Servicio independiente de comparación de supermercados de España, web superfudis.com. Empresa/razón social: no consta | https://superfudis.com/developers/ , https://superfudis.com/comparar-supermercados/ |
| Cuota gratuita | no consta | https://superfudis.com/developers/ |
| Límite de consultas | Máx. 10 productos por petición y 3 peticiones por minuto e IP. Sin endpoint de descarga del catálogo completo | https://superfudis.com/developers/ |
| Tarjeta en plan gratuito | no consta (no se describe registro ni planes) | https://superfudis.com/developers/ |
| Coste fuera de cuota / consumo facturable automático | no consta (no hay planes ni precios publicados) | https://superfudis.com/developers/ |
| Autenticación | no consta; el ejemplo `curl` solo envía `Content-Type: application/json`, sin clave. Endpoint `https://supercomparador-i9tw.onrender.com/api/v1/compare-basket` (OpenAPI: `/openapi.json`, docs: `/docs` en el mismo host; no consultados) | https://superfudis.com/developers/ |
| Frecuencia y concurrencia | 3 peticiones/min por IP; concurrencia: no consta | https://superfudis.com/developers/ |
| Almacenamiento y caché | Sin política explícita. La API no es para extracción masiva del catálogo ni redistribución comercial; hay que respetar los límites de uso. Términos/aviso legal: no consta | https://superfudis.com/developers/ , https://superfudis.com/comparar-supermercados/ |
| Control del consumo | Cabeceras de cuota y panel: no consta | https://superfudis.com/developers/ |
| Tiendas cubiertas | Mercadona, Carrefour, Dia, Consum, Eroski, El Corte Inglés, Ahorramás, BM, Alcampo. Dia: sí. Mercadona: sí. Alcampo: sí. Condis: no. Lidl: no. (según disponibilidad del catálogo) | https://superfudis.com/developers/ , https://superfudis.com/comparar-supermercados/ |
| Cobertura 08830 / por CP | no consta | https://superfudis.com/developers/ |
| EAN/GTIN | no consta; la búsqueda es por descripción en lenguaje natural | https://superfudis.com/developers/ |
| Promociones | no consta; avisan de que promociones y precio final deben confirmarse en el supermercado | https://superfudis.com/developers/ |
| Frescura / fecha del precio | no consta fecha ni frecuencia; «precios según la información disponible en el momento de la consulta» | https://superfudis.com/developers/ , https://superfudis.com/comparar-supermercados/ |
| Consultas previstas PoC | 23 productos / 10 por petición = 3 peticiones para la lista completa (suponiendo que una petición devuelve todas las tiendas; no consta, comprobar en `/docs`). Con margen para reintentos y una segunda pasada: ~6 | cálculo propio |
| Límite operativo propuesto | **15 peticiones** en total y espaciadas >= 25 s entre sí (por debajo de 3/min). Sin cuota publicada, se elige un tope muy bajo por cortesía al servicio | cálculo propio |
| Riesgos / dudas | Sin términos de uso, sin cuota ni planes publicados; el host del endpoint es un servicio de terceros (onrender.com) con posible arranque en frío; no cubre Condis ni Lidl; sin EAN ni CP ni fecha de precio, lo que dificulta la verificación contra la web de la tienda; uso orientado a consultas de consumidores, no a automatización masiva; licencia de datos no consta | https://superfudis.com/developers/ |

## 2. ReefAPI (candidato complementario)

Servicio encontrado: plataforma comercial de APIs de datos (reefapi.com) con APIs de supermercados de muchos países. No se encontró homónimo. La web no indica razón social.

| Campo | Dato | Fuente |
|---|---|---|
| Identificación | ReefAPI, https://reefapi.com ; empresa/razón social: no consta (pie de página «Reef») | https://reefapi.com/terms |
| Cuota gratuita | Plan Free: 1.000 créditos al registrarse (confirmando el email). Bolsa de créditos compartida por todas las APIs; los créditos no caducan | https://reefapi.com/pricing , https://reefapi.com/docs/mercadona |
| Límite de consultas | Créditos por plan; límite por clave por defecto: no consta. Plataforma: «5M+ requests a day» y ~60 peticiones/s en toda la flota; límites por clave ampliables para cuentas de alto volumen | https://reefapi.com/pricing |
| Tarjeta en plan gratuito | No (1.000 créditos, sin tarjeta) | https://reefapi.com/pricing |
| Coste fuera de cuota | Planes de pago: Pro 10.000 créditos/mes 15 USD; Ultra 50.000/mes 50 USD; Enterprise 300.000/mes 200 USD. Recarga puntual desde 20 USD (bloques de 10.000 créditos). Con tarjeta el plan de pago se renueva automáticamente. Auto-recarga/overage automático: no consta (los créditos «se consumen» de la bolsa; no se describe cobro al agotarse). Llamadas fallidas, con timeout o bloqueadas no consumen créditos | https://reefapi.com/pricing |
| Autenticación | Cabecera `x-api-key: <clave>`. Para MCP: `Authorization: Bearer`, OAuth 2.1 o `?key=` en URL (último recurso; no usar: pondría la clave en la URL) | https://reefapi.com/docs/mercadona , https://reefapi.com/docs/alcampo |
| Frecuencia y concurrencia | Límite por clave y concurrencia: no consta | https://reefapi.com/pricing |
| Almacenamiento y caché | No regulado en los términos (no consta). No hay licencia formal sobre los datos; prohibido eludir límites o medición de créditos, y crear un producto de redistribución masiva que compita con ReefAPI. Si una fuente exige atribución, aparece en `meta` y debe respetarse. La API «lee la tienda en vivo» | https://reefapi.com/terms , https://reefapi.com/docs/mercadona |
| Control del consumo | Cada respuesta incluye `meta.credits` (según la doc de Mercadona); panel de usuario existe (se cancela el plan desde el panel); cabeceras de cuota y alertas: no consta | https://reefapi.com/docs/mercadona , https://reefapi.com/pricing |
| Tiendas cubiertas | Mercadona (ES): sí. Alcampo (ES): sí. Lidl: API paneuropea, España confirmada (`es`) pero ver cobertura abajo. Dia: no consta. Condis: no consta. También Carrefour (incluye búsqueda en España) | https://reefapi.com/apis , https://reefapi.com/docs/lidl |
| Cobertura 08830 / por CP | Mercadona: parámetro `postal_code`; CP no atendido «se rechaza»; por defecto Valencia (`vlc1`); `warehouse/lookup` comprueba el CP. Alcampo: por `latitude`+`longitude` (obligatorias ambas juntas), `postal_code` opcional; sin coordenadas usa región por defecto (Vaguada, Madrid) con `store_defaulted=true`; lista de CP cubiertos: no consta. Lidl: sin parámetro de CP ni tienda; `regional_prices[]` con `region_id` sin explicar | https://reefapi.com/docs/mercadona , https://reefapi.com/docs/alcampo , https://reefapi.com/docs/lidl |
| EAN/GTIN | Mercadona: campo `ean` en búsqueda y ficha. Alcampo: `gtin` en `/product` solo si la etiqueta lo imprime. Lidl: búsqueda por EAN y `gtin` en ficha (puede ser null) | docs de cada API (URLs arriba) |
| Promociones | Mercadona: endpoint `deals` (`original_price`, `discount_percent`). Alcampo: filtro `on_offer=true` y condiciones en `/product`. Lidl: `deals` (folleto) y `store_offers[]` | docs de cada API |
| Frescura / fecha del precio | Mercadona: sin campo de marca temporal (consulta en vivo). Alcampo: no consta. Lidl: `price_valid_from/until` y fechas de oferta | docs de cada API |
| Coste en créditos por endpoint | Mercadona: 1 crédito (`search`, `product/detail`, `category`, `categories`, `deals`, `warehouse/lookup`). Alcampo: `search` 3, `category` 3, `product` 1, `categories` 2. Lidl: 1 por endpoint | docs de cada API |
| Consultas previstas PoC | Mercadona: 1 `warehouse/lookup` + 23 `search` + 5 `product/detail` = 29 créditos. Alcampo (solo muestra complementaria): 10 `search` x 3 + 3 `product` x 1 = 33 créditos. Lidl (opcional, solo si se confirma cobertura): 10 `search` + 2 `deals` = 12 créditos. Total máx. ~74 créditos | cálculo propio |
| Límite operativo propuesto | **80 créditos en total** (8 % de los 1.000 gratuitos), repartidos: Mercadona <= 35, Alcampo <= 35, Lidl <= 10. Contar créditos (no llamadas), porque Alcampo cuesta 3 por búsqueda | cálculo propio |
| Riesgos / dudas | Sin razón social; términos sin cláusula de caché/almacenamiento ni licencia de datos; es un servicio de scraping «en vivo» de webs de terceros (riesgo de términos de las tiendas y de continuidad); no cubre Dia ni Condis; Alcampo sin CP documentado (usa coordenadas; las de Sant Boi no se han verificado); Lidl sin CP; riesgo de pago si se contrata un plan (renovación automática con tarjeta); existe «Reef AI», asistente de pago distinto, no usar | https://reefapi.com/terms , https://reefapi.com/pricing |

## Resumen de cobertura frente a las 4 tiendas de la PoC

| Tienda | Superfudis | ReefAPI |
|---|---|---|
| Dia | sí | no consta |
| Condis | no | no consta |
| Lidl | no | sí (España, sin CP) |
| Mercadona | sí | sí (por CP) |
| Alcampo | sí | sí (por coordenadas) |

## Pasos de registro (para Alberto)

### Superfudis
no consta. La documentación pública no describe registro, clave ni planes; el ejemplo de la página de desarrolladores no usa autenticación (https://superfudis.com/developers/). Primer paso posible: abrir https://superfudis.com/developers/ y leer `/docs` del endpoint; no hay nada que contratar.

### ReefAPI
Según https://reefapi.com/pricing y https://reefapi.com/docs/mercadona:
1. Abrir https://reefapi.com/signup.
2. Registrarse con email y contraseña, o con Google/GitHub, y confirmar el email.
3. Elegir el plan **Free** (1.000 créditos, sin tarjeta). Los créditos se conceden al confirmar el email.
4. La clave se obtiene tras el registro; la página exacta (panel) no consta en la documentación leída.
5. PARADA: si en cualquier paso aparece el checkout de pago (Creem), un plan Pro/Ultra/Enterprise, una recarga desde 20 USD o se pide tarjeta, no continuar. El plan Free no debe pedirla.
6. PARADA: no usar `?key=` en la URL ni pegar la clave en el repo.

## Propuesta de contador para el script de la PoC

- Un contador persistente por proveedor en un fichero JSON local **fuera del repo** (p. ej. `%LOCALAPPDATA%\comparador\consumo_<proveedor>.json`, ruta configurable por variable de entorno `POC_CONSUMO_DIR`), con solo: proveedor, unidad (`peticiones` o `creditos`), consumido, límite operativo, fecha de la última actualización.
- Límites por defecto: Superfudis 15 peticiones; ReefAPI 80 créditos (con sub-tope por API: Mercadona 35, Alcampo 35, Lidl 10). Modificables por variable de entorno, nunca por encima de los valores aquí propuestos sin decisión de Alberto.
- Antes de cada llamada: `reservar(proveedor, coste)` lee el fichero, y si `consumido + coste > límite` lanza `LimiteOperativoAlcanzado` y el script se detiene sin llamar. Si no, escribe el nuevo valor (escritura atómica: fichero temporal + renombrado) y solo entonces se llama. Se cuenta el coste en créditos de cada endpoint (Alcampo `search` = 3).
- Si la llamada falla, no se devuelve el crédito en el contador (criterio conservador), salvo que la respuesta confirme que no se consumió.
- Para Superfudis, además, espera mínima de 25 s entre peticiones (3 por minuto e IP).
- Nunca se registran claves, cabeceras ni URLs con `?key=`; el log solo guarda proveedor, endpoint, coste y total acumulado. La clave se lee de una variable de entorno y no se imprime.
- Si falta o está corrupto el fichero, el contador se considera agotado (parar) hasta que Alberto lo restablezca a mano.
