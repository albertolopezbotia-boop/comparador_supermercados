# Comparador de supermercados

Comparador de precios de supermercados (Dia, Lidl, Condis). Todo en español.

Diseño en `docs/diseno.md`. Los datos se guardan fuera de OneDrive, en `%LOCALAPPDATA%\comparador_super\`.

## Desarrollo

```
py -3.14 -m venv .venv
.venv\Scripts\pip install -e .[dev]
.venv\Scripts\playwright install chromium
.venv\Scripts\pytest
```

## Uso

```
.venv\Scripts\python -m comparador
```

Opciones:

- `--lista RUTA`: otra lista de la compra (por defecto `lista.csv`, en la raíz del proyecto; si no existe se crea copiando `lista.ejemplo.csv`).
- `--refrescar`: ignora la caché y vuelve a consultar tiendas y fichas.
- `--tiendas dia,lidl,condis`: solo esas tiendas.
- `--en-casa "Arroz integral,Aceite de oliva"`: marca esos productos como «ya los tengo» solo en esta ejecución (sin mayúsculas ni tildes). Se buscan y salen en Productos, pero no entran en las cestas ni en la lista de la compra; si un nombre no está en la lista, se avisa.
- `--cupones RUTA`: otro fichero de cupones manuales (por defecto `cupones.csv`).
- `--sin-abrir`: no abre la página de resultados al terminar.

### Cupones y descuentos a mano

Para lo que no se puede leer solo (cupones de Lidl Plus, vales, descuentos de la app...) apúntalo en `cupones.csv`, en la raíz del proyecto. Es personal y no se sube a git: la primera ejecución lo crea copiando `cupones.ejemplo.csv` (cabecera y ejemplos comentados; las líneas que empiezan por `#` no cuentan). Una fila por cupón:

| columna | qué poner |
|---|---|
| `tienda` | `dia`, `lidl`, `condis` o `mercadona` |
| `producto` | nombre de un producto de `lista.csv` (sin importar mayúsculas ni tildes); vacío solo en `importe_fijo` |
| `articulo` | opcional: texto que debe llevar el nombre o la marca del artículo (p. ej. una marca); vacío = cualquier artículo emparejado |
| `tipo` | `porcentaje` (valor `20`), `euros_unidad` (euros menos por unidad), `nxm` (valor `2x1`, `3x2`), `segunda_pct` (% de descuento en la 2.ª unidad) o `importe_fijo` (vale sobre la cesta de la tienda) |
| `valor` | el número del tipo (o `2x1`, `3x2`) |
| `minimo` | opcional: unidades mínimas (tipos de producto) o euros mínimos de la cesta de la tienda (`importe_fijo`) |
| `desde`, `hasta` | opcionales, `dd/mm/aaaa`, los dos días incluidos |
| `socio` | `si` si exige la tarjeta (se aplica, pero se etiqueta «con tarjeta de socio») |
| `notas` | lo que quieras |

Tres ejemplos:

```
tienda,producto,articulo,tipo,valor,minimo,desde,hasta,socio,notas
lidl,Tomate,,porcentaje,20,,,,si,Lidl Plus 20 % en tomate
condis,Huevos,,euros_unidad,1,2,,,no,1 € menos por docena si llevas 2
dia,,,importe_fijo,3,30,,31/12/2026,no,vale de 3 € al gastar 30 €
```

Cómo se aplican: el cupón de producto va encima del precio que ya deja la oferta del estante (primero la oferta de varias unidades y después el cupón), nunca por debajo de 0 €; los de `nxm` y `segunda_pct` pueden hacer comprar más unidades si lo que sobra no caduca antes (como las ofertas del estante), y entonces la línea lo dice sin adornos: «compras 2, pagas +1,00 € hoy, ahorras 1,00 € a medio plazo» (lo que ahorras es frente a comprar esas mismas unidades sin cupón; si no se consume a tiempo, no se aplica). Los cupones no se acumulan: si varios casan con el mismo artículo se aplica solo el que deja el precio más bajo y los demás salen como no aplicados. El vale `importe_fijo` se resta del total de esa tienda en sus cestas y en la combinada cuando lo que compras allí llega al mínimo. Lidl no tiene cesta: sus cupones solo cambian el precio de sus ofertas y el vale sale como información.

En la pestaña Cestas, el bloque «Cupones manuales» lista cada cupón como aplicado o no aplicado, con el motivo (caducado, aún no vale, sin artículo que case, mínimo sin alcanzar...); las opciones afectadas llevan la etiqueta «manual». Una fila mal escrita no rompe nada: sale un aviso con su número de línea. El CSV de resultados lleva las columnas `cupon` y `descuento_cupon`. Al editar la lista en la página, el cupón se recalcula con cada cambio de cantidad (si hay varios cupones válidos para un artículo, se usa el que más ahorraba con la lista original).

### Total frente a semanas anteriores

Cada ejecución guarda el total de cada cesta (en `%LOCALAPPDATA%\comparador_super\comparador.sqlite`). En el resumen de la pestaña Cestas y en el aviso semanal aparece, por ejemplo, «+3,20 € que la semana pasada», con una minigráfica de hasta 8 semanas. Solo se comparan ejecuciones fiables: si hoy ha fallado una tienda, hay precios antiguos o has usado `--tiendas`, la frase dice que la comparación no está disponible; y si cambian los productos incluidos se avisa («con N productos distintos»).

### Lista para llevar en el móvil

