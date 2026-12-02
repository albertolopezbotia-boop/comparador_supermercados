# Mercadona (tienda.mercadona.es): investigación

Investigado el 02/12/2026 con Playwright (Chromium con ventana, perfil persistente), como invitado anónimo, solo lectura. 8 cargas de página y unas 30 llamadas a la API (búsqueda y ficha), con 2,5 s entre ellas. Sin cuenta, sin sesión, sin carrito. **No apareció ningún captcha ni verificación**; sí hay una protección anti-uso-indebido (ver Anti-bot).

**Conclusión principal:** Mercadona tiene una API JSON limpia y completa, **sin clave de API**. La búsqueda (`POST https://tornillos.mercadona.es/search`, un Algolia propio) devuelve por cada producto casi todo lo de la ficha: **EAN, ingredientes, alérgenos, precio, precio por kg/l y precio anterior**. Corrige lo anotado en `docs/diseno.md` §4: **sí hay ingredientes** (`nutrition_information.ingredients`, con HTML mínimo) y EAN. El único pero es que **solo funciona desde el navegador** (o con las cookies del navegador): con `urllib` suelto responde 403 «Uso indebido del servicio». Es la tienda con mejores datos de las investigadas. Surtido propio: casi todo Hacendado y muy poca marca de fabricante; **«parmesano» da 0 resultados**.

## Páginas y fixtures (`tests/fixtures/mercadona/`, ~80 KB)

| Contenido | Origen | Fixture |
|---|---|---|
| Búsqueda «tomate» (61 resultados; guardados los 24 primeros) | `POST https://tornillos.mercadona.es/search` con `{"query":"tomate","wh":"bcn1","lang":"es"}` | `api_busqueda_tomate.json` |
| «clara de huevo» (2) | idem | `api_busqueda_clara.json` |
| «xyzqwe» (0) | idem | `api_busqueda_sin_resultados.json` |
| «hummus» (7: hummus, tofu, tsatsiki, tabulé…) | idem | `api_busqueda_hummus.json` |
| Ficha hummus clásico Hacendado (80858; con ingredientes y alérgenos) | `GET https://tienda.mercadona.es/api/products/80858/?lang=es&wh=bcn1` | `ficha_hummus.json` |
| Ficha tomate cherry (69990; ingredientes vacíos, producto fresco) | idem con `69990` | `ficha_tomate_cherry.json` |

Podados a mano antes de guardar: se quitan `photos` (tiene `thumbnail`), `translations`, `details.suppliers` y `facets` (vaciado). Se conservan `categories`, `nutrition_information` y `price_instructions` completos. Pasados por `tests/fixtures/limpiar.py` (modo por defecto) y `tests/test_limpiar_fixtures.py` pasa (6 tests). Las respuestas no llevan ninguna clave, sesión ni cookie. No hay fixture HTML porque la web es una SPA y no se necesita.

## Cookies

Banner propio con botones «Configuración», **«Rechazar»**, «Aceptar» (`page.get_by_role("button", name="Rechazar")`; no probado un selector CSS). Rechazar solo emite una llamada de métricas propia (`cookie_banner_decision_total`); la API funciona igual sin pulsarlo. `rechazar_cookies` de `base.py` (selector OneTrust `#onetrust-reject-all-handler`) **no sirve** tal cual; hay que pasarle otro selector o usar el rol del botón.

## Código postal 08830 y almacén

- Al cargar la home por primera vez aparece un **diálogo modal «Introduce tu código postal»** (campo «Código postal», botón «Continuar»). Sin CP la web usa el almacén por defecto **`vlc1`** (Valencia).
- Con **08830 (Sant Boi de Llobregat) → almacén `bcn1`**. Al pulsar «Continuar» la web hace `PUT https://tienda.mercadona.es/api/postal-codes/actions/change-pc/?lang=es&wh=vlc1` con cuerpo `{"new_postal_code":"08830"}` y desde ese momento todas las llamadas llevan `wh=bcn1` (y `postal_code=08830` en la home). No hubo error: 08830 está dentro de reparto.
- Se guarda en la cookie **`__mo_da`**, con la estructura `{"warehouse": …, "postalCode": …}` (no es secreta, sin identificadores). El perfil persistente la conserva: en las visitas siguientes no vuelve a salir el diálogo y la web ya va en `bcn1`. También existe `__mo_ui` = `{"language":"es"}` y `__mo_ca` (consentimiento).
- **La API de búsqueda no necesita sesión ni CP: basta el parámetro `wh` en el cuerpo.** `wh` solo cambia el **surtido**, no el precio: «hummus» da 8 resultados en `vlc1` y 7 en `bcn1` (el 17957 solo está en Valencia); los precios comunes coinciden. Sin `wh` responde 200 igualmente (almacén por defecto, no determinado). Recomendación: enviar siempre `"wh":"bcn1"`. `wh=mad1` también responde.
- Para fijar el CP desde el código, en el `preparar` basta con abrir la home con el perfil persistente y, si sale el diálogo, escribir 08830 y pulsar «Continuar». No es imprescindible para la búsqueda si se envía `wh`.

