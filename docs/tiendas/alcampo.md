# Alcampo (www.compraonline.alcampo.es)

Estado de la investigación (2026-12-02): **bloqueada por AWS WAF** al cargar la búsqueda.
Sin fixtures: no se pudo leer ninguna respuesta de búsqueda.

## Qué se probó (solo lectura, ventana visible, perfil persistente del comparador)

- Entrada `/`: carga bien (200), sin banner de cookies (el perfil ya tenía la decisión). Sin captcha.
  La portada pide por XHR `/api/webproductpagews/v5/product-pages` y `PUT /api/webproductpagews/v6/products`,
  que devuelven 405 text/html (típico de WAF) en la primera carga, pero la página se pinta.
- Entrega por defecto: «28029» (Madrid). Cambiarla abre un modal «Comprobar si podemos hacerte entregas»
  con búsqueda de dirección (Google Maps). Escribir «08830» ofrece «08830 Sant Boi de Llobregat, España»,
  pero al elegirla el mapa se queda en Madrid («Real Casa de Correos, Madrid») y pide «Confirmar ubicación».
  No se confirmó. Fijar el CP no es trivial: es por dirección/mapa, no un campo de código postal.
- Búsqueda `GET /search?q=tomate` (navegación directa): **405 + página «Confirme que es humano»**
  (AWS WAF, botón «Comenzar»). No se resolvió ni se esquivó; se esperaron 2 min con la ventana abierta
  y se paró. No se llegó a hacer ninguna otra búsqueda.

## Plataforma (por lo observado en la red)

Plataforma tipo Ocado («compraonline»). Endpoints vistos en la portada, todos bajo `/api/`:
`search/v1/suggestions/primary?searchTerm=&limit=...&regionId=...`, `search/v1/redirects/active`,
`webproductpagews/v5/product-pages`, `webproductpagews/v6/products`,
`ecomdeliverydestinations/v4/delivery-addresses/<id>`. Pendiente de confirmar el JSON de resultados
y si las ofertas de tarjeta Club se ven sin sesión.

## Segunda prueba (02/12/2026, 16:30), con verificación hecha por Alberto

- Tras resolver Alberto la verificación en la ventana del comparador, «tomate» y «yogur natural» devolvieron precios en el HTML de la búsqueda (nombre, formato, €/kg y precio).
- A los 2 minutos y medio, la repetición volvió a mostrar «Confirme que es humano» en la primera búsqueda. Se paró sin intentar saltarla.
- La ubicación siguió en 28029 (Madrid); el mapa no guardó 08830.
- Sin sesión no se ven abonos de tarjeta Club; solo el cupón de primera compra online.
- Conclusión: no es viable como tienda automática (unas 70 búsquedas por ejecución). Los abonos y el saldo Club se introducen a mano.
