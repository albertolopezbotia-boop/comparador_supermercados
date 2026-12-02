# Estado al cierre del 02/12/2026

## Hecho hoy
- GitHub: el repositorio privado está subido (ramas fase-1 y main), sin ficheros personales en el historial y con los commits firmados por Alberto.
- Cupones manuales: los arreglos de la revisión, incluida la etiqueta «compras N, pagas +X € hoy, ahorras Y € a medio plazo».
- Pestaña «Por tienda»: una columna por supermercado, con casillas, subtotal y «ya en casa» por tienda.
- Pestaña «Comparativa»: una fila por producto y una columna por supermercado. Marca el más barato (€) y el mejor valorado (❤), y añade los totales «faltan N» y «solo lo que tienen todas».
- Lista: «Copos de avena», 220 g, en una sola línea. El emparejamiento excluye muesli y granola.
- La tarea del domingo está registrada: los domingos a las 18:00, con Mercadona (`-ConCoche`).
- Alcampo: dos pruebas. La verificación anti-robot vuelve a los pocos minutos, así que no es viable como tienda automática (ver docs/tiendas/alcampo.md).

## Totales de la última ejecución (02/12, con Mercadona)
| Cesta | Más sana | Más barata |
|---|---|---|
| Dia + Condis | 191,24 € | 176,93 € |
| Solo Dia | 187,42 € | 181,09 € |
| Solo Condis | 230,83 € | 213,08 € |
| Solo Mercadona (con coche) | 191,85 € | 178,61 € |

## Pendiente para retomar
1. Comparativa: en algunas celdas el nombre del artículo sale dos veces, porque la línea pequeña repite el nombre con la marca. Por ejemplo, «Brócoli, coliflor y zanahoria Dia Vegecampo 1 Kg Dia Vegecampo» aparece encima de su detalle. Hay que dejar el nombre una vez y en el detalle solo formato · uds. · €/kg.
2. Emparejamiento: para «Brócoli», Dia elige una mezcla («Brócoli, coliflor y zanahoria») y Mercadona brócoli congelado. Hay que revisar las mezclas y los congelados en los productos frescos.
3. Comparativa: decidir si Lidl (solo ofertas) puede llevarse el € de «más barato» o si se marca aparte como «oferta».
4. Alcampo, saldo Club (22,85 €) y abonos: ahora se introducen a mano en `cupones.csv`. Falta un tipo «abono en tarjeta» y una sección «Alcampo: saldo y abonos» con entrada manual. Por confirmar: el mínimo de compra, la fecha límite del saldo y la caducidad de los abonos (Alberto confirmó que el saldo sirve para cualquier producto).
5. Muchos productos salen «para revisar» (frescos al peso aproximado): bajar el ruido.
6. Plan dietético: sin desarrollar, por decisión de Alberto.