## Búsqueda: enfoque C (API)

`POST https://tornillos.mercadona.es/search`, cuerpo JSON `{"query": "<término>", "wh": "bcn1", "lang": "es"}`, cabecera `Content-Type: application/json`.

- **No necesita clave** (ni `x-algolia-api-key` ni nada parecido): la web envía solo `content-type`. No hay nada que leer de la página en tiempo de ejecución ni nada que guardar. El resto de cabeceras (`x-version`, `x-customer-tab-id`, `x-customer-device-id`, `traceparent`) las pone la web a sus llamadas `tienda.mercadona.es/api/...`; no hacen falta para `tornillos`.
- **Hay que llamarla desde el navegador**: `page.evaluate(fetch(...))` funciona (CORS permitido) y **`contexto.request.post(url, data={...})` de Playwright también (200)**, porque comparte las cookies del perfil (`_abck`, `bm_sz`, antibot de Akamai, ver más abajo). Con `urllib` sin cookies: 403. Se recomienda `contexto.request.post` (no necesita pestaña), o `JS_FETCH` ampliado con método POST (el actual de `base.py` solo hace GET; `fetch_json` tampoco admite POST).
- Respuesta: `{"hits":[…], "nbHits", "nbPages", "hitsPerPage":120, "page":0, "processingTimeMS", "query", "facets", "exhaustiveNbHits", "exhaustiveTypo", "params", "categories"}`. **Los artículos están en `hits[]`.** Devuelve hasta 120 por página (todo cabe en una; «tomate» da 61, «huevos» 100, «queso parmesano» 100). Sin paginar. Sin resultados («xyzqwe»): 200, `hits: []`, `nbHits: 0` (315 bytes).
- Búsqueda tolerante a tildes («brocoli» = «brócoli», 8 resultados) y a plurales, y amplia: «tomate» devuelve gazpacho, atún con tomate y tomate frito; «yogur natural» devuelve también bífidus y griegos; «clara de huevo» solo 2 (claras líquidas pasteurizadas 300 ml y 1 l). El filtrado fino es cosa del emparejador. No pagina por `hitsPerPage`.
- Tamaños: «tomate» 262 KB (61 hits con fotos y traducciones), «hummus» 36 KB.

### Campos de `hits[]` → `Articulo`

Claves de cada hit: `id, ean, slug, brand, limit, badges, origin, photos, status, details, is_bulk, packaging, published, share_url, thumbnail, categories, extra_info, display_name, main_feature, translations, color_variants, unavailable_from, unavailable_weekdays, is_variable_weight, price_instructions, nutrition_information, availability_restrictions, objectID`. (La ficha de `/api/products/<id>/` tiene las mismas claves salvo `main_feature`, `translations` y `availability_restrictions`, y añade `is_new_arrival`.)

`price_instructions` (todos los números van **como cadenas con punto decimal**, salvo `unit_size`, `pack_size`, `total_units`): `unit_price, bulk_price, reference_price, reference_format, unit_size, size_format, is_pack, pack_size, total_units, approx_size, price_decreased, previous_unit_price, is_new, tax_percentage, iva, unit_name, selling_method, unit_selector, bunch_selector, drained_weight, min_bunch_amount, increment_bunch_amount`.

