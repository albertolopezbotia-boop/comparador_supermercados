# Condis (compraonline.condis.es): investigación

Investigado el 01/12/2026 con Playwright (Chromium con ventana, perfil persistente), como invitado anónimo, solo lectura. Unas 20 cargas de página, ~25 llamadas `fetch` a la API de búsqueda y 7 `fetch` de fichas. No apareció ninguna verificación anti-robot. No se creó cuenta, no se inició sesión, no se añadió nada al carrito.

**Conclusión principal:** Condis tiene un surtido de alimentación completo (122 resultados para «tomate»; 135 para «aceite de oliva»; 209 para «huevos»). La búsqueda la sirve una **API JSON pública de Empathy (`api.empathy.co`) que funciona sin cookies ni cabeceras especiales, incluso con un `urllib` normal fuera del navegador**. La web no tiene URL de búsqueda propia (`/search?q=…` da 404): la búsqueda es un panel que se pinta encima de la home (la URL sigue siendo `/`). Es la tienda con mejor acceso a los datos de las tres. Pega: los **ingredientes de la ficha suelen venir vacíos o como «Ver en el embalaje»** y no hay **EAN**.

## Páginas y fixtures (`tests/fixtures/condis/`, ~210 KB en total)

| Contenido | Origen | Fixture |
|---|---|---|
| API búsqueda «tomate» (122 resultados, primeros 24) | `GET https://api.empathy.co/search/v1/query/condis/search?lang=es&start=0&rows=24&query=tomate&store=718` | `api_busqueda_tomate.json` |
| Ídem, segunda página (`start=24`) | idem con `start=24` | `api_busqueda_tomate_pag2.json` |
| API «clara de huevo» (8 resultados, solo 1 es clara) | idem | `api_busqueda_clara.json` |
| API «xyzqwe» (0 resultados) | idem | `api_busqueda_sin_resultados.json` |
| API «hummus» (6) y «tomate frito» (30; primeros 24) | idem | `api_busqueda_hummus.json`, `api_busqueda_tomate_frito.json` |
| DOM de la búsqueda (respaldo, enfoque B) para los mismos 5 términos | panel de búsqueda de la home | `busqueda_tomate.html`, `busqueda_clara.html`, `busqueda_sin_resultados.html`, `busqueda_hummus.html`, `busqueda_tomate_frito.html` (solo `<h1>` y tarjetas `.product-card`; las de «tomate» y «tomate frito», solo las 24 primeras) |
| Ficha hummus (Condis marca blanca, 1,35 €; ingredientes vacíos) | `/hummus-condis-receta-clásica-200-g/p/122218/es_ES` | `ficha_hummus.html` |
| Ficha tomate frito (Solís, con «2ªu 50 %»; ingredientes «Ver en el embalaje») | `/tomate-frito-solís-350-g/p/524739/es_ES` | `ficha_tomate_frito.html` |
| Ficha con ingredientes reales (extra): Tomate Condis triturado 800 g | `/tomate-condis-triturado-800-g/p/524000/es_ES` | `ficha_tomate_triturado_condis.html` |

Los JSON de la API están podados (`tagging` y `facets` fuera) con `tests/fixtures/limpiar.py --podar-condis-json`. Las fichas se recortan a `<h1>` + el único `<script>` de Next.js que lleva `productInformation` (`--recortar-condis-ficha`) y las búsquedas DOM se compactan con `--compactar-condis-busqueda`. `limpiar.py` ahora también redacta los identificadores escapados de Condis (`customerId`, `ssId`, `sessionIdInformation`, `token`, `sessionToken`; dentro del estado Next.js van como `\"customerId\":\"…\"`) y `valores_sin_limpiar` los detecta; hay tests nuevos. Los fixtures `api_busqueda_tomate_pag2`, `ficha_tomate_triturado_condis` y los de DOM `busqueda_*` son extras o respaldo.

## Cookies

Banner **Cookiebot** (no OneTrust). Botón de rechazar: **`#CybotCookiebotDialogBodyButtonDecline`** («Denegar»). Lo normal es que el banner tape la parte baja de la home. Tras pulsar, la cookie `CookieConsent` queda guardada en el perfil persistente. La API de búsqueda funciona igual sin pulsarlo.

