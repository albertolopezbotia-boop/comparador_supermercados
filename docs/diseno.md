# Diseño — Comparador de supermercados (fase 1)

Fecha: 01/12/2026 · Estado: **aprobado por Alberto el 01/12/2026** (con el ajuste de las ofertas por unidades según la caducidad, §6.2)
Fuentes: `PROYECTO_comparador_super.md` (brief original), la conversación de diseño con Alberto del 01/12/2026 y `docs/lista_semanal_2026-12-01.md` (su lista real, solo en local: no se sube al repositorio).

Leyenda: **[decidido]** lo ha decidido Alberto. **[propuesta]** es una decisión de diseño de Claude que Alberto puede corregir.

> Cambios respecto al brief original: las tiendas pasan a ser Dia, Lidl y Condis (no Mercadona ni Alcampo). La salida es una página web, no solo un CSV. La valoración se hace por ingredientes, sin Nutri-Score. Se aceptan productos alternativos (TM7, hecho en casa).

## 1. Para qué sirve

Cada semana Alberto parte de su lista de la compra y quiere saber qué hay disponible y a qué precio en los súper que tiene cerca, y cómo de saludable es cada opción, para decidir dónde comprar. Prefiere lo más saludable aunque sea algo más caro, pero quiere ver siempre la opción más barata y decidir él. Compra en tienda física (la recogida en tienda también le vale). Tiene una Thermomix TM7, así que a veces le conviene comprar un producto menos elaborado y prepararlo en casa.

Fases posteriores: contar lo que de verdad paga con las tarjetas de fidelización (descuentos, promociones, vales). Ejemplo: si suele comprar yogur de marca blanca y esa semana el Danone le devuelve el importe en un vale, el comparador debe recomendárselo. Si para eso hacen falta usuarios y contraseñas, se decidirá cómo en la fase 2. La fase 1 deja el hueco preparado en los datos.

## 2. Objetivos, no objetivos y antiobjetivos

**Objetivos de la fase 1**
- Un comando lee la lista semanal, consulta **Dia, Lidl y Condis** como invitado (CP 08830) y genera una **página web** que se abre en el PC **[decidido]**:
  1. **Producto a producto**: para cada producto de la lista, las opciones de cada tienda ordenadas por precio y por valoración saludable, indicando la tienda.
  2. **Propuestas de cesta**: la cesta completa en cada tienda, con su total y su valoración («la más barata, aunque no la más saludable» / «la más saludable, aunque X € más cara»). Además, la combinación más barata y la más saludable repartidas entre tiendas.
  3. **Lista de la compra por tienda** para ir a comprar: producto concreto, marca, formato, cuántos y precio, por secciones **[decidido]**.
- Contemplar las alternativas «versión TM7» y «hecho en casa».
- Lista completa (~80 productos) en menos de 10 minutos, con los tests pasando.

**No objetivos de la fase 1**
- Tarjetas de fidelización, cupones, puntos, vales y precios de socio (incluido Lidl Plus), y cualquier usuario o contraseña.
- Llenar carritos online o comprar.
- Mercadona, Alcampo y Caprabo. Lo investigado de Mercadona y Alcampo se conserva (§4) para activarlas más adelante como «tiendas con coche».
- Versión para el móvil (la página se diseña pensando en él, pero se valida en el PC), servidor, tarea programada del domingo, histórico con alertas y enlace con el plan dietético.

**Antiobjetivos** (fallo aunque técnicamente funcione)
- Recomendar lo más barato ignorando la calidad, o esconder la opción barata.
- Dar precios de otra zona en lugar de los del 08830.
- Que una tienda que falla tumbe la ejecución.
- Guardar credenciales, saltarse verificaciones anti-robot o hacer tantas peticiones que parezca abuso.
- Presentar precios de semanas anteriores como actuales.

## 3. Restricciones

- Todo en español: código, interfaz y documentos.
- Sin contraseñas ni tokens en el código ni en el repositorio.
- Pocas peticiones, con pausa y caché. Uso personal, solo precios públicos.
- Un módulo por tienda con `buscar(termino) -> list[Articulo]`. Si una tienda falla, se sigue con las demás y se avisa en la página.
- Cada precio se guarda con su fecha.
- Navegador automático **visible** en el PC de Alberto **[decidido: «lo más funcional»]**. Si una tienda pide una verificación, la resuelve Alberto. Si no la resuelve, esa tienda se marca como fallida.
- Flujo de trabajo: diseño → plan (`docs/plan.md`) → TDD → ejecución por tareas con agentes y revisión → revisión final (§8).

