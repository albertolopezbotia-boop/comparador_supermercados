# Diseño: separar `Articulo` en producto y observación de precio (Hito 2)

Decisión 3.5 de Arquitectura y fila «Modelo con `Ingredient`, `Product`, `ProductMatch` y `PriceObservation`» de la sección 5 de `docs/informe_arquitecto_hito1_anexo_respuesta_arquitectura.md` (estado «Parcial»). **Solo diseño: no se migra nada ahora.** La separación se hará en el Hito 2, antes de cualquier adaptador real.

## 1. Estado actual: `Articulo` mezcla tres cosas

`Articulo` (`src/smart_shopping/domain/modelo.py`) se persiste en dos tablas (`articulos` y `precios`, `comparador/almacen.py`) pero el dominio lo maneja como un único objeto.

| Campo de `Articulo` | Destino | Nota |
|---|---|---|
| `tienda`, `id_tienda` | Product (id externo por tienda) | En la tabla, `UNIQUE (tienda, id_tienda)` |
| `nombre`, `marca`, `formato`, `categoria`, `url` | Product | `categoria` es de la tienda, no del producto global |
| `contenido` (`Cantidad`), `al_peso` | Product (formato) | Derivado de `formato` con `interpretar_formato` |
| `ean` | Product (identidad opcional) | También en `Ficha` y en `fichas.ean` |
| `precio` | PriceObservation | €/envase, o €/kg si `al_peso`: dos significados en un campo |
| `precio_unidad_base` | PriceObservation (derivado) | Calculable desde precio y formato; se guarda por comodidad |
| `en_oferta`, `texto_oferta` | PriceObservation (tipo y promoción) | `texto_oferta` lo interpreta `parsear_oferta` en `costes.py` |
| `precio_socio` | PriceObservation (tipo `SOCIO`, no se aplica) | Hoy un campo más; en el modelo, otra observación |
| `disponible` | PriceObservation | Disponibilidad en el momento observado |
| `fecha` (ISO, sin zona horaria) | PriceObservation (`observado_en`) | Falta hora y zona |
| (no existe) zona/CP, moneda, proveedor, origen | PriceObservation | Hoy implícitos (CP global en `config/ajustes.toml`, euros, lector) |
| (no existe) nivel y confianza | ProductMatch | `emparejar.candidatos` devuelve `(Articulo, puntuación, revisar)` |

`ProductoLista` es la necesidad (cercano a `Ingredient`). `Ficha` (`ingredientes`, `ean`, `fuente`) es información adicional del producto, no precio. En la tabla `precios` ya existen `descuento_directo`, `valor_vale` y `precio_efectivo`, pero `guardar_busqueda` solo escribe `precio_lineal` y `precio_efectivo` (ambos iguales a `a.precio`).

## 2. Modelo propuesto (pseudocódigo)

```python
@dataclass(frozen=True)
class Ingredient:                      # necesidad; deriva de ProductoLista
    id: int                            # obligatorio (= ProductoLista.id)
    nombre: str                        # obligatorio
    necesario: Cantidad                # obligatorio: magnitud + unidad (g, ml, ud)
    seccion: str                       # obligatorio, puede ser ""
    unidad_lista: str = ""             # palabra original (bote, kg...)
    comprar: bool = True
    en_casa: bool = False
    alternativa_tm7: str | None = None
    notas: str = ""

@dataclass(frozen=True)
class Product:                         # identidad comercial, sin precio
    id: str                            # obligatorio, interno y estable
    nombre: str                        # obligatorio
    formato: Cantidad | None           # None si no interpretable; texto original en formato_texto
    formato_texto: str | None
    al_peso: bool
    marca: str | None = None
    ean: str | None = None             # EAN/GTIN opcional (8, 12-14 dígitos, como en dto.py)
    retailer: str                      # obligatorio: tienda a la que pertenece (decisión 7.2)
    ids_externos: dict[str, str]       # obligatorio, >= 1: {id_proveedor: id_externo}
    categoria: str | None = None
    url: str | None = None

@dataclass(frozen=True)
class PriceObservation:                # un hecho observado; inmutable, nunca se actualiza
    product_id: str                    # obligatorio
    retailer: str                      # obligatorio
    precio: Decimal                    # obligatorio, finito y >= 0
    moneda: str                        # obligatorio, ISO 4217
    tipo_precio: TipoPrecio            # obligatorio (LINEAL, OFERTA, SOCIO, POR_UNIDAD_MEDIDA)
    observado_en: datetime             # obligatorio, con zona horaria
    proveedor: str                     # obligatorio
    zona: str | None = None            # CP o región; None = desconocida, no se inventa
    promocion: str | None = None       # condiciones (texto del proveedor)
    referencia_origen: str | None = None   # URL o id de petición
    disponible: bool | None = None     # None = el proveedor no lo dice
    valido_hasta: datetime | None = None   # solo si el proveedor lo publica (p. ej. Lidl)
    # frescura: no se guarda; se calcula (ahora - observado_en) frente a la política

@dataclass(frozen=True)
class ProductMatch:
    ingredient_id: int                 # obligatorio
    product_id: str                    # obligatorio
    nivel: Literal["exacta", "equivalente", "alternativa"]  # obligatorio
    confianza: float                   # obligatorio, 0.0-1.0
    motivo: str                        # obligatorio (p. ej. «cobertura 100 %», «sinónimo»)
    revisado_manual: bool = False
```

