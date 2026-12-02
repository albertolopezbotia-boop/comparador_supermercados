# Términos de uso y almacenamiento de los proveedores del Hito 0

Investigación de solo lectura de páginas web públicas (2026-12-02). No se creó cuenta, no se aceptó nada y no se llamó a ninguna API. «no consta» = no aparece en el texto público leído. Las citas son frases breves; el resto está parafraseado. La lectura de las páginas se hizo con un extractor automático de texto (resume la página), no copiando el HTML, así que conviene que Alberto relea las cláusulas decisivas antes de contratar o persistir datos. Esto no es asesoramiento legal.

Regla de arquitectura vigente: hasta que los permisos de almacenamiento estén claros, no se persisten ni se redistribuyen respuestas reales (solo memoria o resúmenes sin datos de producto).

Páginas leídas:
- Superfudis: https://superfudis.com/developers/ , https://superfudis.com/terminos/ , https://superfudis.com/privacidad/ , https://superfudis.com/comparar-supermercados/ . Nota: `/developers/` no enlaza a términos ni a privacidad; las dos páginas legales se abrieron por su ruta directa y existen (última actualización 17-09-2026). Esto corrige la afirmación «términos: no consta» de `docs/poc/proveedores_limites.md`. La «Política de cookies y almacenamiento local» que citan los términos no se localizó.
- ReefAPI: https://reefapi.com/terms , https://reefapi.com/pricing , https://reefapi.com/privacy , https://reefapi.com/refunds , https://reefapi.com/docs/mercadona . No hay AUP separada (su contenido está en la sección «Acceptable use & rate limits» de los términos) ni página de licencia de datos.

## 1. Superfudis

| # | Punto | Resultado | Fuente |
|---|---|---|---|
| 1 | Uso permitido | Los términos hablan de uso lícito, sin dañar, sobrecargar o alterar el servicio; no distinguen personal de comercial (no consta). `/developers/` dice que la API es para consultas de consumidores y de asistentes que actúan en su nombre. Comparar precios para uso propio de un hogar encaja con esa finalidad declarada; una PoC con script propio no se menciona (no consta). Aviso: precios «de carácter informativo» | /developers/ , /terminos/ (secciones 3 y 9) |
| 2 | Almacenamiento y caché de respuestas | No consta. Ni `/developers/` ni los términos ni la privacidad regulan guardar o cachear respuestas de la API. La privacidad habla solo de datos de los usuarios de la web (cestas temporales de ChatGPT caducan a 7 días), no de la API | /developers/ , /terminos/ , /privacidad/ |
| 3 | Redistribución / publicación | `/developers/` excluye la «redistribución comercial de los datos» sin más detalle. Los términos no regulan redistribución (no consta). Mostrar precios en una página privada propia sin fin comercial: no queda prohibido expresamente, pero tampoco autorizado | /developers/ , /terminos/ |
| 4 | Atribución | No consta | /developers/ , /terminos/ |
| 5 | Límites técnicos | Máx. 10 productos por petición y «3 peticiones por minuto e IP»; no hay endpoint de descarga del catálogo; «no está destinada a la extracción masiva del catálogo»; hay que usar los endpoints públicos o integraciones autorizadas y respetar los límites. Prohibición explícita de eludir la medición: no consta (solo la prohibición general de sobrecargar o alterar el servicio) | /developers/ , /terminos/ (sección 9) |
| 6 | Origen de los datos / riesgo de licencia | No consta de dónde obtienen los precios (ni términos ni privacidad lo explican). No están afiliados a los supermercados y las marcas y contenidos de terceros siguen siendo de sus titulares. No dan garantía de exactitud ni de que los datos estén libres de fallos. No se sabe si el origen es scraping propio, ni qué derechos tienen sobre los datos; no ofrecen licencia sobre ellos. Riesgo de licencia para nosotros: no evaluable | /terminos/ (secciones 4, 11, 12) , /privacidad/ |
| 7 | Jurisdicción, cambios, baja | Legislación española, sin perjuicio de los derechos de consumidores; no hay tribunales ni mecanismo de resolución (no consta). Los términos pueden actualizarse; solo se muestra la fecha de última actualización, sin aviso directo. La baja de cuenta la hace el usuario con «Eliminar mi cuenta». Suspensión por parte del proveedor: no consta. Responsable: José Carmona, persona física del proyecto, España; sin razón social | /terminos/ (secciones 1, 6, 15, 16) , /privacidad/ |
| 8 | Facturación | `/developers/` no menciona planes ni precios; los términos y la privacidad tampoco hablan de cobros. No consta que haya cargo; no se pide tarjeta en ninguna página leída. Renovaciones: no consta | /developers/ , /terminos/ |
| 9 | Datos personales en el registro | La API no describe registro ni clave (no consta). Para las cuentas de la web: correo electrónico e identificador de usuario; listas, cestas y pedidos; ubicación aproximada solo si se pide; imágenes enviadas; analítica. Terceros: Supabase, Resend, Google Gemini y OpenAI (opcional). Transferencias internacionales: no consta. No indican si guardan IP o logs de la API | /privacidad/ |