## 4. Lo que se sabe de las tiendas (comprobado el 01/12/2026)

| Tienda | Fase | Datos | Notas |
|---|---|---|---|
| **Dia** (dia.es) | 1 | JSON dentro de la página de búsqueda (`<script id="vike_pageContext">` → `INITIAL_STATE.header.searchData.search_items`): nombre, marca, `prices.price`, `price_per_unit`, `measure_unit`, `is_promo_price`, `is_club_price`, `units_in_stock`, url. La ficha trae ingredientes y nutrición. | Akamai Bot Manager. Catálogo visible sin CP. |
| **Condis** (compraonline.condis.es) | 1 | Tienda online completa: precio, €/kg, ofertas («Antes X €», «2ª unidad 50 %»), carrito. | Falta comprobar: estructura de datos, ficha (¿ingredientes?), CP y protección. |
| **Lidl** (lidl.es/q/search?q=…) | 1 | Muestra alimentación con precio, precio Lidl Plus y formato, marcados «En tienda» (no se vende online). | Falta comprobar: estructura de datos, si están todos los productos o solo una parte, ficha (¿ingredientes?) y precio por zona. Banner de cookies: rechazar. |
| Mercadona | más adelante | Búsqueda en servicio aparte (`tornillos.mercadona.es/search`). Sin ingredientes en la ficha. Almacén por defecto `vlc1`. | Akamai. |
| Alcampo | más adelante | `window.__INITIAL_STATE__` → `data.products.productEntities`. Región por defecto «Vaguada» (Madrid). | AWS WAF. |
| Open Food Facts | 1 | Ingredientes cuando la tienda no los da (por código de barras o nombre). | Limita búsquedas anónimas (503). Con caché. |

Los nombres de campos y rutas son los vistos ese día. **La primera tarea de cada tienda es verificarlos** (agente investigador, §8).

## 5. Enfoques considerados

**Lectura de tiendas**
- A. Llamadas HTTP directas a los servicios internos. Rápido, pero probablemente bloqueado por la protección anti-robots.
- B. Navegador automático que abre cada búsqueda y lee los datos de la página. Seguro pero lento.
- **C. Mezcla [decidido].** Playwright + Chromium visible: abre cada tienda una vez, fija el 08830 y pide los datos de cada búsqueda desde la propia página, con pausas. Si una tienda no lo permite, carga la página de búsqueda y lee su JSON (B).

**Salida**
- Solo ficheros (CSV + resumen). Insuficiente para lo que Alberto quiere ver.
- **Página web estática generada en cada ejecución [propuesta, a partir de lo que pidió Alberto].** Un HTML autocontenido (sin servidor) que se abre en el navegador del PC. Fácil de llevar al móvil más adelante (sincronizándolo o publicándolo).
- Aplicación web con servidor. Innecesaria en la fase 1, porque Alberto solo consulta y no edita. Se reconsidera si en el futuro quiere editar la lista o tachar desde el móvil.

## 6. Diseño

### 6.1 Entradas

- **`lista.csv`** **[propuesta]**: `producto, cantidad, unidad, seccion, alternativa_tm7 (opcional), comprar (si/no, por defecto si), notas`. Unidades: `g, kg, ml, l, ud, bandeja, bolsa, bote, brik, tarrina, paquete, lata, loncha, manojo, cucharada, pieza`. Los «Básicos (mirar en casa)» van con `comprar = no` y salen como recordatorio. La lista del 01/12/2026 se entrega ya convertida.
- **`config/pesos_medios.csv`** **[propuesta]**: peso medio por pieza (calabacín ≈ 300 g, huevo ≈ 60 g…), editable.
- **`config/transformaciones.csv`** **[decidido]**: empieza solo con `parmesano rallado → parmesano/grana padano en cuña → rallar en TM7`. Apuntado, sin activar: `harina de avena → copos de avena`.
- **`config/recetas.yaml`** **[decidido]**: empieza solo con el yogur natural (1 L de leche entera + 1 yogur → 8 yogures).
- **`config/penalizaciones.yaml`** (§6.3) y **`config/ajustes.toml`** (CP, tiendas activas, pausas, caché, rutas).

### 6.2 Coste