## De dónde salen los datos

### Enfoque C: API de Empathy (funciona, recomendada)

`GET https://api.empathy.co/search/v1/query/condis/search?lang=es&start=0&rows=24&query=<término>&store=718`

- Es la llamada que hace la propia web al buscar (también llama a `…/empathize?query=…` para el autocompletado y a `…/relatedtags/condis?query=…`, que no hacen falta). Responde **200**, `application/json;charset=utf-8`, sin cookies, sin token ni cabeceras propias. Probado dentro de la página (`fetch`) y con `urllib` sin navegador; ambas dan 200.
- **`store` es obligatorio** (sin él: `400 {"code":400,"error":"Missing mandatory parameters: store"}`). La web usa `store=718` (el «centro de picking» por defecto, `pickingCenterIdParam: "718"` en el estado de la página). Con `store=1` devuelve 200 y 0 resultados: cada tienda tiene su surtido.
- Paginación: `start` (0, 24, 48…) y `rows` (24 por defecto de la web; no se probó otro valor). La web pagina así al hacer scroll (4 llamadas con `start=24, 48, 72, 96` para «tomate»). Total en `catalog.numFound` y `catalog.pagination.total`.
- Respuesta: `{"catalog": {content, pagination, stats, numFound, facets, tagging}, "direct": {content: []}, "banner": {content: []}, "promoted": {content: []}}`. **Los artículos están en `catalog.content[]`.** Sin resultados (`xyzqwe`): 200, `numFound: 0`, `content: []`, `facets: []` (cuerpo de 468 bytes).
- La búsqueda es amplia y mezcla relevancia con «cualquier palabra»: «clara de huevo» devuelve 8 productos de los que solo uno es clara (Clara Roig pasteurizada 500 g, 3,85 €, 7,70 €/l), el resto turrones y empanados; «parmesano» devuelve primero risotto y pasta «a la parmesana»; «pechuga de pollo» abre con solomillos y pavo. El filtrado por relevancia es cosa del emparejador.
- `catalog.content[]` ordenado por relevancia; `catalog.stats` trae mínimo y máximo de `price.regular` y de `kcal` (los campos `kcal` solo en algunos).

### Enfoque B: DOM de la búsqueda (respaldo)

Al buscar se pinta un panel (`div.search-results`) sobre la home con `<h1>Mostrando N resultados</h1>` y una `.product-card` por producto. **La home sigue en el DOM debajo** (42 tarjetas `.product-card` de «Precios para ti» y carruseles) y hay que acotar las tarjetas al contenedor de resultados, si no se mezclan. Cada tarjeta: `img[alt]` con el nombre en mayúsculas, `h2` con el nombre en minúsculas, `p` con el precio («2,50 €») y `span` con el precio por unidad («7,14€/Kilo»), insignia roja arriba a la izquierda (**«Oferta»**, **«Promoción»** o verde **«Novedad»**), texto de oferta rojo debajo (`div.text-crimsonRed`). **No lleva el id de producto ni el enlace** (la tarjeta es clicable por JavaScript; el `url` solo existe en la API). Con scroll infinito (24 productos por carga). No se recomienda: la API da más y mejor.

### Ficha del producto (enfoque B obligatorio)

No hay API de ficha: `GET /<slug>/p/<id>/es_ES` devuelve HTML de Next.js (App Router). Los datos están en un `<script>self.__next_f.push([1,"…"])</script>` como cadena JSON escapada. La clave **`productInformation`** (objeto con `"__typename":"ProductResponse"`) lleva todo. Para leerla sin navegador visible basta un `fetch` de la URL de la ficha desde la propia página (200). El `<h1>` lleva el nombre.

`productInformation`: `ID, brand, description, long_description, parent_category_description, parent_category_id, promotional_info, list_price, sale_price, um_price, avg_weight, net_amount, is_novelty, is_eco, is_prime, is_seasonal, variable_weight, on_sale, on_promotion, units_limited, volume_limited, delivery_48h, gluten_free, lactose_free, ingredients, instructions, nutritional_info.nutritional_facts, manufacturer{name,contact_info}, in_bulk_info, wine_info, alt_images`.

