# Propuesta de funcionalidades nuevas

Fecha: 02/12/2026 · Estado: propuesta para que Alberto elija. Nada de esto está aprobado.

## Qué se ha mirado

Se revisaron webs y apps españolas de comparación de precios y de listas de la compra. La verificación se hizo con fichas de tiendas de apps, la web de OCU y artículos de prensa (Xataka, julio de 2024; Androidphoria, noviembre de 2022). Solo he leído descripciones públicas, sin registrarme ni instalar nada. No he copiado nombres de producto, textos ni imágenes: describo la función con mis palabras.

| Referencia | ¿Existe? | Qué hace (resumen) |
|---|---|---|
| OCU Market (app) y comparador de cesta de OCU | Sí, web de OCU | App con más de 150.000 productos: precio en supermercados cercanos por geolocalización, datos nutricionales y de aditivos, y escáner. El comparador web permite montar una cesta propia y ver en qué súper online sale más barata. Para socios; no muestra equivalente si no encuentra un parecido razonable. |
| SoySuper | Sí, apps y prensa | Lista de la compra con totales por tienda, buscador y escáner de código de barras, y búsqueda de ofertas. |
| Tiendeo | Sí | Folletos y ofertas, listas, escáner y devolución de dinero (cashback) leyendo tickets. |
| Ofertia | Sí (prensa 2024) | Folletos y cupones, comparación por escáner o por tienda, y avisos. |
| FindItApp | Sí (prensa 2024, solo Android en origen) | Cesta de producto comparada entre varias cadenas y escáner. |
| Idealo | Sí | Comparador general (no solo súper) con historial de precios y avisos de bajada. |
| OkLista | Sí, ficha de App Store | Comparador de precios entre supermercados, escáner nutricional y listas compartidas. |
| Too Good To Go | Sí | Packs sorpresa de excedentes con recogida en tienda en una franja. Carrefour y Alcampo están en toda su red; no he podido confirmar Dia, Condis ni Lidl. |
| Planificadores de menú semanal (por ejemplo, Planificador Menú Semanal, SiChef) | Sí | Menú de la semana, recetas y lista de la compra generada con los ingredientes. |

No he podido confirmar la existencia actual de Cuco ni de Supermercado.ai con las búsquedas hechas; no los incluyo.

## Lo que ya tiene el comparador (para no duplicar)

Comparación por producto y por cesta con ingredientes y sin Nutri-Score, alternativas TM7 y caseras, ofertas por unidades según caducidad, lista editable, pestañas pensadas para el móvil, y en curso (fase 2) histórico de precios con alertas y tarea semanal del domingo.

## Funcionalidades evaluadas

Valor para Alberto: alto, medio o bajo. Esfuerzo: S (días sueltos), M (una semana de trabajo), L (varias).

