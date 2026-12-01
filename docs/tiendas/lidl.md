# Lidl (lidl.es): investigación

Investigado el 01/12/2026 con Playwright (Chromium con ventana, perfil persistente), como invitado, solo lectura. Unas 12 cargas de página y unas 20 llamadas `fetch` a la API de búsqueda. No apareció ninguna verificación anti-robot.

**Conclusión principal: Lidl.es no tiene el surtido de alimentación completo. Solo muestra una parte pequeña (productos de la semana y básicos, todos «En tienda»), y su búsqueda es semántica: devuelve siempre unos 48 resultados aunque no tengan nada que ver.** De 14 términos de la lista probados, solo 2 tienen producto real (tomate y café). El emparejador tendrá que descartar por nombre y asumir que casi todo «no está en Lidl».

## Páginas y fixtures (`tests/fixtures/lidl/`, 1,4 MB en total)

| Página | URL | Fixture |
|---|---|---|
| Búsqueda «tomate» (respaldo, enfoque B) | `https://www.lidl.es/q/search?q=tomate` | `busqueda_tomate.html`: recortado, solo las 43 casillas con `data-grid-data` (sin CSS, scripts ni OneTrust) |
| API de búsqueda «tomate» (enfoque C) | `GET /q/api/search?assortment=ES&locale=es_ES&version=v2.0.0&q=tomate` | `api_busqueda_tomate.json` |
| API «clara de huevo» | idem | `api_busqueda_clara.json` (sin ningún producto de claras) |
| API sin sentido «xyzqwe» | idem | `api_busqueda_sin_resultados.json` (**no está vacía**: unos 34 productos irrelevantes, `numFound` 48) |
| API «hummus» y «tomate frito» (extras) | idem | `api_busqueda_hummus.json`, `api_busqueda_tomate_frito.json` (sin hummus ni tomate frito) |
| Ficha salsa de tomate (solo precio Lidl Plus) | `/p/baresa-salsa-de-tomate-receta-artesana/p11102846` | `ficha_salsa_tomate.html`: solo `__NUXT_DATA__` y JSON-LD |
| Ficha pizza de pollo (precio normal y Plus) | `/p/chef-select-pizza-de-pollo/p11138902` | `ficha_pizza_pollo.html`: solo `__NUXT_DATA__` y JSON-LD |

No hay ficha de hummus ni de tomate frito porque Lidl no vende esos productos en la web; se usaron las dos fichas más parecidas. Las búsquedas «clara», «xyzqwe», «hummus» y «tomate frito» se guardan solo como JSON de la API (los HTML originales pesaban 2 MB cada uno y no aportaban nada). Los JSON se podaron sin `xPayload`, `tracking` ni puntuaciones cifradas, y `regionsV2` (mapa provincia a región de precio) solo se conserva en el primer producto. El recorte y la poda se hacen con `python tests/fixtures/limpiar.py --recortar-lidl-busqueda|--recortar-lidl-ficha|--podar-json FICHERO` (funciones `recortar_html` y `podar_json_busqueda`). Todo pasó además por `limpiar_html`; se comprobó con búsquedas que no quedan cookies de sesión, ids de carrito/sesión, tokens ni JWT.

Cookies: banner OneTrust; botón de rechazar `#onetrust-reject-all-handler` («Rechazar todo»). Los HTML se guardaron después de rechazar (el recorte ya no conserva el banner).

## De dónde salen los datos

Hay tres vías. La mejor es la API.

### Enfoque C: API JSON (funciona, recomendada)

`GET https://www.lidl.es/q/api/search?assortment=ES&locale=es_ES&version=v2.0.0&q=<término>` devuelve **200**, `content-type: application/mindshift.search+json;version=2` (es JSON). Desde la página de búsqueda ya cargada, `fetch('/q/api/search?...')` funciona sin cabeceras especiales (mismas cookies de navegador). Es la misma URL que el propio HTML publica en `__NUXT_DATA__` (enlaces de ordenación y filtros). La página, al cargar, no la invoca por `fetch` (el HTML ya viene con los datos), así que se probó llamándola a mano. **No probado:** llamarla sin haber cargado antes una página de lidl.es.

Forma de la respuesta (claves de primer nivel): `type, version, engine, id, q, locale, assortment, resultType, masterQuery, numFound, offset, fetchsize, maxfetchsize, sort, sorts, facets, items, breadcrumbs, details, teasers, advisors, xPayload`.