### Evaluación de Superfudis frente al uso previsto

Clasificación: **incierto, falta confirmar con el proveedor** (no «no lo permite»: no hay prohibición del uso previsto).

- A favor: la API es pública y sin registro según su página, está orientada a consultas de consumidores, el volumen previsto (23 productos, unas 3 peticiones de hasta 10 productos) queda muy por debajo de su límite de 3 peticiones por minuto e IP, y no hay prohibición expresa de guardar respuestas.
- En contra / dudas: no consta permiso ni prohibición de caché, no consta el origen de los datos ni el derecho del operador a cederlos, la cláusula de «redistribución comercial» no se define, no hay términos propios de la API y el titular es una persona física sin razón social.
- Con el estado actual: PoC con 23 consultas, uso en memoria y resúmenes sin datos de producto: aceptable y dentro de lo anunciado. Persistir respuestas reales o hacer un comparador privado con caché: **no antes de confirmar por escrito**.

Qué confirmar con el proveedor (email al contacto de los términos, redactado por Alberto):
1. ¿Se pueden guardar las respuestas de `compare-basket` (caché local, privado, de un hogar) y durante cuánto tiempo?
2. ¿Se pueden mostrar esos precios en una página privada propia sin fin comercial? ¿Qué entiende por «redistribución comercial»?
3. ¿Se exige atribución o un enlace a superfudis.com?
4. ¿Cuál es el origen de los precios y la fecha o frecuencia de actualización? ¿Hay licencia o permiso de los supermercados?
5. ¿Es estable el endpoint (`onrender.com`) y habrá clave o planes en el futuro?
6. ¿Basta con respetar 3 peticiones por minuto e IP para una PoC puntual?

## 2. ReefAPI