| `Articulo` | Origen |
|---|---|
| `tienda` | `"mercadona"` |
| `id_tienda` | `id` (cadena de 4-5 dígitos; mismo `objectID`) |
| `nombre` | `display_name` («Hummus de garbanzos Hacendado receta clásica»; **no lleva el formato**, a diferencia de Dia/Condis: «Tomate triturado Hacendado», no «… 400 g») |
| `marca` | `brand` (`"Hacendado"`, `"Danone"`, …). **`null` para frescos** (tomate cherry, brócoli, pechuga); en ese caso `None`. En algún caso viene `""` (13 de 61 en «tomate»); tratar vacío como `None` |
| `formato` | `packaging` («Bandeja», «Tarrina», «Pack-6», «Botella»…; **a veces `null`**) y de `price_instructions`: `unit_size`+`size_format` (0,24 kg, 1,0 l, 12,0 ud). Para formato legible: `f"{unit_size} {size_format}"` |
| `contenido` | `unit_size` en `size_format`: `kg` → g (×1000), `l` → ml (×1000), `ud` → unidades. **Es el contenido total del envase** (un pack-6 de yogures 125 g da 0,75 kg; un pack-3 de tomate frito 400 g da 1,2 kg). Para packs: `pack_size` (0,125 kg) × `total_units` (6). Es el campo más fiable de las tres tiendas |
| `al_peso` | Tres casos con `is_bulk` (fresco suelto): **(1)** `is_bulk` y `approx_size` true con `unit_size` (peso aproximado de la pieza o bandeja; brócoli pieza 1,40 € ≈ 0,52 kg, pechugas bandeja ≈ 1,2 kg, también con `is_variable_weight`): **no** es al peso, es un envase al precio de la pieza (`precio` = `unit_price`, `contenido` = `unit_size`). **(2)** `is_bulk` true y `approx_size` false (no visto): `al_peso` true y `precio` = `reference_price` (€/kg, `reference_format` `kg`). **(3)** `is_bulk` y `approx_size` true pero sin `unit_size` (no visto): como el caso 2. Si no hay `reference_price` en kg en los casos 2 y 3, se descarta el producto. Sin `is_bulk` el artículo es un envase normal |
| `precio` | `float(unit_price)` (€ del envase completo o de la pieza/bandeja aproximada) |
| `precio_unidad_base` | `float(reference_price)` por `reference_format`: **`kg`** → €/kg, **`L`** (mayúscula) → €/l, **`dz`/`dc`** (huevos: la docena; `dz` en 24 ud, `dc` en 12 ud, mismo significado: €/docena, ver detalles). Para unidades sueltas no se vio; `bulk_price` es el mismo importe redondeado a 2 decimales (no usar) |
| `en_oferta` | `previous_unit_price` no nulo y **mayor** que `unit_price` (ver ofertas). `price_decreased` valió `false` siempre: no fiarse |
| `texto_oferta` | `"Antes {previous_unit_price} €"` (con `previous_unit_price.strip()`) o `None`. Mercadona no tiene promociones por unidades ni textos de oferta |
| `precio_socio` | `None` (no existe) |
| `disponible` | `published` true y `unavailable_from` nulo (no se vio ningún producto no disponible en las 12 búsquedas probadas); `status` siempre `null` |
| `url` | `share_url` (`https://tienda.mercadona.es/product/69990/tomates-cherry-bandeja`) |
| `categoria` | `categories[0]` anidada: `" > ".join` de los nombres de nivel 0 → 1 → 2 («Fruta y verdura > Verdura > Tomate») |
| `ean` | **`ean`** (13 dígitos, presente en todos los hits vistos) |
| `fecha` | momento de la consulta |

Ejemplo (ya reducido): `{"id":"80858","ean":"8432089108018","brand":"Hacendado","display_name":"Hummus de garbanzos Hacendado receta clásica","packaging":"Tarrina","price_instructions":{"unit_price":"1.05","unit_size":0.24,"size_format":"kg","reference_price":"4.375","reference_format":"kg","previous_unit_price":null,"is_pack":false,…},"nutrition_information":{"allergens":"…","ingredients":"Garbanzos cocidos 59%, aceite de girasol, agua, <strong>pasta de sésamo</strong>, …"}}`

### Ofertas

Solo un mecanismo: **`previous_unit_price`** (cadena con **espacios iniciales**, p. ej. `"        4.10"`; `null` si no hay). Ejemplos del 02/12/2026: aceite de oliva virgen extra Hacendado 1 l (4740): `unit_price "4.00"`, `previous_unit_price "4.10"`; Danone yogur natural (20260): 1,70 € antes 1,99 €. Hay que hacer `.strip()` antes de `float`. **Ojo: `price_decreased` es `false` incluso con precio anterior mayor y `is_new` es el indicador de «Nuevo»**. En 12 búsquedas probadas, varias decenas de hits llevaban `previous_unit_price` (aceite, yogures, huevos); ninguno tenía `price_decreased` true. Ninguna promoción por unidades («2ª al 50 %») ni precio de socio: `precio` ya es el precio final. No se vio ningún caso con `previous_unit_price` menor que `unit_price`.