Cada ejecución escribe también `salidas/lista_movil_AAAA-MM-DD.html`: un solo fichero, sin internet, pensado para abrirlo en la tienda. Tiene letra grande y casillas grandes, un selector de cesta (por defecto «combinada · más sana»), la lista agrupada por tienda y sección en el orden del paseo (verdura y fruta, carne y pescado, lácteos, despensa, resto), el total «en el carro» y «pendiente» de cada tienda, y al final «Ya tienes en casa» plegado. Lo que marcas queda guardado en el navegador del móvil (por fecha y cesta) y «Desmarcar todo» lo borra. Es de solo lectura: para cambiar productos usa la página principal (desde ella, «Abrir lista para el móvil» lleva al fichero hermano). La lista sale de las cestas calculadas; los cambios hechos en la página principal no pasan a ella.

Para llevarla al móvil, a tu elección:
- Copia el fichero a una carpeta sincronizada (por ejemplo OneDrive) y ábrelo desde el navegador del móvil o la app del servicio.
- O envíatelo por correo como adjunto y ábrelo desde el móvil.

No se publica nada en internet. Si el navegador del móvil abre el adjunto en un visor sin JavaScript, guárdalo en el teléfono y ábrelo con el navegador.

### Dónde está cada cosa

- `cupones.csv`: tus cupones y descuentos a mano (se crea desde `cupones.ejemplo.csv`; no se sube a git).
- `lista.csv`: tu lista de la compra, solo en local (no se sube a Git; si falta se crea copiando `lista.ejemplo.csv`) (producto, cantidad, unidad, sección...). La columna opcional `en_casa` (`si`/`no`, vacío = no) marca lo que ya tienes: aparece en «Ya tienes en casa» de la pestaña Lista, con un botón para volver a añadirlo, y en la lista cada línea tiene «Ya lo tengo».
- `config/`: ajustes que se pueden tocar sin programar.
  - `ajustes.toml`: código postal, tiendas, pausas, esperas y duración de la caché.
  - `sinonimos.yaml`: sinónimos, palabras excluyentes y parámetros del emparejado.
  - `penalizaciones.yaml`: reglas de valoración de ingredientes.
  - `pesos_medios.csv`: gramos de una pieza (para pasar «3 ud» a gramos).
  - `vida_util.csv`: semanas que dura cada producto (reparte el coste de lo que sobra).
  - `recetas.yaml` y `transformaciones.csv`: recetas caseras (TM7) y alternativas.
- `salidas/`: la página `comparador_AAAA-MM-DD.html`, la lista para el móvil `lista_movil_AAAA-MM-DD.html` y el CSV `resultado_AAAA-MM-DD.csv`.
- Datos y caché: `%LOCALAPPDATA%\comparador_super\`.

### Primera ejecución y siguientes

La primera vez se consultan las tiendas y se leen las fichas (ingredientes) de los
candidatos: tarda bastante. Las siguientes reutilizan la caché (precios 12 h, fichas
30 días) y son rápidas. Tras cambiar algo en `config/`, usa `--refrescar`.

### Mientras se ejecuta

La ventana del navegador que se abre debe quedarse abierta: si la cierras, las tiendas
que falten se dan por fallidas. Si una tienda pide una verificación anti-robot, resuélvela
a mano en esa ventana; el programa espera y sigue solo.

Los cambios que hagas en la página de resultados (cesta, cantidades, elecciones) se guardan
en el propio navegador.

## Tarea semanal

Cada domingo a las 18:00 Windows puede ejecutar el comparador con `lista.csv` sin que
tengas que lanzarlo: genera la página y el CSV en `salidas/`, la abre al terminar, deja un
log en `%LOCALAPPDATA%\comparador_super\logs\semanal_AAAA-MM-DD.log` (se conservan los
últimos 12) y muestra un aviso de Windows con el total de la cesta combinada más sana y el
número de bajadas de precio. Si el aviso falla, solo queda anotado en el log.

Registrar la tarea (por usuario, sin contraseña ni administrador; solo se ejecuta con la
sesión iniciada, porque el navegador es visible; también con el portátil a batería):

```
powershell -ExecutionPolicy Bypass -File scripts\registrar_tarea.ps1                         # domingo 18:00
powershell -ExecutionPolicy Bypass -File scripts\registrar_tarea.ps1 -Dia Saturday -Hora 10:30
powershell -ExecutionPolicy Bypass -File scripts\registrar_tarea.ps1 -WhatIf                 # solo muestra qué haría
powershell -ExecutionPolicy Bypass -File scripts\quitar_tarea.ps1                            # la elimina
```

Para incluir también Mercadona (con coche) en la tarea semanal, o bien pon
`incluir_con_coche = true` en `config/ajustes.toml`, o bien registra la tarea con
`scripts
egistrar_tarea.ps1 -ConCoche` (añade `--con-coche`; pruébalo antes con `-WhatIf`).
Mercadona tiene su propia cesta («Solo Mercadona (con coche)») y no entra en la combinada.
En las ejecuciones a mano basta `python -m comparador --con-coche`.

Prueba manual sin esperar al domingo: `powershell -ExecutionPolicy Bypass -File scripts\tarea_semanal.ps1`
(o `.venv\Scripts\python -m comparador.semanal --abrir`).

Si una tienda pide verificación anti-robot y no hay nadie delante, el programa espera
2 minutos (`espera_verificacion_s`); si nadie la resuelve, esa tienda se marca como fallida
y la página se genera igualmente con el aviso, como en una ejecución normal. Si el PC está
bloqueado o apagado a esa hora, la tarea se lanza en cuanto sea posible con la sesión
iniciada.