| # | Punto | Resultado | Fuente |
|---|---|---|---|
| 1 | Uso permitido | Los términos no distinguen personal de comercial (no consta). Exigen cumplir la ley, los términos de terceros y los derechos de otros, y el usuario es «solely responsible» del uso de los datos. Comparar precios para uso propio: no prohibido, y es un servicio de pago/crédito pensado para integrarse | /terms |
| 2 | Almacenamiento y caché de respuestas | No consta: los términos no lo mencionan. La documentación de Mercadona no fija condiciones y solo sugiere guardar históricos de precios con fecha (sugerencia de ejemplo, no licencia). Sin licencia formal sobre los datos | /terms , /docs/mercadona |
| 3 | Redistribución / publicación | Prohíbe usar el servicio para «build a competing bulk-redistribution product» (producto de redistribución masiva competidor). Mostrar precios en una página privada propia: no prohibido de forma expresa, pero no hay licencia explícita. Los datos se describen como «data aggregated from public sources» | /terms |
| 4 | Atribución | Si una fuente exige atribución, la muestran en `meta` de la respuesta y hay que respetarla («honor it»). En la doc de Mercadona no aparece ninguna atribución | /terms , /docs/mercadona |
| 5 | Límites técnicos | Prohíbe eludir la autenticación, los límites de uso o el cobro por créditos, y sondear, escanear o saturar el servicio salvo la propia cuenta dentro de los límites publicados. No hay cláusula específica contra automatización masiva; el asistente Reef AI no sirve para exportar en bulk (hay que usar la API con clave). Límites por clave: no consta (plataforma «5M+ requests a day»; «per-key limits are raised for high-volume accounts») | /terms , /pricing , /docs/mercadona |
| 6 | Origen de los datos / riesgo de licencia | Dicen «reads the shop live» y «no scraping or browsers to manage»; la doc de Mercadona reconoce que Mercadona no publica API pública y que se usan llamadas JSON de la tienda online (ingeniería inversa) que pueden cambiar sin previo aviso. Los términos solo hablan de «fuentes públicas». Es decir, los datos proceden de las webs de las tiendas, sin licencia o permiso de las tiendas que conste. Los términos trasladan al usuario la responsabilidad del cumplimiento de términos de terceros: el riesgo de licencia recae en nosotros. Servicio sin garantías; responsabilidad limitada a lo pagado en los 3 meses anteriores | /terms , /docs/mercadona |
| 7 | Jurisdicción, cambios, baja | Jurisdicción y ley aplicable: no consta. Cambios materiales se publican con nueva fecha y «continued use means acceptance» (el uso continuado equivale a aceptación). El usuario puede dejar de usar el servicio en cualquier momento; el proveedor puede suspender o terminar el acceso por incumplimiento o riesgo. Razón social: no consta | /terms |
| 8 | Facturación | Plan Free: 1.000 créditos, sin tarjeta. Planes de pago (Pro, Ultra, Enterprise) con tarjeta se renuevan solos hasta cancelarlos; con cripto no se renuevan. Recargas desde 20 USD por 10.000 créditos, pago único. Auto-recarga y cargos por exceso: no constan (si se agotan, se puede comprar recarga o subir de plan). Créditos no caducan. Cancelación en cualquier momento desde el panel (no reembolsa el período pagado). Créditos gastados no reembolsables; no usados, a criterio del proveedor; cargos duplicados o erróneos sí. Pagos gestionados por un Merchant of Record (se cobra con él, no con ReefAPI). Llamadas fallidas, con timeout o bloqueadas no consumen créditos. Aviso: la página muestra precios mensuales distintos en algunas secciones | /pricing , /refunds , /terms |
| 9 | Datos personales en el registro | Email y datos de autenticación (contraseña con hash); también registro con Google/GitHub según la guía de registro de `proveedores_limites.md` (no verificado en este informe). Pagos: los procesa el Merchant of Record. Terceros: Merchant of Record, Anthropic y OpenAI (solo Reef AI), Microsoft Clarity (grabación de sesiones, 30 días, hasta 9 meses para algunas). Registros de peticiones: rotación de días a semanas. Derechos RGPD/CCPA mediante email de privacidad | /privacy |

### Evaluación de ReefAPI frente al uso previsto

Clasificación: **incierto, falta confirmar con el proveedor** para cualquier persistencia; para una PoC puntual en memoria el uso parece compatible con los términos.

- A favor: plan Free sin tarjeta; la PoC (~74 créditos como máximo, límite operativo 80 de 1.000) es un uso normal de una API de pago; los términos no prohíben guardar respuestas ni uso personal; no hay cargo automático sin tarjeta; documenta la atribución cuando exista.
- En contra / dudas: no hay licencia ni permiso de caché; los datos proceden en vivo de webs de supermercados (en Mercadona, de la API interna sin documentar) sin que conste autorización de esas tiendas, y los términos cargan el cumplimiento sobre el usuario; no hay razón social ni jurisdicción; en la cláusula contra «redistribución masiva» no se define el límite; el registro exige correo, y habría que aceptar términos (no se hizo).
- Con el estado actual: PoC con 23 consultas en memoria o con resúmenes sin datos de producto: aceptable. Caché persistente o comparador privado: **no antes de confirmar por escrito**.