- `numFound`: total (47 a 53 en todas las consultas probadas, también en las absurdas).
- `fetchsize`: 36 por defecto (35 o 34 `items` reales por consulta; hay alguna entrada que no es producto). `offset` y `fetchsize` existen en la respuesta (`maxfetchsize: 1000`); no se probó paginar. Una consulta con `q=` vacío y `fetchsize=1000` devolvió `numFound` 663 pero solo 60 `items`, y la mayoría no son alimentación.
- `items[]`: cada uno `{resultClass, type: "product", code, label, url, xPayload, gridbox, tracking}`. **Los datos del producto están en `items[i].gridbox.data`** (el `code` coincide con `erpNumber`). `xPayload` y `tracking` solo traen puntuaciones cifradas y datos de analítica; se ignoran.
- `facets[]`: categoría, disponibilidad, precio, marca, opiniones, `store` («En tienda») y novedades. Las categorías de la faceta no incluyen alimentación (solo moda, hogar, mascotas…), así que no sirven para filtrar comida.

### Enfoque B: cargar la página y leer el HTML

El HTML de `/q/search?q=…` contiene:

- `<script type="application/json" id="__NUXT_DATA__">`: estado de Nuxt serializado con el formato «devalue» (lista plana con referencias por índice; hay que resolverlo, es incómodo). Incluye la respuesta de búsqueda (`numFound`, `products`).
- Atributos `data-grid-data="…"` en cada casilla de producto: el mismo objeto `gridbox.data` en JSON escapado como HTML (`html.unescape` y `json.loads`). En `busqueda_tomate.html` hay 43. Es la vía de respaldo más sencilla.
- No hay JSON-LD de productos en la búsqueda (solo Organization).

Las casillas se pintan de forma perezosa: el DOM mostraba unos pocos productos con enlace completo, así que mejor usar los atributos/JSON que los selectores visuales.

### Ficha

La ficha `/p/<slug>/p<erp>` trae `__NUXT_DATA__` (objeto con `eans`, `ians`, `erpNumber`, `keyfacts`, `price`, `lidlPlus`, `regionsPrices`, `stockAvailability`, `storeFacts`, `info`, `media`…) y un JSON-LD `Product` con `sku`, **`gtin13`**, `description`, `name`, `brand`, `offers` (`price`, `availability: "InStoreOnly"`). La página llama a `GET /p/api/gridboxes/ES/es?erpNumbers=<erp>` (200); no se guardó su cuerpo, y es probable que devuelva el mismo `gridbox.data` por número ERP (no verificado).

## Campos del artículo → `Articulo`

Ejemplo (`items[i].gridbox.data`, «Tomate ensalada granel»): `fullTitle: "Tomate ensalada granel"`, `title`, `erpNumber: "11151093"`, `canonicalUrl: "/p/tomate-ensalada-granel/p11151093"`, `category: "F+V"`, `price: {price: 2.29, oldPrice: 2.39, packaging: {text: "A granel"}, discount: {percentageDiscount: 4, deletedPrice: 2.39, showDiscount: true, …}}`, `lidlPlus: []`, `store: true`, `online: false`, `stockAvailability.badgeInfo.badges: [{text: "En tienda", type: "IN_STORE"}]`, `keyfacts.wonCategoryPrimary: "Mundos de necesidad/Comida y cerca de la comida/Frutas y hortalizas/Verduras"`, `brand` (ausente en frescos).

| `Articulo` | Origen |
|---|---|
| `tienda` | `"lidl"` |
| `id_tienda` | `erpNumber` (cadena; igual a `productId`/`code`) |
| `nombre` | `title` (sin la marca; `fullTitle` lleva la marca delante: «BARESA Salsa de tomate…») |
| `marca` | `brand.name` si existe y no es `"-"`; si no, `None`. En marcas blancas (Realvalle, Deluxe, Favorina, Bellarom, Baresa…) viene con mayúsculas variables |
| `formato` | `price.packaging.text`; si `price.price` no existe (solo precio Plus), `lidlPlus[0].price.packaging.text`. Valores vistos: «560 g», «2x90 g», «3 x 78 g (3 x 43 g peso escurrido)», «1kg», «2,5kg», «580 ml», «1 l», «Ud», «A granel», «Aprox.650 g», «Apro.600 g», «Aprox. 190-360g», y erratas como «150/g». Hay que normalizarlo con regex |
| `contenido` | derivado de `formato`; `None` si «A granel», «Ud» o rango |
| `al_peso` | `formato == "A granel"` (el precio es €/kg). «Aprox.650 g» es una pieza de peso variable con precio por pieza: no es al peso, pero el contenido es aproximado |
| `precio` | precio normal, ver abajo |
| `precio_unidad_base` | **no viene** (`basePrice` solo trae `{"prefix": false}`; 0 de 41 productos con texto): calcular desde `precio` y `contenido` |
| `en_oferta` | `price.discount.showDiscount == true` (en la muestra siempre con `oldPrice > price`) |
| `texto_oferta` | `f"-{price.discount.percentageDiscount} %"` y/o `discount.discountText` si existe («Bajada permanente»; «SUPERPRECIO» aparece con `showDiscount` falso, no es rebaja). `price.oldPrice`/`discount.deletedPrice` = precio anterior. La fecha de fin está en `regionsPrices["1"].currentPrice.endDate` (las ofertas rotan por semana, fin habitual domingo) |
| `precio_socio` | precio Lidl Plus: `lidlPlus[0].price.price` |
| `disponible` | `store == true` (todos los alimentos son «En tienda»; ver abajo). `availabilityIndicator` es 0 en todos los alimentos y 3 en no alimentación online |
| `url` | `"https://www.lidl.es" + canonicalUrl` (sin fragmento `#…` de seguimiento, que sí aparece en el `href` del DOM) |
| `categoria` | `keyfacts.wonCategoryPrimary` (última o dos últimas partes: «Frutas y hortalizas > Verduras»); `category` suelto es solo `Food` o `F+V` en alimentación |
| `ean` | **no en la búsqueda**; en la ficha: `eans[0]` / JSON-LD `gtin13` |
| `fecha` | momento de la consulta |

