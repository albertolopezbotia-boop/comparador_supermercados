# Lista de referencia para la POC de APIs (POC-01)

## Para qué sirve
Fija qué artículo y precio elige hoy nuestro comparador para cada producto de `lista.ejemplo.csv`
(ficticia y pública) en cada tienda. Es la verdad de partida para comparar las APIs de
proveedores (Superfudis, ReefAPI) con nuestros lectores.

## Cómo se generó
- Fecha: 2026-12-02. Comando, desde la raíz: `.venv\Scripts\python scripts\generar_lista_referencia.py`
- Tiendas: dia, condis, lidl y mercadona (código postal 08830 según `config/ajustes.toml`). 23 productos con `comprar = si`
  (los básicos con `comprar = no` no se incluyen), 92 filas.
- El script llama a las funciones del pipeline (consulta con caché, emparejamiento y coste), sin fichas ni
  valoración. Solo escribe el CSV: no genera página, no toca `salidas/` y no guarda totales de cesta
  en el histórico. Solo reutiliza la caché de precios de `%LOCALAPPDATA%\comparador_super`.
- Por cada producto y tienda se toma el primer candidato del emparejamiento (el mejor, no
  necesariamente el más barato).

## Columnas
- `producto`, `cantidad`, `unidad`, `seccion`: la línea de la lista. La cantidad va en unidad base (g, ml, ud): 2,5 kg = 2500 g.
- `tienda`: dia, condis, lidl o mercadona.
- `encontrado`: si/no. Con no, el resto va vacío; `revisar = tienda fallida` si la tienda no respondió.
- `articulo`, `id_tienda`, `formato`: nombre, identificador en la tienda y formato del envase.
- `precio_envase`: precio del envase en euros (si es al peso, €/kg).
- `precio_unitario` y `unidad_precio`: precio por kg, l o ud.
- `envases`: envases que hay que comprar para cubrir la cantidad; `coste_linea`: su coste en euros.
- `en_oferta`: si/no. `revisar`: si/no, el emparejamiento o el coste son dudosos.
- `fecha_precio`: día en que se leyó el precio.

## Cómo usarlo
- POC-03, cobertura en 08830: para cada tienda, ver qué productos devuelve la API y con qué precio; compararlo con
  `encontrado` (cobertura de referencia el 2026-12-02, de 23 productos: dia 22, condis 20, lidl 8, mercadona 23; Lidl es solo de ofertas).
- POC-04, API frente al lector: para cada fila `encontrado = si`, buscar el mismo producto con la API y anotar
  si devuelve el mismo artículo, uno equivalente o ninguno, y la diferencia de precio.

## Criterios de comparación propuestos
1. Mismo artículo: coincide el EAN si la API lo da (el lector solo lo trae a veces); si no, coincide el
   `id_tienda`, o el nombre normalizado (sin tildes ni mayúsculas) y el formato.
2. Equivalente: misma categoría y marca (o ambas de marca blanca) y contenido igual o con diferencia menor del 10 %; se
   compara entonces `precio_unitario`, no `precio_envase`.
3. Tolerancia de precio: igual si la diferencia es de 0,02 euros o menos o del 2 % o menos (lo que sea mayor); aceptable
   hasta el 5 %; de más, discrepancia. Anotar si hay oferta (`en_oferta`) y la fecha, porque los
   precios cambian de un día a otro.
4. Las filas con `revisar = si` o precio antiguo no cuentan como verdad sin revisar a mano.