Cardinalidades: `Ingredient` 1—N `ProductMatch` N—1 `Product` 1—N `PriceObservation`. Un `Product` pertenece a un retailer; el cruce entre tiendas se hace por `Ingredient` (varios `ProductMatch` de distinto retailer), no por identidad global del producto (ver decisión abierta 7.2). `ProductMatch` es derivado: se recalcula, salvo `revisado_manual`, que se conserva.

`ProductoLista` no desaparece: `Ingredient` es una vista del mismo concepto. Propuesta: mantener `ProductoLista` como tipo de lectura de `lista.csv` y convertirlo a `Ingredient` en la frontera (`Ingredient.desde_lista`), para no tocar `lista.py` ni el generador de lista.

## 3. Mapeo desde los DTO y desde los lectores

DTO en `src/smart_shopping/integrations/dto.py` (ya validados, sin datos inventados):

| Origen | Destino |
|---|---|
| `ProductoProveedor.id_proveedor` + `id_externo` | `Product.ids_externos` |
| `.nombre`, `.marca`, `.ean` | `Product.nombre`, `.marca`, `.ean` |
| `.formato`, `.cantidad`, `.al_peso` | `Product.formato_texto`, `.formato`, `.al_peso` |
| `.atributos` | `Product.categoria`/`url` solo si el adaptador los declara; el resto no se persiste |
| `ObservacionPrecio.tienda` | `Product.retailer` y `PriceObservation.retailer` |
| `.zona`, `.precio`, `.moneda`, `.tipo_precio`, `.observado_en`, `.promocion` | mismos campos de `PriceObservation` |
| `.origen.proveedor` / `.origen.referencia` | `proveedor` / `referencia_origen` |
| `.id_proveedor`+`.id_externo` | resolución a `product_id` (clave natural; ver sección 6) |

`ProductoObservado` (producto + observación) ya garantiza que ambos son del mismo artículo: es la unidad de ingesta.

Lectores del prototipo (`comparador/tiendas/*.py`: `dia`, `lidl`, `condis`, `mercadona`) producen `Articulo`. Se convierten con el adaptador de la sección 5, paso 2: `Articulo → (Product, PriceObservation)` con `proveedor = "prototipo:<tienda>"`, `zona = None` (el CP es global), `moneda = "EUR"` explícito en el adaptador y no en el dato, `referencia_origen = url`, y `observado_en` = `fecha` interpretada como hora local de Madrid. `precio_socio` produce una segunda observación `SOCIO`. `en_oferta` + `texto_oferta` fijan `tipo_precio = OFERTA` y `promocion`. Cuando `al_peso`, el `precio` es €/kg: se marca como `POR_UNIDAD_MEDIDA`, sin cambiar el cálculo de `coste_semana`.

## 4. Impacto en el dominio