| # | Funcionalidad (referencia) | Valor | Esfuerzo | Dependencias y riesgos | Recomendación | Por qué |
|---|---|---|---|---|---|---|
| 1 | Lista base con «cantidades habituales» y marcar lo que ya hay en casa antes de la semana (listas con despensa) | Alto | S | Ninguna; datos locales | Sí ahora | Evita comprar de más y ahorra más que cualquier oferta. |
| 2 | Comparación de la misma cesta entre semanas: «esta semana tu cesta cuesta X, antes Y» (Idealo, comparador OCU) | Alto | S | Usa el histórico de F2-1 | Sí ahora | Casi gratis con lo que ya se guarda y da sensación de progreso. |
| 3 | Lista de la compra «para llevar» en el móvil, con casillas y orden por pasillo o sección (listas de SoySuper y similares) | Alto | M | Servir la página al móvil (carpeta sincronizada o publicación privada); la edición ya existe | Sí ahora | Se compra en tienda física y hoy la lista solo está en el PC. |
| 4 | Aviso «esta semana hay una oferta de Dia/Condis en algo que sueles comprar» ligado a la lista (Ofertia, Tiendeo) | Alto | S | Solo precios de lineal; ya hay datos de F2-1 | Sí ahora | Es el uso natural de las alertas, sin salir de la lista de Alberto. |
| 5 | Sustituto sano automático: si un producto de la lista sale mal valorado, proponer la mejor alternativa de ingredientes aunque sea otra marca (escáner nutricional de OCU y OkLista, pero con tus criterios) | Alto | M | Depende de la calidad del emparejamiento y de tener ingredientes | Más adelante | Encaja con la idea central, pero es mejor tras afinar el emparejamiento de la fase 1.1. |
| 6 | Menú semanal → lista de la compra (planificadores) | Alto | L | Recetas con ingredientes y cantidades; conviene unirlo al plan dietético | Más adelante | Alberto ya tiene en mente el plan dietético; es el siguiente gran paso, pero pide diseño propio. |
| 7 | Tarjetas de fidelización: precios de socio y vales (Club Dia, Lidl Plus, Condis) | Alto | L | Cuentas y contraseñas; riesgo con las protecciones anti-robot; privacidad | Más adelante | Es la fase 2 de verdad; hacerlo antes de decidir cómo guardar credenciales sería un riesgo. |
| 8 | Mercadona y Alcampo «con coche» como tienda opcional (ya existe Mercadona) | Medio | M | Protecciones de cada web; solo si la diferencia de precio compensa el viaje | Más adelante | Mercadona ya está; falta decidir si compensa el trayecto con una regla simple. |
| 9 | Comparar coste de comprar crudo y preparar en TM7 frente a comprar hecho, con tiempo estimado (recetas caseras, no existe en las otras apps) | Medio | M | Mantener recetas a mano | Más adelante | Aporta valor propio, pero cada receta nueva es trabajo manual. |
| 10 | Ticket de compra: leer el ticket real para comparar lo pagado con lo previsto (Tiendeo, tickets digitales de cadenas) | Medio | L | Fotos o PDF del ticket, lectura automática (OCR), datos de compra personales | Más adelante | Muy útil para fase 2 (ver el descuento real), pero costoso y con privacidad. |
| 11 | Gasto semanal y mensual acumulado, con gráfica | Medio | S | Necesita varias semanas de histórico | Más adelante | Barato, pero solo tiene sentido con datos acumulados. |
| 12 | Escáner de código de barras en tienda para ver valoración de ingredientes y comparar al instante (OCU Market, SoySuper) | Medio | L | App o web con cámara, base de productos amplia; ya hay Open Food Facts | Más adelante | Atractivo para el móvil, pero exige página con servidor y mucho trabajo. |
| 13 | Packs sorpresa antidesperdicio (Too Good To Go) | Bajo | M | Cuenta en la app, sin API pública; no confirmado en Dia, Condis ni Lidl | No | No encaja con una lista fija ni con la valoración por ingredientes. |
| 14 | Folletos y cupones digitales (Tiendeo, Ofertia) | Bajo | M | Fuentes de terceros; algunos pedirían cuenta | No | Las ofertas relevantes ya salen de las propias webs de las tiendas. |
| 15 | Cashback por tickets (Tiendeo) | Bajo | L | Cuenta, datos de compra cedidos a un tercero | No | Riesgo de privacidad y poco ahorro para el esfuerzo. |
| 16 | Listas compartidas con familia (OkLista y similares) | Bajo | M | Servidor y cuentas; hoy Alberto usa el comparador solo | No | No hay necesidad ahora; se reconsidera si alguien más usa la lista. |
| 17 | Geolocalización de tiendas cercanas (OCU Market) | Bajo | S | Ya fijas 08830 y tus tiendas | No | Las tiendas están decididas y no cambian. |

## Las cinco propuestas principales

**1. Despensa y «ya tengo» antes de la semana (Sí ahora). HECHO.** Una columna `en_casa` en `lista.csv` (o casillas en la pestaña Lista) que descuenta lo que ya hay. Se recalcula la cesta con JavaScript, como las demás ediciones de la lista. La tarea del domingo la dejaría preparada. Cuesta poco y es el ahorro más seguro.

**2. Cesta frente a semanas anteriores (Sí ahora). HECHO.** Con el histórico de F2-1 se guarda el total de la cesta elegida cada semana. En la cabecera de Cestas aparece «+3,20 € que la semana pasada» y, en el aviso de la tarea del domingo, la misma frase. Solo hace falta una tabla pequeña en SQLite y una línea en la plantilla.

**3. Lista para llevar en el móvil (Sí ahora). HECHO.** Una versión de la pestaña Lista con casillas grandes, agrupada por tienda y sección, que recuerda lo tachado en el navegador. Cómo llega al móvil lo elegiría Alberto (carpeta sincronizada o publicación privada). Sin servidor propio.

**4. Alertas ligadas a la lista (Sí ahora). HECHO.** Reusar F2-1 pero filtrando por los productos habituales de la lista, y mostrar «Bajó de precio» solo ahí, con precio de lineal. El aviso del domingo lleva una línea «Bajadas: Tomate −12 % (Dia), …», ordenada por euros ahorrados; la misma lista (cinco primeras) sale en el resumen de consola y en la cabecera de la página.

**5. Sustituto sano propuesto (Más adelante, tras la fase 1.1).** Para los productos con valoración baja, la tarjeta añade «mejor alternativa de ingredientes» aunque no sea la marca habitual, con su motivo. Se apoya en el emparejamiento existente; hay que afinarlo antes para que las propuestas sean fiables.

Después de estas, los siguientes pasos naturales son el menú semanal (conectado con el plan dietético) y las tarjetas de fidelización, que requieren decisiones previas sobre cuentas y contraseñas.