- **Precios en céntimos** (`list_price: 135` = 1,35 €; `sale_price: 249` con `list_price: 295` cuando `on_sale`; para una promoción tipo «2ªu 50 %» `sale_price` es 0 o igual a `list_price`, el texto va en `promotional_info`). `um_price` es la cadena del €/unidad con espacios delante («      6,75€/Kilo»).
- **Ingredientes: `ingredients` es una cadena con HTML mínimo**, cuando hay: `'<br>TOMATE, SAL Y ACIDULANTE: E330.</br>'` (tomate Condis triturado 800 g), `'<br><b>Huevo</b></br>'` (huevos Roig; `<b>` marca alérgenos). **Muchos vienen vacíos** (`''`: hummus Condis, hummus Ygriega, tomate fresco) **o con el texto «Ver en el embalaje»** (los dos tomates fritos Solís). Tratar vacío y «Ver en el embalaje» como `None`. Muestreo de 6 fichas: 2 con ingredientes reales, 1 con «Ver en el embalaje» ×2, 3 vacíos. Para una comparación por ingredientes Condis será la tienda con menos datos de ingredientes.
- **EAN: no aparece** (ni `ean`, ni `gtin`, ni código de barras en el HTML ni en el estado de Next; sin JSON-LD). `Articulo.ean` y `Ficha.ean` serán `None`; la identificación es por `ID`/`id` (SKU de 5-6 dígitos, el mismo que `externalId` de la API y que el número de la URL).
- Nutrición: `nutritional_info.nutritional_facts[]` (`description`, `amount_per_100g` con coma decimal como cadena, `unit_of_measure`), a veces con valores vacíos (kcal del tomate frito Solís 350 g está vacío; en el frasco de 360 g sí).
- Contenido neto: `net_amount` como «350.0 gramos» o «0.0» / `0` cuando no consta.

## Campos del artículo (API) → `Articulo`

Ejemplo (`catalog.content[0]` de «tomate», sin `tagging`): `{"description":"TOMATE PIMIENTO 5 UNIDADES 1 KG APROX.","id":"191204","externalId":"191204","brand":"SIN MARCA","price":{"current":4.75,"regular":4.75},"pum":"4,75€/Kg","variable_weight":1,"on_sale":false,"on_promotion":false,"is_novelty":true,"promotion_text":"Novedad","state":"ACTIVE","section":"Frescos","family":"Verduras y hortalizas","variety":"Tomate","category":["Tomate","Verduras y hortalizas","Frescos"],"url":"/tomate-pimiento-5-unidades-1-kg-aprox./p/191204/es_ES","images":["/images/catalog/large/191204.jpg"],"condis_brand":0,"isPrime":true,"flags":{…}}`

Claves presentes en todos los artículos: `id, externalId, description, brand, price, state, section, family, variety, category, url, on_sale, on_promotion, is_novelty, has_lowered_price, variable_weight, condis_brand, without_gluten, without_lactose, isEco, isPrime, isSeasonable, delivery48h, unitLimited, volumeLimited, product_type, parentCategory, ranking, score, images, altImages, flags`. Opcionales: **`pum`** (falta en algún artículo sin precio por unidad, p. ej. «Salteado de quinoa La Sirena 1 uni»), `netWeight`, `promotion_text`, `kcal`, `large_promotion_media`, `mobile_promotion_media`.

