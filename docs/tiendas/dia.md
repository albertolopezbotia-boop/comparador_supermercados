# Dia (dia.es): investigación

Investigado el 01/12/2026 con Playwright (Chromium con ventana, perfil persistente), como invitado, solo lectura. Unas 10 cargas de página en total. No apareció ninguna verificación anti-robot.

## Páginas y fixtures (`tests/fixtures/dia/`)

| Página | URL | Fixture |
|---|---|---|
| Búsqueda «tomate» | `https://www.dia.es/search?q=tomate` | `busqueda_tomate.html` (111 resultados, 30 por página) |
| Búsqueda «clara de huevo» | `.../search?q=clara%20de%20huevo` | `busqueda_clara.html` (1 resultado: claras pasteurizadas Ovonatur 500 ml) |
| Búsqueda sin resultados «xyzqwe» | `.../search?q=xyzqwe` | `busqueda_sin_resultados.html` |
| Búsqueda «hummus» | `.../search?q=hummus` | `busqueda_hummus.html` (extra) |
| Búsqueda «tomate frito» | `.../search?q=tomate%20frito` | `busqueda_tomate_frito.html` (extra) |
| Ficha hummus | `/platos-preparados-y-pizzas/hummus-y-guacamoles/p/278849` | `ficha_hummus.html` |
| Ficha tomate frito | `/aceites-salsas-y-especias/salsas-de-tomate-y-pasta/p/128657` | `ficha_tomate_frito.html` |
| API de búsqueda (enfoque C) | `GET /api/v1/search-back/search/reduced?q=tomate&page=1` | `api_busqueda_tomate.json` (CP 08830 ya fijado) |

Los fixtures HTML se limpian con `tests/fixtures/limpiar.py` (redacta `cart_id`, `session_id`, `customer_id`, datos Akamai `ak.*` y cookies `_abck`/`bm_sz`/`bm_sv`); reutilizarlo en las demás tiendas. `busqueda_hummus.html`, `busqueda_tomate_frito.html` y `api_busqueda_tomate.json` son extras no pedidos en el brief.

Cookies: aparece un banner (OneTrust); el botón de rechazar es `#onetrust-reject-all-handler`. El HTML guardado se tomó después de rechazar.

## Dónde están los artículos en la búsqueda (enfoque B: cargar la página)

El HTML contiene `<script id="vike_pageContext" type="application/json">…</script>`. Al parsearlo:

```
INITIAL_STATE.header.searchData
  .total_items            -> int (111 en «tomate», 0 sin resultados)
  .pagination             -> {page_number, page_size: 30, total_pages}
  .search_items[]         -> los artículos (lista vacía si no hay resultados)
  .suggestions, .facets, .applied_filters, .sort, .search_query_id
```

Sin resultados: `search_items == []`, `total_items == 0`, `total_pages == 0` (la página se carga con normalidad, título «Buscador Dia»).

## Enfoque C: API JSON (funciona)

Desde la página ya cargada, `fetch('/api/v1/search-back/search/reduced?q=tomate&page=1')` devuelve **200** con JSON (`credentials` por defecto; mismas cookies de la sesión, no hace falta cabecera especial). Es el endpoint `endpoints.search.client` que figura en `pageContext.endpoints` (`https://www.dia.es/api/v1/search-back`). Claves de primer nivel: `cart, facets, locale, login_status, pagination, query_id, search_items, sort, suggestions, total_items`. Ruta a los productos: **`search_items`** (sin el prefijo `INITIAL_STATE.header.searchData`). Misma forma de artículo que en el HTML. Parámetro `page` para paginar (30 por página). No probado: `page_size`, ni la API sin haber cargado antes una página de dia.es en el mismo navegador (la página real solo llama a `search-insight/…` para analítica, y el HTML ya trae los datos; la API no se invoca al cargar la búsqueda).

