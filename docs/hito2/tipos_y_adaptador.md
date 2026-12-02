# Tipos del Hito 2 y adaptador de `Articulo`

Pasos 1 y 2 del plan de `docs/hito2/diseno_producto_observacion.md` (autorizados por D5). **No se migra ningún consumidor**: `comparador/`, `costes.py`, `emparejar.py`, `cestas.py` y la persistencia no cambian, y `Articulo` no se retira.

## 1. Qué se implementó

- `src/smart_shopping/domain/productos.py` (H2-01): `Product`, `PriceObservation`, `ProductMatch`, `ReferenciaProducto` y los enums `TipoPrecio`, `NivelEmparejamiento`, `DecisionEmparejamiento`. Inmutables, validados, sin `household_id` (D11) y sin dependencias de SQLite, Playwright, `comparador/` ni config (los cubre el guardián de `tests/test_nucleo.py`). Un `Product` por retailer; la identidad es `(retailer, id_externo)` y el EAN es solo un atributo (D2). `TipoPrecio`, `MONEDAS_ISO_4217` y la regex de EAN se movieron aquí desde `integrations/dto.py`, que los reexporta (misma clase, sin cambio de comportamiento).
- `src/smart_shopping/domain/adaptador_articulo.py` (H2-02): `a_producto_y_observacion(articulo, *, producto_lista_id, puntuacion, revisar) -> Descomposicion`, `a_articulo(producto, observaciones, *, fecha_original)` y `a_candidato(descomposicion)`. `Descomposicion` lleva `producto`, `observaciones` (la principal en primer lugar), `fecha_original`, `supuestos` y `match` opcional.
- Zona Europe/Madrid: `tzdata` no está instalado en este Windows (`zoneinfo.ZoneInfo("Europe/Madrid")` falla) y no se toca `pyproject.toml`, así que el adaptador trae sus reglas CET/CEST de la UE (`madrid_ue`, `madrid_a_aware`), válidas desde 1996.

`puntuacion` de `ProductMatch` es la de la heurística actual (0-100) y es **experimental**: no es una probabilidad. `nivel` y `decision` son opcionales hasta clasificar (decisión abierta 7.1).

## 2. Mapeo campo a campo

| `Articulo` | Destino | Notas |
|---|---|---|
| `tienda` | `Product.retailer`, `PriceObservation.retailer` | |
| `id_tienda` | `Product.id_externo` | `Product.id` = `"tienda:id_tienda"` |
| `nombre` | `Product.nombre` | |
| `marca`, `categoria`, `ean` | `Product.marca`, `.categoria`, `.ean` | `""` pasa a `None` (ver 3); EAN validado (8, 12-14 dígitos), uno inválido falla |
| `formato` | `Product.formato_texto` | `""` pasa a `None`; vuelve como `""` |
| `contenido` | `Product.formato` | |
| `al_peso` | `Product.al_peso` | |
| `url` | `Product.url` y `referencia_origen` de cada observación | `""` pasa a `None`; vuelve como `""` |
| `precio` (float) | observación principal, `Decimal(repr(precio))` | tipo `OFERTA` si `en_oferta`; si no, `POR_UNIDAD_MEDIDA` si `al_peso` (€/kg); si no, `LINEAL` |
| `en_oferta` | `tipo_precio == OFERTA` de la principal | al peso y en oferta: gana `OFERTA`; `al_peso` sigue en `Product` |
| `texto_oferta` | `promocion` de la principal | se conserva aunque `en_oferta` sea falso |
| `precio_socio` | segunda observación `SOCIO` | misma fecha y disponibilidad; no se aplica |
| `precio_unidad_base` | observación `POR_UNIDAD_MEDIDA` adicional | €/kg, €/l o €/ud |
| `disponible` | `PriceObservation.disponible` | la vuelta falla si es `None` |
| `fecha` | `observado_en` (con zona) | texto original en `Descomposicion.fecha_original`; ver 3 |
| (no existe) | `proveedor = "prototipo:<tienda>"`, `zona = None`, `moneda = "EUR"`, `valido_hasta = None` | `zona` no se inventa: el CP es global |
| (no existe) | `ProductMatch` | solo si se pasan `producto_lista_id`, `puntuacion` y `revisar`; `decision` = `REVISAR` o `ACEPTADA`, `nivel = None` |

La vuelta rechaza lo que no cabe en un `Articulo` (observaciones de otro producto, dos `SOCIO`, una principal `SOCIO`, `fecha_original` incoherente) en lugar de descartarlo. Además es estricta con lo que `Articulo` no guarda: exige `moneda == EUR` en todas las observaciones y rechaza con `ValueError` `zona`, `valido_hasta`, un `proveedor` distinto de `prototipo:<tienda>`, una `referencia_origen` distinta de la URL, una `promocion` en `SOCIO`/`POR_UNIDAD_MEDIDA` y un `observado_en` o `disponible` de esas observaciones distinto del de la principal. No hay modo permisivo.

## 3. Supuestos de migración (D8)

Se aplican solo cuando falta el dato y quedan en `Descomposicion.supuestos`:

- `moneda_eur_asumida`: `Articulo` no tiene moneda; los lectores del prototipo son de tiendas españolas. Siempre presente. No se asigna otra moneda sin evidencia.
- `zona_horaria_asumida`: una `fecha` sin zona se interpreta en Europe/Madrid. Una fecha con zona (`+05:00`, `Z`) no se modifica.
- `fecha_sin_hora`: una `fecha` de solo día (`2026-12-01`, como los fixtures de núcleo) se toma como la medianoche local. La hora no es un dato real; `fecha_original` conserva el texto.
- Fechas ilegibles, ambiguas (hora repetida al volver al horario de invierno) o inexistentes (salto de primavera) fallan con `ValueError`: no se convierten en silencio.
- Normalización: `""` en `marca`, `categoria`, `ean` y `texto_oferta` se guarda como `None` y vuelve como `None` (la cadena vacía no es información).
- Sin zona de precio (`zona = None`) y sin `valido_hasta`: el prototipo no los tiene.

## 4. Pruebas

- Comando: `.venv\Scripts\python -m pytest -q tests/test_productos.py tests/test_adaptador_articulo.py`.
- `tests/test_productos.py`: 71 pruebas de construcción y validación.
- `tests/test_adaptador_articulo.py`: 403 pruebas.
  - Ida y vuelta exacta de los 18 artículos de `tests/fixtures/nucleo/articulos.json` y de una muestra real de Día, Lidl, Condis y Mercadona (incluye al peso, oferta, socio, `precio_unidad_base`, sin contenido y con EAN).
  - Candidatos reales de `emparejar.candidatos`, de ida y vuelta.
  - Precisión: `float -> Decimal(repr) -> float` reproduce exactamente el original en 9 000 valores (céntimos, 4 decimales y floats arbitrarios).
  - Redondeo: `redondear(n * precio)` coincide con `Decimal` `ROUND_HALF_UP` en 5 000 casos aleatorios y en casos de medio céntimo (0,835; 3,585; 1,005; 2,675).
  - Equivalencia de costes: `coste_semana` con el `Articulo` original y con el reconstruido da exactamente el mismo `Coste` en todos los fixtures, con 7 cantidades, 3 unidades de lista y 3 vidas útiles.
  - Fechas, moneda y zona de Madrid en las transiciones de horario.
- Suite completa: ver el commit de H2-02. Entorno: Windows 11, Python 3.14.7.