Filtrar no alimentación: se queda con `gridbox.data.store == true` (y `category` en `Food`/`F+V`). Los productos de bazar (`category` = «Categorías/…», `online: true`, `store: false`) no interesan; algunos devuelven `store: null`.

### Precio normal frente a precio Lidl Plus

Tres casos observados:

1. **Sin Plus** (mayoría): `price.price` es el precio actual (con `oldPrice` y `discount` si hay rebaja pública); `lidlPlus == []`.
2. **Precio normal y Plus a la vez** (pizza de pollo): `price.price = 2.65` (normal), `lidlPlus[0].price.price = 2.09` (rótulo «Con Lidl Plus», `highlightText: "-21%"`).
3. **Solo precio Plus visible** (salsa de tomate, tomate canario malla, caldo de pollo, lomo de cerdo, postre, trufas: 6 de 47): `price` **no tiene** `price`; solo `lidlPlus[0].price.price` (1.49 en la salsa). El precio normal es el tachado: `regionsPrices["1"].currentLidlPlusPrice.price.oldPrice` (= `discount.deletedPrice`, 1.85 en la salsa; en la página aparece tachado). Regla: `precio = price.price` si existe, si no ese `oldPrice`; `precio_socio = lidlPlus[0].price.price`.

Aviso: `oldPrice` puede ser menor que `price` sin que exista `discount` (patata para freír: 3.87 con `oldPrice` 3.74, subida de precio); no es oferta. Mientras no se sepa cómo se comportan otros casos, `en_oferta` solo con `discount.showDiscount`.

## ¿Surtido completo o parcial? Parcial, y muy parcial

La búsqueda es semántica (motor `ldt-searcher`) y siempre rellena con resultados parecidos aunque sean irrelevantes: «xyzqwe» devuelve 48 productos (mejillones, caldo, ropa para bebé…), «lentejas» devuelve camisetas. No existe estado «sin resultados» (`numFound` nunca es 0). Hay que juzgar por el nombre. Comparación con 10 productos de `lista.csv` más los 4 términos de la tarea (alimentación en tienda, relevante):

| Término | ¿Producto real en Lidl.es? | Qué sale |
|---|---|---|
| Tomate | Sí, 4 | tomate ensalada granel 2,29 €/kg, cherry 500 g, cherry rama 300 g, rama granel; canario malla 1 kg solo con precio Plus |
| Café | Sí, 5 | Bellarom molido y en grano (250 g, 500 g) |
| Brócoli | No | (peluche de brócoli) |
| Huevos | No | pasteles de yema, utensilios |
| Pechuga de pollo | No | pollo kebab, roti de pollo asado |
| Yogur natural | No | yogurtera y ropa |
| Parmesano | No | |
| Arroz integral | No | arroz negro Chef Select, baguetina integral |
| Lentejas | No | ropa |
| Atún al natural | No | |
| Aceite de oliva | No | ollas (la salsa de tomate lleva 15 % de aceite de oliva) |
| Clara de huevo | No | |
| Hummus | No | |
| Tomate frito | No | solo una salsa de tomate «receta artesana» 560 g |

En total se vieron unos 47 alimentos distintos en todas las consultas: fruta y verdura a granel (plátano, piña, pomelo, calabacín, calabaza, cebolla, cebolleta…), carne y pescado de Realvalle/Ocean Sea, dulces de Navidad, café Bellarom, galletas, algún básico. No se pudo enumerar el surtido de alimentación completo: la consulta vacía no devuelve la lista entera y las categorías de la faceta no incluyen comida. Lidl.es tiene más productos de alimentación en tiendas físicas que los que publica en la web; los precios publicados son los de tienda.