- Se normaliza el formato de cada artículo a g, ml o ud.
- **Coste de la semana [decidido]**: envases enteros necesarios (redondeando hacia arriba) × precio. Para productos «al peso», la cantidad exacta × €/kg. Se muestran también el €/kg o €/l como referencia y lo que sobra.
- Ofertas visibles sin ser socio: un precio rebajado sin condiciones se usa tal cual (`en_oferta`). Las de tipo «2ª unidad 50 %» o «3x2» **[decidido: depende del producto]** se aplican si la semana ya necesita esos envases, **o si los envases de más se consumirán antes de caducar**. Cálculo **[propuesta]**: semanas que dura lo comprado = cantidad comprada ÷ cantidad semanal de la lista. Se compara con la vida útil típica de su categoría, sacada de `config/vida_util.csv`, editable (las webs no dan la fecha de caducidad). Valores orientativos: fruta y verdura 1 semana; carne y pescado frescos 0 (congelar, salvo que Alberto lo marque); lácteos frescos 2; huevos 3; pan 0; conservas, legumbres, arroz, pasta y harinas 26 o más; congelados 12. Si encaja, la página lo propone («3x2: compra 3, te duran 3 semanas, ahorras X €»). Si no encaja, lo muestra solo como aviso. Las ofertas que no se pueden interpretar también se muestran como aviso. Los precios de socio (Lidl Plus, Club Dia) se guardan pero no se aplican.
- Se permite cambiar de marca **[decidido]**.

### 6.3 Valoración saludable **[decidido: por ingredientes, sin Nutri-Score]**

La valoración se calcula a partir de la lista de ingredientes, penalizando lo que Alberto no quiere:

- **Penalizaciones fuertes** **[decidido]**: azúcares añadidos (azúcar, jarabes de glucosa o fructosa, dextrosa, maltodextrina, siropes…) y aceites refinados (girasol, palma, palmiste, colza, soja, «aceites vegetales»).
- **«Y demás»: lista inicial propuesta, editable** **[propuesta]**:
  - Fuertes: edulcorantes; grasas hidrogenadas.
  - Medias: harinas refinadas (en productos que se esperan integrales); conservantes, colorantes y potenciadores del sabor (E-2xx, E-1xx, E-621…); aromas.
  - Leves: espesantes, emulsionantes y estabilizantes; demasiados ingredientes (más de 5).
- Puntuación de 0 a 10: se parte de 10 y se resta por cada penalización. Se muestra con una etiqueta (verde/ámbar/rojo) y **el motivo** («lleva azúcar añadido y aceite de girasol»).
- Fruta, verdura, carne, pescado y huevos frescos sin elaborar → 10, sin ingredientes que leer.
- Sin ingredientes disponibles (ficha incompleta y nada en Open Food Facts) → «sin datos», que se muestra así y se ordena justo detrás de las opciones que sí tienen valoración **[propuesta]**.
- Las palabras clave y los pesos van en `config/penalizaciones.yaml`, para que Alberto pueda ajustarlos.

### 6.4 Alternativas

La versión TM7 y la hecha en casa se comparan como opciones del mismo producto. Su coste es el de lo que se compra (en la receta, prorrateado por rendimiento) y llevan un aviso de que hay que prepararlas.

**[decidido por Alberto el 01/12/2026]** Las alternativas TM7 y casera son **solo sugerencias**: no entran nunca en las cestas calculadas. Se muestran en su producto, y Alberto puede elegirlas a mano en la página (§6.6).

### 6.5 Cestas

- **Cesta por tienda**: para cada tienda, la mejor opción de cada producto, en dos versiones: la más barata y la más saludable. Total, valoración media y productos que esa tienda no tiene (marcados, sin inventar su coste).
- **Lidl solo como ofertas de la semana [decidido por Alberto el 01/12/2026]**: su web publica solo unos 50 productos de alimentación (ofertas y novedades) y sin ingredientes. Lidl **no tiene cesta propia** y no entra en las combinaciones entre tiendas. Los artículos de Lidl que casan con la lista aparecen como opción informativa en «producto a producto», con el precio normal y el de Lidl Plus. Además se muestran en una sección «Ofertas de Lidl esta semana».
- **Combinación entre tiendas**: la más barata y la más saludable eligiendo la mejor tienda de cada producto.
- **Etiquetas comparativas**: «la más barata», «la más saludable», «X € más cara que la más barata», «valoración X/10».
- Desempates: en la versión saludable, el más barato; en la barata, el más saludable.
- **Elección de cesta [decidido por Alberto el 01/12/2026]**: no hay cesta fija por defecto. Alberto elige entre las tres cestas (combinación Dia + Condis, solo Dia, solo Condis), cada una en su versión más sana o más barata. La lista de la compra sale de la cesta elegida. Mientras no elija, la página abre en la combinación más sana, y recuerda su última elección en el navegador.