| `Articulo` | Origen |
|---|---|
| `tienda` | `"condis"` |
| `id_tienda` | `id` (igual a `externalId`) |
| `nombre` | `description` (en MAYÚSCULAS; con `title()`/normalización para mostrar). Incluye el formato («… 350 G», «… 3 UNIDADES X 212 G», «… 1 KG APROX.») |
| `marca` | `brand`; **`"SIN MARCA"` equivale a sin marca → `None`** (frescos, bandejas). La marca blanca sale como `"CONDIS"` (ver nota sobre `condis_brand`) |
| `formato` | no hay campo propio: viene dentro de `description`; `netWeight` es la cantidad neta en g/ml cuando existe (`300` en g, pero `0.115` = 115 g **a veces en kg**; ver detalles), pero no siempre está |
| `contenido` | `netWeight` si existe (unidad por `pum`: `/Kilo`→g, `/Litro`→ml); si no, regex sobre `description`. «N UNIDADES X M G» = N×M. `None` si `variable_weight == 1` o «APROX.» |
| `al_peso` | `variable_weight == 1` (peso variable: «…1 KG APROX.», «granel»); en esos casos el `price` es el precio de la pieza/bandeja aproximada y `pum` el €/kg real |
| `precio` | `price.current` (€ del envase) |
| `precio_unidad_base` | parsear `pum`: `"4,98€/Kilo"` → 4.98 (€/kg); `/Kg` igual; `/Litro` → €/l; `/Docena` → €/docena (huevos: no es €/ud, dividir por 12 si hace falta); `/Unidad` → €/ud (en la home: papel higiénico) |
| `en_oferta` | `on_sale or on_promotion` (ver ofertas) |
| `texto_oferta` | `promotion_text` si hay y no es `"Novedad"`; si `on_sale`, `"Antes {price.regular} €"`; si no, `None` |
| `precio_socio` | `None` (no hay precio de socio; sí un «10 % de descuento para suscriptores Condisline Prime» en `flags`, ver nota) |
| `disponible` | `state == "ACTIVE"` (único valor visto; otros estados no observados) |
| `url` | `"https://compraonline.condis.es" + url` (la URL lleva `%` sin codificar y acentos: «clásico»; el navegador la acepta tal cual) |
| `categoria` | `family` («Verduras y hortalizas») o `" > ".join(reversed(category))` («Frescos > Verduras y hortalizas > Tomate»); `section` = nivel 1 |
| `ean` | **no existe** (ni en API ni en ficha) |
| `fecha` | momento de la consulta |

Nota `condis_brand`: en la muestra del tomate todos valían 0 incluidos los de «SIN MARCA»; para marca blanca fiarse de `brand == "CONDIS"`, no de `condis_brand`.

### Ofertas: cómo aparecen

Hay **dos mecanismos distintos**:

| Caso | API (`catalog.content[]`) | DOM / web |
|---|---|---|
| **Precio rebajado** («Oferta», «Antes X €») | `on_sale: true`, `price: {"current": 2.49, "regular": 2.95, "discounted": 2.49}`. `promotion_text` ausente. Ej.: Tomate de untar 500 g (191826): 2,49 € antes 2,95 €; aceite virgen extra Oli Castelló 1 L: 4,99 € antes 7,99 € | insignia roja «Oferta»; precio normal con «Antes» y el precio anterior tachado (`line-through`) en rojo |
| **Promoción por unidades** | `on_promotion: true`, `promotion_text` con el texto; **`price.current` es el precio de una unidad sin descuento**, sin `discounted` | insignia roja «Promoción»; texto rojo bajo el precio |
| Novedad | `is_novelty: true`, `promotion_text: "Novedad"` (no es oferta) | insignia verde «Novedad» |

Textos de `promotion_text` vistos: **`"Segunda Unidad 50%"`**, **`"Segunda Unidad 70%"`**, **`"2ªu  50%,prod.-valor"`** (con **dos espacios** después de «2ªu» y «,prod.-valor» sin espacio), **`"Dto 1.00€ en la unidad"`** y `"Novedad"`. No se vio «Antes» como texto en la API: se deriva de `price.regular` cuando `on_sale`. En el DOM, «Antes» es una etiqueta suelta y el precio anterior va en otro elemento. `has_lowered_price` valió `false` siempre (no fiarse).

Casos: «Tomate Solís frito 350 g» (524739): `price.current 0.95`, `on_promotion`, «2ªu  50%,prod.-valor» → comprando 2 la segunda sale a mitad; para el comparador el precio unitario no cambia (0,95 €). Esto es distinto al precio rebajado (`on_sale`), donde `current` ya es el precio final. En la ficha: `on_sale` → `list_price` 295 / `sale_price` 249 (céntimos); `on_promotion` → `sale_price` 0 o igual a `list_price` y `promotional_info` con el texto.

## Código postal / tienda de recogida (08830)