- **`emparejar.py`.** `_evaluar` y `candidatos` leen de `Articulo`: `nombre`, `categoria`, `contenido`, `precio` (para ordenar). Pasan a leer `Product` (nombre, categoría, formato) y una observación vigente (solo para el orden por precio). Hoy devuelven `(Articulo, puntuación 0-100, revisar)`; pasarían a `ProductMatch`: `confianza = puntuación / 100`, `revisar = nivel != "exacta"` o sinónimo/erratas. El mapeo de puntuación a nivel es decisión de Arquitectura (7.1); mientras tanto se conserva la puntuación y `umbral_revisar` para que el orden no cambie.
- **`costes.py`.** `coste_semana`, `cantidad_envase`, `_piezas`, `_peso_pieza` y `_aviso_oferta` usan `nombre`, `formato`, `contenido`, `al_peso`, `precio` y `texto_oferta`. Firma objetivo: `coste_semana(necesario, producto: Product, observacion: PriceObservation, ...)`. `precio` pasa de `float` a `Decimal`: el redondeo de `redondear()` debe reproducir los céntimos actuales (riesgo del paso 3).
- **Vigente y frescura.** Las funciones de coste reciben la observación ya elegida. Una función aparte `observacion_vigente(observaciones, ahora, politica)` filtra por zona y `tipo_precio`, descarta las que superan la frescura máxima del proveedor y elige la más reciente. El dominio no lee el reloj: `ahora` se inyecta, como en `almacen.py`.
- **`cestas.py`.** `Opcion.articulo: Articulo` pasa a `Opcion.producto` + `Opcion.observacion` (más `match: ProductMatch`). `_mas_barato_por_tienda` usa `a.disponible` y `a.tienda`; pasan a `observacion.disponible` y `producto.retailer`. `Opcion.revisar_emparejado` pasa a derivarse de `match.nivel`. La interfaz de vales (`tienda`) no cambia.
- **`valorar.py`.** `es_fresco(articulo, ...)` lee `Articulo`; pasa a `Product`. `Ficha` se asocia al `Product` por `ean` o por `(retailer, id_externo)`.

## 5. Plan de migración incremental

Cada paso termina con la rama en verde y se puede revertir de forma independiente. Pruebas de regresión comunes: `tests/test_nucleo_regresion.py` (totales de cestas extremo a extremo con datos guardados), la suite del prototipo (`tests/`, 1201 tests en el último cierre, ver sección 6 del anexo) y la batería de contrato (`tests/contrato_proveedor.py`, `tests/test_contrato_proveedores.py`).

| Paso | Qué se hace | Criterio de hecho | Riesgo |
|---|---|---|---|
| 1. Tipos nuevos en paralelo | Añadir `Ingredient`, `Product`, `PriceObservation`, `ProductMatch` en `domain/` (sin usarlos). | Pruebas unitarias de validación; las tres suites no cambian de resultado. | Bajo: no toca flujo. Riesgo de duplicar `TipoPrecio` (hoy en `integrations/dto.py`): moverlo al dominio. |
| 2. Adaptador `Articulo` ↔ (`Product`, `PriceObservation`) | Funciones `a_producto_y_observacion(a)` y `a_articulo(p, o)`; prueba de ida y vuelta sobre los `Articulo` de `tests/fixtures`. | `a_articulo(*a_producto_y_observacion(a)) == a` para todos los artículos de los fixtures, incluidos al peso, con `precio_socio` y sin contenido. | Medio: `precio_socio` y `fecha` sin zona pierden información; el ida y vuelta debe fijar la convención. |
| 3. Migrar `costes.py` | `coste_semana` y auxiliares aceptan `Product` + `PriceObservation`; `Articulo` sigue aceptado vía adaptador. | `test_costes.py`, `test_costes_cupones.py` y `test_nucleo_regresion.py` sin cambios en importes (al céntimo). | Alto: `float` a `Decimal` puede mover un céntimo; usar `Decimal` solo en la frontera y mantener `redondear` hasta comprobar. |
| 4. Migrar `emparejar.py` | `candidatos` devuelve `ProductMatch` (con la puntuación como confianza); el orden y los umbrales no cambian. | `test_emparejar.py` y `test_dominio_emparejar.py` verdes; mismos candidatos y mismo orden en la regresión. | Medio: el orden por precio depende de la observación elegida; fijar la política vigente antes. |
| 5. Migrar `cestas.py` y `valorar.py` | `Opcion` lleva `producto`, `observacion` y `match`; `Cesta` y vales no cambian. | `test_cestas.py`, `test_cestas_cupones.py`, `test_nucleo_regresion.py` y totales de `totales_cesta` idénticos. | Medio: las pruebas actuales construyen `Articulo(...)`; mantener un constructor de ayuda en tests. |
| 6. Persistencia y lectores | `almacen.py` guarda y lee el modelo nuevo (sección 6); los lectores del prototipo emiten `ProductoObservado`. | `test_almacen.py` y `test_humo.py` verdes; lectura de una base SQLite antigua. | Alto: toca datos reales; hacer copia previa y migración reversible. |
| 7. Retirar `Articulo` | Eliminar el tipo y el adaptador; actualizar importaciones. | `grep Articulo` sin resultados en `src/` y `comparador/`; las tres suites verdes. | Bajo si los pasos 3-6 están completos; no retirar con adaptador aún en uso. |