## Ficha: API de producto

`GET https://tienda.mercadona.es/api/products/<id>/?lang=es&wh=bcn1` → 200 JSON (3,6 KB sin fotos para el hummus). Mismas claves que el hit de búsqueda, así que **para `ficha` no hace falta llamada aparte**: `nutrition_information` y `details` ya vienen en `hits[]`. La llamada aparte sirve solo si se parte del `id` sin haber buscado. Con `contexto.request.get` con las cookies del perfil funciona igual (no probado sin cookies; se asume el mismo 403 que `tornillos`).

- **Ingredientes: `nutrition_information.ingredients`**, cadena con HTML mínimo (`<strong>` marca los alérgenos, a veces con cortes raros: «leche pa<strong>steur</strong>izada»; usar `texto_html` de `base.py` y no cortar por etiquetas). **Vacío (`""`) en frescos** (tomate cherry, brócoli) y en algunos productos; `null` no visto. En el muestreo de «hummus» (7 hits) los 7 traen ingredientes reales; de «tomate» (24 guardados) el tomate fresco y cherry no. Tratar `""` como `None`.
- **Alérgenos: `nutrition_information.allergens`** (HTML: «Contiene <strong>granos de sésamo…</strong>. Libre de <strong>…</strong>»); alguno con «Libre de <strong>x99</strong>» (dato basura de su sistema). Tratar como informativo.
- Resto de `details`: `legal_name` («Hummus de garbanzo»), `description`, `brand`, `origin`, `suppliers[].name`, `usage_instructions`, `storage_instructions`, `production_variant`, `mandatory_mentions`, `danger_mentions`, `alcohol_by_volume`, `is_prepared_by_mercadona` (platos de la tienda). **No hay tabla nutricional** (no se encontró ningún campo con kcal/grasas); solo ingredientes y alérgenos.
- **EAN: sí** (`ean`, 13 dígitos), también en la búsqueda.

## Anti-bot

- **Akamai Bot Manager** (cookies `_abck`, `bm_sz`, `bm_sv`, `ak_bmsc`; POSTs de `sensor_data` a una ruta ofuscada de `tienda.mercadona.es`) y **reCAPTCHA Enterprise invisible** (`google.com/recaptcha/enterprise/anchor`). **No salió ningún captcha ni «verifica que eres humano»** durante la investigación.
- **Señal medida:** `POST` a `tornillos.mercadona.es/search` con `urllib` (sin cookies ni JavaScript) responde **403** con una página HTML: «Uso indebido del servicio. Parece que se está haciendo un uso indebido del servicio. Puedes contactar con Atención al cliente… 800 500 220» e incluye la IP. No se intentó eludirlo (ni reutilizar cabeceras ni cookies a mano): la vía válida es el navegador del perfil. Es una sola respuesta; no se repitió.
- Desde el navegador (página o `contexto.request`): 200 siempre, 30 llamadas seguidas con 2,5 s de pausa, sin 403/429.
- Señales a vigilar: `status` 403/429 → `clasificar_estado` ya lo trata como `VerificacionPendiente`; cuerpo HTML en lugar de JSON; `hits` ausente. Si pasa, parar e informar a Alberto (no resolver nada).

## Helpers de `comparador/tiendas/base.py`: encajan o no

- `ESTADOS_BLOQUEO`, `clasificar_estado`: **encajan** (200 / 403 para el uso indebido). `contexto.request.post` devuelve un `APIResponse` con `.status`, que sirve para `clasificar_estado`.
- `JS_FETCH` y `fetch_json(pagina, url)`: **no encajan** para la búsqueda: son `GET` sin cuerpo y la búsqueda es `POST` con JSON. Hay que añadir una variante con cuerpo, o usar `contexto.request.post(url, data={...})` (200, devuelve `.json()`). Para la ficha (`GET /api/products/<id>/`) sí encaja `fetch_json` desde una página de `tienda.mercadona.es`.
- `BOTON_RECHAZAR`/`rechazar_cookies`: **no encajan** (el banner no es OneTrust). Selector propio o `get_by_role("button", name="Rechazar")`.
- `abrir_navegador`, `Pausador`, `consultar`, `texto_html`: sin cambios.

