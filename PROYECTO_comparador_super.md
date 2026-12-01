# Comparador de supermercados (proyecto personal de Alberto)

## Objetivo
Dada mi lista semanal de la compra, comparar precio y aporte nutricional en Mercadona, Dia y Alcampo
(Caprabo en fase 2) y devolver el reparto por tienda con el total estimado.
Código postal: 08830. Idioma de todo el proyecto: español.

## Cómo trabajar (usar el plugin Superpowers)
Sigue el flujo de Superpowers, en este orden, y no escribas código antes de aprobar el diseño:
1. brainstorming: afinar el diseño conmigo (una pregunta cada vez) y guardarlo en `docs/diseno.md`.
2. plan: plan de implementación en tareas pequeñas en `docs/plan.md`.
3. TDD: tests primero para cada scraper y para el emparejamiento de productos.
4. Ejecución por tareas con revisión entre tareas.
5. Revisión final antes de dar por terminada cada fase.

## Alcance de la fase 1 (MVP)
- Tiendas: Mercadona, Dia y Alcampo, solo como invitado (sin login).
- 15-20 productos de `productos.csv` (ver abajo).
- Salida: `resultado.csv` con, por producto y tienda: nombre, formato, precio, precio por kg o l, oferta (sí/no), fecha.
- Resumen: mejor tienda por producto y total por tienda.

## Fuera de alcance de la fase 1
- Precios de socio, puntos y cupones (requieren sesión iniciada).
- Caprabo (el catálogo exige iniciar sesión).
- Añadir productos al carro o comprar.

## Reglas
- Nunca guardar contraseñas ni tokens en el código ni en el repositorio. Si hay login (fase 2),
  la sesión la inicio yo en el navegador y el script solo lee.
- Pocas peticiones, con pausa entre ellas y caché local. Uso personal, solo precios públicos.
- Cada scraper en su módulo, con una función `buscar(termino) -> lista de productos`.
- Si una tienda cambia su web y falla, el programa debe seguir con las demás y avisar.
- Los precios y la disponibilidad son una foto del momento: guardar siempre la fecha.

## Cómo consultan hoy las tiendas (comprobado a mano el 01/12/2026, a verificar al implementar)
- Mercadona: https://tienda.mercadona.es/search-results?query=TERMINO
  Pide código postal la primera vez. La ficha NO trae ingredientes ni tabla nutricional.
  Los resultados tardan en cargar (esperar unos segundos).
- Dia: https://www.dia.es/search?q=TERMINO
  Se ve el catálogo sin código postal. La ficha trae valor nutricional e ingredientes.
- Alcampo: https://www.compraonline.alcampo.es/search?q=TERMINO
  Se ve el catálogo sin código postal. La ficha trae ingredientes y datos nutricionales por 100 g.
- Caprabo: https://www.capraboacasa.com/ pide iniciar sesión para ver precios.
- Open Food Facts puede completar datos nutricionales de Mercadona, pero limita las búsquedas
  anónimas (error 503). Usar con cuidado y con caché.
- Hipótesis a verificar: las webs cargan los datos desde servicios internos que se pueden llamar
  directamente sin abrir navegador. Revisar con las herramientas de desarrollo del navegador (pestaña Red).

## Modelo de datos (SQLite)
- `productos_lista(id, termino, categoria, cantidad_necesaria, unidad)`
- `articulos(id, tienda, nombre, formato, unidad_base, cantidad_base)`
- `precios(articulo_id, fecha, precio, precio_unidad_base, en_oferta)`
- `nutricion(articulo_id, kcal_100, grasa, saturada, hidratos, azucares, proteina, sal, ingredientes)`
- `equivalencias(termino, articulo_id, puntuacion)`  -- emparejamiento producto buscado ↔ artículo

## Lista inicial de productos (`productos.csv`)
termino,cantidad
tomate ensalada,1 kg
tomate cherry,250 g
judia verde,500 g
manzana golden,1 kg
mandarina,1 kg
clara de huevo pasteurizada,500 g
bebida de coco sin azucar,1 l
queso rallado parmesano,100 g
nueces peladas,200 g
anacardos,200 g
salsa de soja,250 ml
molde aluminio horno,1 ud

## Referencia de precios vistos el 01/12/2026 (sin descuentos de socio)
- Tomate ensalada ~1 kg: Mercadona ≈2,40 €, Dia 2,89 €, Alcampo 2,38 €
- Clara pasteurizada: Mercadona 1 L 2,75 €, Dia Ovonatur 500 ml 1,95 € (lleva E-202), Alcampo Maia 1 kg 4,19 €
- Bebida de coco 1 L: Mercadona coco y arroz 1,60 €, Alcampo Alpro coco 2,18 €, Dia no tiene
- Queso rallado 100 g: Alcampo parmigiano DOP 2,59 €, Dia parmesano escamas 2,99 €, Mercadona grana padano en polvo 1,65 €
Usar estos valores para comprobar que los scrapers dan resultados parecidos.

## Fase 2 (más adelante)
- Login manual (lo hago yo) y lectura de ofertas, cupones y puntos del Club Dia, Club Caprabo y Alcampo.
- Caprabo.
- Tarea semanal (domingo por la tarde) que lea la lista de la semana y publique el reparto por tienda.
- Histórico de precios y alertas de bajadas.
- Enlace con el plan dietético semanal para generar la lista automáticamente.

## Criterio de éxito de la fase 1
Con `productos.csv`, un solo comando genera `resultado.csv` y un resumen con el mejor reparto por tienda
en menos de 10 minutos, y los tests pasan.