Los pasos 1 y 2 se pueden fusionar en un solo commit si el ida y vuelta pasa a la primera. No se empieza el paso 6 hasta que Arquitectura cierre 7.2 y 7.4.

## 6. Persistencia (PostgreSQL futuro) y transición desde SQLite

Esquema propuesto, **sin implementar**:

```sql
product (id uuid PK, retailer text NOT NULL, nombre text NOT NULL, marca text, ean text,
         formato_texto text, formato_valor numeric, formato_unidad text, al_peso bool NOT NULL,
         categoria text, url text);
product_external_id (product_id uuid REFERENCES product, proveedor text, id_externo text,
                     PRIMARY KEY (proveedor, id_externo));
price_observation (id bigserial PK, product_id uuid NOT NULL REFERENCES product,
         retailer text NOT NULL, zona text, precio numeric(10,4) NOT NULL, moneda char(3) NOT NULL,
         tipo_precio text NOT NULL, promocion text, observado_en timestamptz NOT NULL,
         proveedor text NOT NULL, referencia_origen text, disponible bool, valido_hasta timestamptz);
CREATE INDEX ON price_observation (product_id, observado_en DESC);
ingredient (id, ...);  -- por hogar cuando exista household_id (anexo, fila multi-hogar)
product_match (ingredient_id, product_id, nivel text, confianza real CHECK (confianza BETWEEN 0 AND 1),
               motivo text, revisado_manual bool, PRIMARY KEY (ingredient_id, product_id));
```

Las observaciones no se actualizan, solo se insertan. `ingredient` y `product_match` son por hogar: su aislamiento (`household_id`) pertenece al diseño multi-hogar, no a este documento.

Transición desde SQLite (`comparador/almacen.py`), por fases y sin romper el prototipo:
1. `articulos` → `product`: `(tienda, id_tienda)` pasa a `retailer` + `product_external_id` con `proveedor = "prototipo:<tienda>"`; `contenido_valor/unidad` a `formato_valor/unidad`.
2. `precios` → `price_observation`: `precio_lineal` es el precio; `en_oferta` y `texto_oferta` fijan tipo y promoción; `precio_socio` genera una fila `SOCIO`; `fecha` pasa a `timestamptz` (zona Europe/Madrid, por confirmar). `descuento_directo`, `valor_vale` y `precio_efectivo` hoy no se escriben o duplican el precio: no se migran hasta decidir su destino (el vale es de la capa personal, no una observación pública).
3. `busquedas` y `busqueda_articulos` son caché del prototipo: se mantienen en SQLite mientras el prototipo exista; no forman parte del modelo de dominio.
4. `fichas` y `off` siguen como están; la asociación de ficha con producto queda por `ean` o clave de tienda.

## 7. Decisiones abiertas para Arquitectura

1. **Niveles y umbrales de confianza.** Hoy hay puntuación 0-100, `umbral` 60 y `umbral_revisar` (`emparejamiento.*`). Proponer: `exacta` si puntuación >= `umbral_revisar` y sin sinónimo; `equivalente` con sinónimo o formato distinto; `alternativa` entre `umbral` y `umbral_revisar`. Los cortes son una propuesta, sin evidencia que los respalde todavía.
2. **Identidad de `Product` entre tiendas.** Opción A: un `Product` por retailer, sin cruce. Opción B: un `Product` global por EAN cuando exista, con una fila por retailer como oferta. B exige EAN fiable: solo Mercadona, Alcampo y Lidl lo traen y Lidl puede dar `null` (sección 9 de `contrato_proveedores.md`), y por validar en el Hito 0. Se propone A en el Hito 2.
3. **Política de frescura por proveedor.** Hoy `cache_precios_horas` (12 h en el prototipo) y TTL de vacíos. Falta definir máximo por proveedor, qué hacer con un precio caducado (excluir o marcar «no vigente») y si `valido_hasta` (Lidl) prima sobre el máximo.
4. **Observación vigente.** Más reciente dentro de la frescura y de la zona; qué tipo manda si coexisten `LINEAL` y `OFERTA` (propuesta: la oferta pública si está vigente, nunca `SOCIO`); y qué hacer si no coincide la zona (usar `None` o descartar).
5. **Zona horaria de `fecha` histórica** y moneda implícita (EUR) en los datos del prototipo: convención para la migración.
6. **Relación con `ProductoLista`:** mantener como tipo de lectura (propuesta) o sustituir por `Ingredient` en todo el código.