### 6.6 La página web **[decidido en lo esencial; detalle de UX a cargo del agente UX]**

Un único `comparador_AAAA-MM-DD.html` autocontenido en `salidas/`, que se abre solo al terminar. Secciones:
1. **Cabecera**: fecha de los precios, tiendas consultadas y avisos (tienda fallida, productos sin encontrar o para revisar).
2. **Cestas**: tarjetas por tienda y combinaciones, con total y valoración.
3. **Producto a producto**: por secciones de la lista. Para cada producto, sus opciones con tienda, artículo, formato, envases, coste, €/kg, oferta, valoración con su motivo y enlace a la ficha. Se puede ordenar por precio o por valoración.
4. **Lista de la compra por tienda**: según la cesta elegida, lista para llevar.
4b. **Ofertas de Lidl esta semana**: artículos de Lidl que casan con productos de la lista, con su precio normal y Lidl Plus, y la diferencia con la mejor opción de Dia o Condis.
5. **Básicos para mirar en casa**.

Pensada «mobile-first» aunque se valide en el PC. Sin dependencias externas en tiempo de ejecución.

**Aspecto [decidido por Alberto el 01/12/2026]**: el del boceto v2 (`docs/ux/boceto-v2.html`). Es un formato app de una columna con barra de pestañas abajo (Cestas, Productos, Lista, Lidl). Los productos se muestran en tarjetas «cara a cara» con la diferencia en grande, hay chips de filtro con contador y el color principal es verde. Las secciones anteriores se reparten entre esas pestañas.

**Edición en la página [decidido por Alberto el 01/12/2026]**: sobre la cesta elegida, Alberto puede:
- quitar un producto de la lista;
- cambiar un producto por otra de sus opciones, incluida su alternativa TM7 o casera (por ejemplo, queso rallado → cuña);
- reducir o aumentar las unidades (por ejemplo, de 8 a 6 yogures).

Los totales, los envases y la lista se recalculan al momento con JavaScript dentro del propio HTML, sin servidor. Para ello la página lleva incrustados los datos de cada opción: precio por envase, contenido, oferta aplicable y valoración. Los cambios se guardan en el navegador (localStorage, por fecha de la página) y hay un botón para deshacerlos. Si el navegador no guarda nada, la página sigue funcionando sin recordar los cambios. El recálculo de envases y ofertas en JavaScript sigue las mismas reglas que `costes.py`, y un test compara ambos resultados con los mismos datos.

También se genera `resultado.csv` (una fila por producto × tienda × opción) para quien quiera los datos en crudo.

### 6.7 Arquitectura

```
comparador/
  __main__.py        # python -m comparador  [--refrescar] [--tiendas dia,lidl,condis]
  lista.py           # leer lista.csv, normalizar cantidades
  tiendas/
    base.py          # Articulo, Ficha, interfaz Tienda, navegador, pausas, aislamiento de fallos
    dia.py  lidl.py  condis.py        # buscar(termino), ficha(articulo)
  salud/
    open_food_facts.py
    valorar.py       # penalizaciones → puntuación + motivo
  emparejar.py       # producto de la lista ↔ artículos (puntuación de parecido + categoría)
  costes.py          # envases, sobra, ofertas, recetas, TM7
  cestas.py          # cestas por tienda y combinaciones
  web/               # plantilla(s) y generación del HTML
  salida.py          # resultado.csv
  almacen.py         # SQLite y caché
config/   tests/ (con fixtures/ guardadas de cada tienda)   docs/
```

- Python 3.14 (instalado), Playwright + Chromium, SQLite y plantillas Jinja2 para el HTML **[propuesta]**.

### 6.8 Datos y caché **[decidido]**