- **No hace falta CP ni tienda para ver catálogo y precios como invitado**: la sesión anónima navega con `store=718` por defecto. La web no pide el CP al buscar.
- La web tiene un selector «¿Dónde quieres recibir tu compra?» (en el pie, enlace **«Horarios de entrega»**, que es un botón, no un `<a>`): «Recogida en tienda» o «Entrega a domicilio» → «Indica tu código postal» (campo de placeholder «Ej. 08001», botón «Ver horarios disponibles»). Con **08830 aparece «Entrega a domicilio 08830» y la rejilla de franjas horarias** (11-13, 13-15, 17-19, 19-20:30 h; todas «No disponible» en ese momento): **08830 (Sant Boi de Llobregat) está dentro del reparto**. El pie de ese diálogo dice **«Esta pantalla es informativa»**: no fija el surtido ni ninguna cookie. No hubo llamada de red de surtido ni cambió el `store`.
- El estado de la página trae además un diálogo «¡Un segundín! Necesitamos tu CP – Así te garantizamos que veas tu surtido» y los mensajes «El CP introducido no está dentro de nuestro reparto» y «Este producto no está disponible en tu zona»; sale al añadir al carrito (no se probó: no se añade nada al carrito). **No se pudo verificar si el CP 08830 cambia `store` (y por tanto el surtido o los precios)**: lo único medido es que con el `store=718` por defecto los precios son los que ve cualquier invitado. Recomendación: usar `store=718` y documentar que el CP no se fijó; si Alberto detecta diferencias con la web real, repetir la comprobación añadiendo al carrito a mano.
- Cookies de la sesión anónima (`__Secure-authjs.session-token`, `__Host-authjs.csrf-token`, …) las crea la web sola al cargar la home (redirige por `/api/proxy/signin?provider=anonymous` y `/api/auth/callback/anonymous`). **No hay que iniciar sesión ni crear cuenta.**

## Anti-bot

No se observó ninguna señal: ni captcha, ni 403/429, ni desafío en las páginas, la API ni las fichas. La web usa Cookiebot, Google Tag Manager/Analytics, Microsoft Clarity y Empathy (seguimiento), pero ningún Akamai/Cloudflare visible. Señales a vigilar: `status` 403/429 de la API o de la ficha; respuesta que no sea JSON; ficha sin `productInformation`; título distinto de «Condisline, tu Supermercado Online» / «Comprar …». No hay fixture de verificación porque no se vio ninguna.

## Helpers de `comparador/tiendas/base.py`: encajan o no

- `ESTADOS_BLOQUEO`, `clasificar_estado`: **encajan** tal cual (la API y las fichas dan 200; 400 si falta `store`; 404 para páginas inexistentes).
- `JS_FETCH` y `fetch_json(pagina, url)`: **encajan** para la API (GET sin opciones, JSON objeto, `catalog` dentro). La API de Empathy es de otro origen (`api.empathy.co`) y el `fetch` desde la página de Condis funcionó (CORS permitido). Con `urllib` también funciona, así que `fetch_json` es opcional. Para la ficha hay que usar `JS_FETCH` (devuelve texto HTML) y extraer `productInformation`.
- `BOTON_RECHAZAR` y `rechazar_cookies`: **no encajan**: son de OneTrust (`#onetrust-reject-all-handler`) y Condis usa Cookiebot (`#CybotCookiebotDialogBodyButtonDecline`). `rechazar_cookies` tiene el selector fijo; hay que parametrizarlo o hacer otra función. Con la API de Empathy, rechazar cookies no es obligatorio para obtener datos, pero sí para respetar la regla.
- `abrir_navegador`, `Pausador`, `consultar`: sin cambios.

## Recomendación

**C como vía principal** (API de Empathy, `store=718`) para `buscar`; **B solo para `ficha`** (GET de la URL de la ficha y extracción de `productInformation` del `<script>` de Next). `preparar` solo necesita abrir `https://compraonline.condis.es/`, rechazar cookies (Cookiebot) y esperar; si se opta por `urllib`, tampoco haría falta navegador para `buscar`, pero conviene mantener la pestaña para fichas y para vigilar verificaciones. Esperar 2-4 s entre llamadas.

## Cobertura de la lista (10 productos de `lista.csv`, API `store=718`, primera página)

