# Notas de diseño del boceto

Fichero: `docs/ux/boceto.html` (estático, sin recursos externos; el JS solo ordena opciones). Datos de 5 productos de ejemplo con precios ilustrativos.

## Jerarquía: qué ve Alberto y por qué

1. **Cabecera con fecha y avisos.** Primero, porque un aviso (Condis falló, precio antiguo) cambia cuánto fiarse de todo lo demás. Los avisos son compactos y llevan icono y texto, no solo color.
2. **Cestas.** Dos tarjetas grandes arriba: «la más barata» y «la más saludable, X € más cara». Es la decisión principal de la semana, con el total en grande y la valoración media. La cesta elegida lleva borde grueso y la marca «Cesta elegida». Debajo, las tarjetas por tienda (Dia, Condis) con sus dos versiones. Lidl no aparece como cesta.
3. **Producto a producto.** El detalle para quien quiere entender o cambiar una elección. Secciones de la lista plegables; la opción que está en la cesta elegida lleva borde y la etiqueta «En tu cesta».
4. **Lista de la compra.** Por tienda, con casillas grandes para marcar en el súper.
5. **Ofertas de Lidl** y **básicos**: al final, porque son informativos.

La barra de secciones es fija arriba y se desplaza en horizontal en el móvil.

## Decisiones de layout

- Mobile-first: una columna; desde 720 px las cestas pasan a dos columnas y desde 900 px las opciones de cada producto van en dos columnas. Ancho máximo de 1000 px.
- Cada opción es una tarjeta (no una tabla): tienda y artículo a la izquierda, precio en grande a la derecha, después envases, €/kg y lo que sobra, y por último la valoración con su motivo.
- **Valoración**: píldora con icono, número y palabra. Buena (8-10) con ✓; Regular (5-7) con ▲; Mala (0-4) con ✖; Sin datos con ?. El motivo está siempre visible, con el prefijo «Por qué:».
- **Ordenar**: dos botones (precio / valoración) que reordenan las opciones de todos los productos. «Sin datos» queda siempre al final al ordenar por valoración.
- **Ofertas**: etiqueta «Segunda unidad 50 %» con su explicación de vida útil («2 paquetes te duran unas 6 semanas y el arroz aguanta 26 o más»). Si se propone y no está en la cesta, se dice así.
- **Alternativas**: etiquetas «Alternativa TM7» y «Casero», con un recuadro de aviso de preparación en ámbar (tiempo y cuándo hacerlo).
- **Precio antiguo**: etiqueta roja con reloj y «hace 9 días», más una nota en la opción. Se repite en la lista de la compra.
- **Lidl**: en producto a producto sale como «Solo informativa», con el precio de Lidl Plus marcado «no se aplica». En su sección, tabla que en móvil se convierte en bloques, con la diferencia frente a la mejor de Dia o Condis (↓ más barato / ↑ más caro, con texto).
- Accesibilidad: el color nunca es la única señal; contraste de texto pensado para AA en claro y oscuro (`prefers-color-scheme`); botones y casillas de 40 px o más; foco visible; formato español (1,95 €, coma decimal, espacio duro antes de «€»).

## Preguntas abiertas para Alberto

1. **Cesta por defecto**: el boceto deja marcada «la más saludable» de la combinación. ¿Prefieres que la marcada sea la más barata, o la más barata de una sola tienda para no tener que ir a dos?
2. **Alternativas en las cestas**: ahora el yogur casero y el parmesano TM7 cuentan dentro de la cesta si son la mejor opción. ¿Quieres eso, o que solo se muestren como opción y la cesta use siempre lo que se compra hecho?
3. **Estilo**: sobrio con tarjetas (como el boceto) o más compacto, tipo tabla densa para ver muchas opciones a la vez en el PC. ¿Algún color o tono de marca que prefieras?

## Versión 2 (`docs/ux/boceto-v2.html`)

Fragmento publicable, sin recursos externos, mismos 5 productos y avisos que la v1. Estilo app móvil.

- **Estructura**: columna única de 480 px máx. sobre fondo gris claro, tarjetas blancas redondeadas con sombra suave, barra superior azul marino con título y fecha, y barra inferior fija con 4 pestañas (Cestas, Productos, Lista, Lidl). Las pestañas cambian de vista con JS (admiten #cestas, #productos, #lista, #lidl). Sin JS se ve la vista Cestas.
- **Paleta**: marino + verde fresco como acento (encaja con «saludable»). Valoración con tokens propios (buena, regular, mala, sin datos), siempre con icono y texto. Modo claro y oscuro por variables CSS, con `data-theme` para forzarlo.
- **Cestas** (vista principal): titular con el total, avisos, selector segmentado «Más sana / Más barata» que decide la cesta de la pestaña Lista, tarjeta resumen (total, valoración media, qué se compra en cada tienda) y tarjetas compactas de las 4 cestas posibles.
- **Productos**: filtros en chips con contador (Más sano, Más barato, Con oferta, Revisar). Cada tarjeta lleva una franja con UNA cifra grande (diferencia en € o en puntos de valoración), una frase explicativa, el cara a cara «VS» de las dos mejores opciones, el motivo de la valoración, notas de oferta/TM7/casero y «Ver más opciones».
- **Lista**: casillas por tienda (se tachan al marcar), total y recuadro «Para preparar en casa»; los básicos van al final. **Lidl**: por oferta, normal vs Lidl Plus vs mejor de Dia/Condis.

Para validar con Alberto:
1. La cifra grande es la diferencia entre las dos mejores opciones (€ si compara precio, «+N pts» si compara salud). ¿Vale, o prefieres siempre euros?
2. Los avisos de fallo van arriba de Cestas, no en una pestaña propia. ¿Suficiente visibilidad?
3. Los contadores de los chips son fijos en el boceto; en la página real se calcularían.
4. Se quita el ordenar por precio/valoración de la v1: el cara a cara ya muestra la mejor de cada criterio. ¿Lo echas en falta?