## Recomendación

**Enfoque C** (API) con las cookies del navegador: `preparar` abre `https://tienda.mercadona.es/` en el perfil persistente, rechaza cookies y, si aparece el diálogo de CP, escribe 08830 y pulsa «Continuar» (`__mo_da` queda guardada con `bcn1`). `buscar` hace `POST tornillos.mercadona.es/search` con `{"query","wh":"bcn1","lang":"es"}` y lee `hits[]`; **`ficha` sale del propio hit** (ingredientes y EAN ya vienen en la búsqueda; ni DOM ni HTML). Mantener 2-4 s entre llamadas. No hace falta B.

## Cobertura de la lista (10 productos de `lista.csv`, `wh=bcn1`)

| Producto | Hits | Mejor coincidencia | Precio | €/ud base | Oferta |
|---|---|---|---|---|---|
| Brócoli | 8 | Brócoli pieza ≈ 0,52 kg (69580) | 1,40 € | 2,70 €/kg | no |
| Pechuga de pollo | 23 | Filetes pechuga corte fino 0,5 kg (3400) | 4,10 € | 8,20 €/kg | no |
| Yogur natural | 52 | Yogur natural Hacendado pack-6 (22313) | 1,00 € | 1,33 €/kg | Danone natural: antes 1,99 € |
| Quinoa | 3 | Quinoa Hacendado 500 g (9430) | 2,65 € | 5,30 €/kg | no |
| Tomate triturado | 15 | Tomate triturado Hacendado 400 g (16044) / 800 g (16043) | 0,55 € / 1,00 € | 1,38 / 1,25 €/kg | no |
| Atún al natural | 4 | Atún listado al natural Hacendado 385 g (12911); claro al natural pack-6 (18018) | 3,00 € / 4,20 € | 11,11 / 11,67 €/kg | no |
| Aceite de oliva | 42 | Aceite de oliva virgen extra Hacendado 1 l (4740) | 4,00 € | 4,00 €/l | antes 4,10 € |
| Parmesano | **0** | «queso parmesano» → 100 hits sin parmesano (rallado mozzarella, grana padano en polvo 100 g 1,65 €); «parmesano rallado» → 80 sin parmesano | | | |
| Huevos | 100 | Huevos grandes L 12 ud (31504) | 3,05 € | 3,05 €/docena | no |
| Anacardos | 4 | Anacardo natural Hacendado 200 g (23365) | 2,70 € | 13,50 €/kg | no |

9 de 10 existen. Además: **hummus** (80858 Hacendado receta clásica 240 g, 1,05 €, 4,375 €/kg; 80862 con pimiento 1,45 €), **tomate frito** (17132 pack-3 400 g, 1,35 €; 17163 receta artesana 560 g, 2,00 €), **clara de huevo** (31309: claras líquidas pasteurizadas 300 ml, 1,70 €; 31312: 1 l, 2,75 €, «antes 2,85 €») y **tomate** (61).

## Detalles de implementación

- Todos los importes del JSON son **cadenas con punto decimal** (`"1.05"`, `"4.375"`); `unit_size` es `float`. El `previous_unit_price` lleva espacios iniciales.
- `reference_format` varía de mayúsculas/minúsculas: `kg`, `L`, `dz`, `dc`. Para `dz`/`dc`: €/docena (`2.625` para 24 ud a 5,25 € = docena); dividir por 12 si hace falta €/ud.
- `size_format` vistos: `kg`, `l`, `ud`.
- Packs: `is_pack` true → `unit_price` es del pack completo, `unit_size` el total (0,75 kg), `pack_size` el de cada unidad (0,125 kg) y `total_units` el número (6). En packs `packaging` es «Pack-6» o `null`.
- `brand` en frescos: `null`; el nombre de marca blanca es **`"Hacendado"`** (las otras marcas blancas de la tienda no se comprobaron).
- `display_name` puede traer espacios; normalizar con `" ".join(s.split())`.
- Los acentos salen bien; en Windows usar `python -X utf8`.
- Los fixtures están podados (ver arriba): `photos`, `translations` y `details.suppliers` no están.
- Las respuestas llevan `photos` (4 tamaños de `prod-mercadona.imgix.net`); no se necesitan.