| Producto de la lista | Resultados | Mejor coincidencia en la 1.ª página | Precio | Oferta |
|---|---|---|---|---|
| Brócoli | 4 | Brócoli 1 unidad (191075) | 1,49 € (2,98 €/kg) | no (Brócoli Findus 360 g: «Antes 2,99 €») |
| Pechuga de pollo | 22 | Solomillos de pechuga de pollo 400 g (15174) | 4,20 € (10,50 €/kg) | no |
| Yogur natural | 93 | Yogur Pastoret natural 500 g | 2,55 € (5,10 €/kg) | no; ojo: la primera página mezcla sabores (Yopro) y 6 «natural» de 24 |
| Quinoa | 21 | Quinoa SOS 250 g | 1,95 € (7,80 €/kg) | no |
| Tomate triturado | 8 | Tomate Condis triturado 800 g (524000) / 400 g (524026) | 1,01 € (1,26 €/kg) / 0,75 € | no |
| Atún al natural | 7 | Atún claro Condis natural 3×56 g (536053) | 2,15 € (12,80 €/kg) | Atún claro Calvo natural: «Segunda Unidad 50%» |
| Aceite de oliva | 135 | Oli Castelló virgen extra picual 1 L (110471) | 4,99 € (4,99 €/l) | «Antes 7,99 €» |
| Parmesano | 6 | Parmigiano Zanetti cuña 150 g (345032); Parmigiano Reggiano escamas 100 g | 5,85 € (39,00 €/kg) | no; la 1.ª y la 2.ª son risotto y pasta |
| Huevos | 209 | Huevos Roig gallinas criadas en suelo L 8 ud (170397) | 3,75 € (5,63 €/docena) | «Segunda Unidad 70%» |
| Anacardos | 15 | Anacardo Borges frito y salado 160 g (115080); Anacardos fritos 200 g | 3,39 € (21,19 €/kg) | «Segunda Unidad 50%» |

Los 10 existen en Condis. Además se vieron, con las búsquedas del brief: **hummus** (6 resultados, 1,35-3,75 €; Condis receta clásica 200 g, 1,35 €, 6,75 €/kg), **tomate frito** (30; Solís 350 g, 0,95 €, «2ªu 50 %»; Orlando brik 3×212 g, 1,99 €, «Segunda Unidad 50%»), **clara de huevo** (solo Clara Roig pasteurizada 500 g, 3,85 €, 7,70 €/l; la lista pide un brik de 500 ml) y **tomate** (122).

## Detalles de implementación

- Codificar la consulta con `urllib.parse.quote` («clara de huevo» → `clara%20de%20huevo`; acentos en UTF-8).
- Los acentos salen bien en el JSON; en la consola de Windows se ven como «�» (en Python usar `-X utf8`).
- `price` y `pum` son números/cadenas en euros con coma decimal solo en `pum` («4,98€/Kilo»: sin espacio antes de «€» ni después de la cifra) y en la ficha (`um_price` con espacios iniciales); `price.*` son `float` normales.
- `description` puede traer espacios dobles y finales («TOMATE  FRITO ORLANDO BRIK 3 UNIDADES X 212 G »); normalizar con `" ".join(s.split())`.
- `netWeight` es inconsistente: «300» (g) en unos, «0.115» (kg) en otros (pechuga de pavo 115 g), «0.175» (risotto 175 g), «520» (huevos 8 ud). Mejor no fiarse de él para `contenido` y extraer del nombre; úsalo solo de apoyo.
- `rows` > 24 no probado; con `start`+`rows=24` paginan igual que la web. Para la lista de Alberto basta la primera página por término.
- La URL de la ficha en la API ya incluye locale (`/es_ES`).

## Decisiones de implementación (backend)

- Artículo con `on_sale` y `on_promotion` a la vez: `precio` es el `current` (ya rebajado) y `texto_oferta` es el texto de la promoción.
- Peso variable / «APROX.» con peso en el nombre («4 UNIDADES 800G APROX.»): es un envase, `contenido` del nombre, `al_peso=False`, `precio` = precio del envase. Sin peso en el nombre (o «granel»): `al_peso=True` y `precio` = €/kg de `pum` (sin `pum`, el item se descarta). `current <= 0` se descarta.
