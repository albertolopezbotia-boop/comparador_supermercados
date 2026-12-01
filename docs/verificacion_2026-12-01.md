# Verificación de precios: salida del 01/12/2026

Se contrastaron 10 artículos de `salidas/resultado_2026-12-01.csv` con la ficha en vivo de cada tienda (Playwright con ventana, perfil persistente, cookies rechazadas, invitado, 2 a 4 s entre cargas, solo lectura). No apareció ninguna verificación anti-robot. Script: `.superpowers/sdd/plan/scratch/verif1.py`; capturas `verif_<fila>.png` en la misma carpeta.

El «precio CSV» es `coste_semana / envases` (precio por envase) y entre paréntesis `precio_unidad_base`. En artículos al peso (Lidl granel) `coste_semana` es el coste de la cantidad necesaria y se compara el €/kg.

| Artículo | Tienda | Precio CSV | Precio web | Coincide | Nota |
|---|---|---|---|---|---|
| Tomate pera bandeja 500 g | Dia | 1,50 € (3,00 €/kg) | 1,50 € (3,00 €/kg) | sí | Sin oferta en ambos. |
| Pechuga de pollo entera formato familiar 1,3 kg aprox. | Dia | 8,70 € (6,69 €/kg) | 8,70 € (6,69 €/kg) | sí | Fresco, peso aproximado: el precio es el de la pieza. |
| Huevos medianos M Dia 24 unidades | Dia | 5,25 € (2,63 €/docena) | 5,25 € (2,63 €/docena) | sí | El €/docena coincide. |
| Hummus clásico Dia Al Punto 220 g | Dia | 1,29 € (5,86 €/kg) | 1,29 € (5,86 €/kg) | sí | 2 envases × 1,29 = 2,58. |
| Tomate maduro 6 unidades 700 g aprox. | Condis | 1,18 € (1,69 €/kg) | 1,18 € (1,69 €/kg) | sí | Fresco, envase aproximado. |
| Huevos Roig suelo L +68 g 8 unidades | Condis | 3,75 € (5,63 €/docena); 3 envases = 8,63 € | 3,75 € (5,63 €/docena), «Promoción: Segunda Unidad 70 %» | sí | Oferta reflejada: 3,75 + 1,125 + 3,75 = 8,63 €. |
| Tomate Condis triturado 800 g | Condis | 1,01 € (1,26 €/kg) | 1,01 € (1,26 €/kg) | sí | 2 envases = 2,02. |
| Pan de molde Condis integral 460 g | Condis | 0,90 € (1,96 €/kg) | 0,90 € (1,96 €/kg) | sí | Sin oferta en la ficha. |
| Tomate ensalada granel | Lidl | 2,29 €/kg; coste 3,44 € (1,5 kg) | 2,29 €/kg (antes 2,39 €, «Más barato») | sí | Oferta reflejada (`en_oferta` = sí). |
| Calabacín | Lidl | 1,49 €/kg; coste 2,24 € (1,5 kg) | 1,49 €/kg, a granel | sí | Al peso bien leído. |

Coincidencias: 10 de 10.

## Discrepancias

Ninguna en la muestra: precio, formato (envase y peso) y oferta coinciden en los 10 artículos.

## Observaciones fuera de la muestra

- Fila 91 del CSV (producto «Parmesano», opción `tm7`, tienda Lidl): el artículo es «Patata granel» (0,13 €, `en_oferta` = sí). Es un emparejado erróneo (Lidl no vende parmesano en la web, según `docs/tiendas/lidl.md`), no un error de precio. No se verificó en la web; se recomienda revisar el emparejador o la opción `tm7`.
- La muestra es pequeña (10 de 145 filas) y los precios se leyeron pocas horas después de la ejecución, por lo que no descarta cambios de precio posteriores en otros artículos. Condis y Dia se comprobaron sin elegir código postal ni tienda (ver notas de cada tienda).