SQLite en `%LOCALAPPDATA%\comparador_super\` (fuera de OneDrive, que podría corromperlo al sincronizar). El perfil del navegador va también ahí.
- `productos_lista`, `articulos`, `precios(articulo_id, fecha, precio_lineal, descuento_directo, valor_vale, precio_efectivo, precio_unidad_base, en_oferta, texto_oferta, precio_socio, disponible)`, `salud(articulo_id, fuente, ingredientes, penalizaciones, puntuacion, motivo, actualizado)`, `equivalencias(producto_id, articulo_id, opcion, puntuacion, fecha)`.
- Precios, ofertas y disponibilidad: se consultan en cada ejecución. Solo se reutilizan durante 12 h. Todos quedan guardados con fecha, lo que forma el histórico.
- Ingredientes: 30 días, o antes si el artículo cambia de nombre o de formato.
- Búsquedas: cada ejecución busca todos los términos de nuevo. Las equivalencias guardadas sirven para emparejar más rápido.
- `--refrescar` lo fuerza todo.

### 6.9 Repositorio **[decidido]**

Git en esta carpeta + repositorio privado en GitHub. `.gitignore` excluye datos, caché, perfil del navegador y `salidas/`. `gh` no está instalado: crear el repositorio remoto es una tarea del plan que requiere a Alberto (iniciar sesión en GitHub). Subir a GitHub siempre se confirma con él.

### 6.10 Tests y alcance

- TDD: cada tienda se prueba con fixtures guardadas (sin red). Normalización, emparejamiento, costes, valoración, cestas y generación de la página tienen tests unitarios. Hay un test «en vivo» opcional por tienda para detectar cambios en la web.
- Se desarrolla con 20 productos de la lista que cubren todos los casos difíciles: tomate (granel), tomate cherry (bandeja), calabacín (5), espinaca baby, manzana golden (5), arándanos, pechuga de pollo 750 g, salmón 2 lomos, huevos 22, clara pasteurizada, yogur natural 8 (casero), queso fresco batido 0 %, parmesano 80 g (TM7), bebida de coco, arroz integral 340 g, garbanzos cocidos, tomate triturado 2 botes, hummus, pan integral, salsa de soja.
- **Criterio de éxito [decidido]**: la lista completa genera la página en menos de 10 minutos (con las fichas ya en caché; se informará del tiempo de la primera ejecución) y los tests pasan. El verificador de precios contrasta una muestra con precios comprobados a mano.

## 7. Lo que se deja al constructor

- Nombres internos y estructura fina de módulos. Librerías auxiliares (p. ej. `rapidfuzz`).
- Cómo fijar el CP en cada tienda y si cada una admite el enfoque C o necesita B.
- Umbral del emparejamiento y pesos exactos de las penalizaciones, ajustados con los 20 productos de prueba.
- Diseño visual concreto de la página (agente UX, con revisión de Alberto en el PC).

## 8. Cómo se construye: agentes **[decidido]**

Orquestación con el esquema de Superpowers (desarrollo guiado por subagentes): un implementador nuevo por tarea, tests primero y revisión después de cada tarea.

| Agente | Papel | Origen |
|---|---|---|
| **Orquestador** (la sesión principal) | Reparte las tareas de `docs/plan.md`, toma y anota las decisiones no bloqueantes y solo pregunta a Alberto lo que le toca decidir. | Superpowers |
| **Investigador de tiendas** | Revisa cada web, verifica campos y rutas, guarda fixtures y documenta en `docs/tiendas/<tienda>.md`. | Nuevo (`.claude/agents/`) |
| **Backend** | Tiendas, datos, caché, emparejamiento, costes, valoración y cestas (Python, TDD). | Nuevo, basado en el implementador de Superpowers |
| **UX** | Define cómo se ve y se lee cada producto, cada cesta y la lista de la compra, mobile-first, con bocetos para que Alberto los valide. | Nuevo |
| **Frontend** | Construye la página (plantillas, estilos y orden interactivo) a partir del diseño UX. | Nuevo, basado en el implementador de Superpowers |
| **Revisor** | Revisa cada tarea (cumple el diseño y calidad del código) y hace la revisión final de cada fase. | Superpowers |
| **Verificador de precios** | Al final de la fase, contrasta los resultados con precios comprobados a mano y avisa de lo que no cuadre. | Nuevo |

Los agentes solo paran para preguntar a Alberto por: decisiones bloqueantes que cambian lo que se construye, operaciones irreversibles, cosas de seguridad (cuentas, contraseñas, verificaciones) y subidas a GitHub. Todo lo demás lo decide el orquestador, que lo anota en el registro de decisiones del plan.