**Recomendación:** C como vía principal (una sola carga de `https://www.dia.es/` o de cualquier búsqueda para obtener la sesión/cookies de Akamai, y después `fetch` desde la página para cada producto de la lista: más rápido y JSON sin parsear HTML). B (cargar `/search?q=…` y leer `vike_pageContext`) como respaldo si C devuelve error o no-JSON. Con C el ficheo de ingredientes sigue necesitando cargar la ficha (ver abajo).

## Campos del artículo → `Articulo`

Ejemplo (`search_items[0]` de «tomate»): `{"brand_type":"N","display_name":"Tomate pera bandeja 500 g","image":"/product_images/191011/191011_ISO_0_ES.jpg","l1_category_description":"Verduras","l2_category_description":"Tomates, pimientos y pepinos","object_id":"191011","prices":{"currency":"EUR","discount_percentage":0,"is_club_price":false,"is_promo_price":false,"measure_unit":"KILO","price":1.5,"price_per_unit":3,"strikethrough_price":1.5},"sku_id":"191011","units_in_cart":0,"units_in_stock":144,"url":"/verduras/tomates-pimientos-y-pepinos/p/191011"}`

Claves opcionales (solo en algunos artículos): `brand` (p. ej. «Dia Vegecampo», «Ovonatur»; **ausente en marcas blancas genéricas / sin marca**), `dia_brand` (bool), `allergens` (`[{"name":"Sin gluten"}]`), `stamp_code/stamp_description/stamp_color/stamp_text_color` (sellos como «Novedad», «Mejor valorado»; no son ofertas), `product_info`.

| `Articulo` | Origen |
|---|---|
| `tienda` | `"dia"` |
| `id_tienda` | `sku_id` (igual a `object_id`), como cadena |
| `nombre` | `display_name` |
| `marca` | `brand` si existe, si no `None` |
| `formato` | no hay campo propio: va dentro de `display_name` («… 500 g», «… 3 x 390 g», «… botella 500 ml», «… granel 1 Kg aprox.»); extraer con regex. La ficha trae `product.product_info.subtitle` = «Contenido neto: 390g» |
| `contenido` | derivado de `formato` (3 x 390 g = 1170 g); `None` si es granel |
| `al_peso` | ver «Formatos de precio»: nombre con «granel» / «aprox.» |
| `precio` | `prices.price` (€ del envase; si granel, €/kg) |
| `precio_unidad_base` | `prices.price_per_unit` (€/kg o €/l según `measure_unit`) |
| `en_oferta` | `prices.is_promo_price` |
| `texto_oferta` | no hay campo de texto observado; usar `prices.discount_percentage` si > 0 (p. ej. «-20 %») y `strikethrough_price` (precio anterior). Ofertas no observadas en esta muestra: **verificar con un artículo en promoción** antes de fiar el mapeo |
| `precio_socio` | si `prices.is_club_price` es true, `prices.price` sería el precio Club Dia; **no observado**, hay que verificarlo |
| `disponible` | `units_in_stock > 0` |
| `url` | `"https://www.dia.es" + url` |
| `categoria` | `l2_category_description` (o `l1 > l2`) |
| `ean` | **no está en la búsqueda** (ver ficha) |
| `fecha` | momento de la consulta (ISO 8601) |

### Formatos de precio

- `prices.measure_unit` toma `KILO` (también en la ficha) o `LITRO` (claras de huevo líquidas: price 1.95, price_per_unit 3.9 por litro, 500 ml). Valores no observados (p. ej. unidad) pueden existir.
- Envase normal: `price` es el precio del envase y `price_per_unit` el €/kg o €/l (hummus 220 g: 1.29 € y 5.86 €/kg).
- Granel (p. ej. «Tomate ensalada granel 1 Kg aprox.»): `price` = `price_per_unit` = €/kg (2.89). `al_peso = True`, `precio` = €/kg.
- `strikethrough_price` es igual a `price` cuando no hay oferta.