Qué confirmar con el proveedor (email a soporte, redactado por Alberto):
1. ¿Se pueden guardar respuestas (caché local y privada, de un hogar) y durante cuánto tiempo?
2. ¿Se pueden mostrar precios en una página privada propia, sin fin comercial ni acceso público?
3. ¿Qué entienden por «bulk-redistribution competing product» y por «atribución» cuando la fuente la exige (`meta`)?
4. ¿Tienen permiso o licencia de las tiendas (Mercadona, Lidl, Alcampo) para los datos? ¿Quién asume el riesgo de reclamaciones de las tiendas?
5. ¿Límites por clave del plan Free (peticiones por segundo o minuto)?
6. Razón social, ley aplicable y jurisdicción.

## 3. Resumen

| Proveedor | Clasificación | Qué falta |
|---|---|---|
| Superfudis | Incierto: falta confirmar caché, redistribución privada, origen de los datos y atribución con el titular | Email al contacto de los términos (José Carmona) |
| ReefAPI | Incierto: falta confirmar caché, página privada, licencia de las tiendas y límites por clave | Email a soporte (el registro, aún no hecho, exigiría aceptar términos) |

Ninguno de los dos «no lo permite»: ninguno prohíbe expresamente consultas puntuales de uso personal. Ninguno autoriza expresamente guardar respuestas, así que se mantiene la regla de no persistir datos reales.

## 4. Incertidumbres clave (a cerrar antes de persistir o publicar)

1. Almacenamiento/caché: no consta en ninguno de los dos.
2. Origen de los datos: Superfudis no lo dice; ReefAPI lee las webs de las tiendas en vivo (en Mercadona, vía su API interna). Riesgo de licencia que los términos trasladan al usuario.
3. Redistribución: Superfudis excluye la comercial sin definirla; ReefAPI excluye la masiva competidora. Una página privada propia no queda cubierta expresamente.
4. Identidad del proveedor: Superfudis, persona física; ReefAPI, sin razón social ni jurisdicción.
5. Estabilidad: endpoint de Superfudis en `onrender.com` sin plan ni compromiso; ReefAPI puede cambiar términos con aviso solo por fecha.
6. Páginas no localizadas o no verificadas: política de cookies de Superfudis; registro con Google/GitHub y punto exacto de facturación de ReefAPI (los créditos y el Merchant of Record se describen en `/pricing`, `/refunds` y `/privacy`).
7. Método: resúmenes automáticos de las páginas; relectura manual recomendada de /terminos/ de Superfudis y /terms de ReefAPI antes de contratar o guardar nada.

## Decisión de producto de Alberto (2 de diciembre de 2026)

**Decisión de producto tomada por Alberto (2 dic 2026), solo para uso personal.** Alberto, propietario del producto, acepta la incertidumbre sobre los términos de caché y de uso privado de Superfudis y ReefAPI. Es su decisión como propietario y no requiere validación de Arquitectura.

- Los términos siguen **sin confirmarse por escrito** por los proveedores. Esta decisión no sustituye la confirmación por email.
- **No equivale a un Go** del Hito 0 ni a una aprobación para producción o uso comercial.
- Se mantienen todas las condiciones de Arquitectura:
  - 0 € de pago;
  - límites operativos de 15 peticiones (Superfudis) y 80 créditos (ReefAPI);
  - clave solo en la cabecera `x-api-key` y en una variable de entorno de usuario;
  - secretos fuera del repo, de los logs y de las pruebas;
  - no se persisten respuestas reales en el repo (solo memoria o resumen sin datos de producto), salvo que Arquitectura lo valide.