## «En tienda» y zona

- Todos los alimentos llevan la etiqueta `IN_STORE` («En tienda») y `online: false`: no se venden por internet, solo muestran precio de tienda. La no alimentación online tiene `online: true`, `availabilityIndicator: 3` y precios por zona (`zones: {BAL, CAN, PEN}`).
- **El precio de los alimentos no depende de la tienda ni del CP en la peninsula.** `regionsPrices` está indexado por «región de precio»: solo la clave `"1"` trae precio (la `"2"` aparece en alguna fila, sin precios, probablemente Canarias). `regionsV2` mapea las 59 provincias/áreas a esa región: Barcelona (id 26), Madrid y el resto peninsular → región de precio `1`; Canarias → sin región de precio.
- Comprobación: sin tienda elegida y con tienda elegida (08830) la API devolvió **los mismos precios** para «tomate».
- Cómo fijar 08830 (no hace falta para obtener precios): botón de cabecera «Selecciona tu tienda para ver tus ofertas» → campo «Código postal o ciudad» → escribir `08830` → elegir «08830 Sant Boi de Llobregat» → «Marcar como tienda favorita» en «C/ Riera Basté, s/n, 08830 Sant Boi de Llobregat» (0,8 km). No pide cuenta. Queda guardado en el navegador (cookies `st`, `wh`, `zn`, `ar`, `regiogeo`; con perfil persistente no hay que repetirlo). La llamada de búsqueda no envía la tienda.
- Recomendación: no fijar tienda; usar la web como invitado. En el informe de precios decir que son de tienda, comunes en la península.

## Ficha del producto

- **Ingredientes: no hay.** La ficha de salsa de tomate y la de pizza no traen texto de ingredientes ni alérgenos ni tabla nutricional en HTML ni en `__NUXT_DATA__` (`info.infoTabs` y `info.features` vacíos); la información está solo en la foto de la etiqueta. Lo único textual es `keyfacts.description`, una o dos viñetas de marketing («15% aceite de oliva.», «Cocida al horno de piedra.») y a veces origen/categoría («Categoría: I. Origen: Países Bajos.» en frescos). `Ficha.ingredientes` será `None` en Lidl.
- **EAN: sí.** `eans[0]` en `__NUXT_DATA__` y `gtin13[0]` en el JSON-LD `Product` (ej. salsa de tomate 4335619025080; pizza 4335619026421).
- Disponibilidad: JSON-LD `offers[0].availability = "InStoreOnly"`.

## Anti-bot

- Banner OneTrust y scripts de analítica (Kameleoon, Dynatrace, tracking propio); ninguna cookie de Akamai/PerimeterX/Cloudflare observada. Con Chromium con ventana, perfil persistente y pocas peticiones **no apareció desafío** ni en las páginas (todas 200) ni en las llamadas `fetch` a la API.
- Señal de verificación: **no observada**. Vigilar: estado 403/429 en la navegación o el `fetch`, `content-type` distinto de `application/mindshift.search+json`, ausencia de `__NUXT_DATA__`, o un título distinto de «Resultados en Lidl.es para: …». Si ocurre: parar y esperar a Alberto; no resolverlo. No hay fixture de verificación.

## Recomendación

- **Vía principal: enfoque C** (una carga de cualquier página de lidl.es para tener cookies y luego `fetch` de `/q/api/search?...&q=<término>` por cada producto de la lista, con 2-4 s entre llamadas); leer `items[].gridbox.data`. **Respaldo: B** (cargar `/q/search?q=…` y parsear los `data-grid-data`).
- Filtrar siempre: `store == true`, y descartar por nombre lo que no contenga el término (la búsqueda nunca está vacía).
- Para la mayoría de la lista el resultado será «no disponible en Lidl»; el comparador no debe tratarlo como error.
- Calcular €/kg y €/l desde `precio` y `formato`; el campo no viene.
- Ficha solo si se necesita EAN (ingredientes no existen en Lidl).

## Detalles de implementación

- Codificar la consulta con `urllib.parse.quote`; el JSON y el HTML vienen en UTF-8 (la consola de Windows muestra «�»).
- Marcas: `brand.name` puede venir con símbolos de marca registrada («SILVERCREST®») o ser `"-"`.
- El orden de los resultados con la misma consulta puede variar ligeramente entre llamadas.
- Los precios caducan por semana (`endDate`); un precio guardado puede quedar desfasado a partir del domingo.