## Ficha del producto

La ficha (`/<categoria>/<subcategoria>/p/<sku>`) también trae `vike_pageContext`. Estado en `INITIAL_STATE.product`, claves: `allergens, breadcrumb, images, ingredients, instructions, manufacturer_contact, nutritional_info, prices, primary_info, product_info, seo_text, sku_id, units_in_cart, units_in_stock` (y a veces `info_labels`).

- **Ingredientes:** `INITIAL_STATE.product.ingredients.text`, **cadena con HTML** (`<p>…</p>`, `<strong>` para alérgenos). Quitar etiquetas. Ej. tomate frito: «Tomate (25% tomate concentrado), aceite de girasol, azúcar, almidón modificado de maíz, sal y mezcla de especias.». En el DOM aparece bajo el título «Ingredientes» (`data-test-id="text-section-title"`; texto en `#html-container`). Es posible que algunos productos (frescos, granel) no tengan la clave `ingredients`: tratar como `None`.
- **EAN: no aparece** en las fichas revisadas (ni en el JSON ni en el HTML: sin ninguna cadena de 13 dígitos ni clave `ean/gtin`; el JSON-LD `Product` solo trae nombre, imagen, precio y disponibilidad). El `Articulo.ean` y `Ficha.ean` de Dia serán `None`; la identificación es por `sku_id`.
- **Nutrición:** `INITIAL_STATE.product.nutritional_info.nutritional_values` (energía kcal/kJ y lista `values` por 100 g).
- Otros: `allergens` (lista), `product_info.subtitle` («Contenido neto: 220g»).

## Código postal (CP 08830)

- No hace falta CP para ver catálogo y precios: sin elegirlo la búsqueda funciona (la sesión muestra por defecto `cart.postal_code = "28041"`, y el botón de cabecera dice «Elige tu código postal»).
- Precios y resultados de «tomate» **idénticos** con CP 28041 y con CP 08830 (mismo total de 111, mismos primeros precios 1.5, 1.32, 1.99, 0.55, 2.89). La disponibilidad (`units_in_stock`) podría variar por CP: no verificado.
- Cómo fijarlo: clic en «Elige tu código postal» (`.postal-code-button`), escribir en el campo de placeholder «Código postal» y pulsar Enter/«Aceptar». La llamada interna es `PUT https://www.dia.es/api/v1/common-aggregator/save-shipping-address?new_postal_code=08830&skip_dry_run=true` (204, cuerpo `null`). Después `cart.postal_code` en la API pasa a `"08830"`. Se guarda en la sesión/perfil del navegador (con perfil persistente no hay que repetirlo).

## Anti-bot

- Dia usa Akamai Bot Manager (peticiones `POST /mijbvR/...` de sensor desde la página, cookie `_abck`). Con Chromium con ventana, perfil persistente y pocas peticiones **no apareció ningún desafío** en esta sesión, ni en las páginas ni en el `fetch` a la API.
- Señal de verificación: **no observada, desconocida**. Qué vigilar: `response.status` 403 (o 429) en la navegación o el `fetch`, respuesta de `fetch` que no sea JSON (HTML en lugar de JSON), ausencia de `script#vike_pageContext` en la página, o título distinto de «Buscador Dia» / «… - Supermercados DIA». Si ocurre, parar y esperar a Alberto; no resolverlo ni eludirlo. No hay fixture `verificacion.html` porque no se vio ninguna.

## Detalles de implementación

- Codificar bien la consulta (`urllib.parse.quote`), p. ej. «clara de huevo».
- Cuando aparecen acentos en la salida de consola de Windows se ve «�»; el HTML guardado está en UTF-8 correcto.
- Esperar 2-4 s entre cargas de página.
- Los artículos de la búsqueda incluyen productos poco relevantes (la búsqueda es amplia: «tomate» devuelve también pasta, salsas...); el filtrado por relevancia es cosa del emparejador.
