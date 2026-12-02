# DEV-04: contratos de las funciones de normalización

Rama `nucleo-dominio`. Los tests de equivalencia están en `tests/test_normalizadores.py` (batería de 23 entradas comunes y límite: vacío, espacios, tabuladores, símbolos, ligaduras `ﬁ`, fracciones `½`, `İ`, `None`).

## 1. Normalización de texto

Todas hacen minúsculas y quitan acentos con `unicodedata`; difieren en lo demás.

| Función | Firma | Forma Unicode | Símbolos (`% , . / ( )`) | Espacios | `None` | Dónde se usa | Clasificación |
|---|---|---|---|---|---|---|---|
| `domain.texto.normalizar_texto` (antes en `costes`; reexportada por `costes`) | `str -> str` | NFKD | se conservan | se conservan tal cual | `AttributeError` | costes (piezas, vida útil), cestas (palabras), valorar (`_norm`) | dominio |
| `domain.valorar._norm` | `str -> str` | NFKD | se conservan | se conservan | `AttributeError` | reglas de valoración | dominio (ahora **es** `normalizar_texto`) |
| `domain.emparejar.normalizar` | `str -> str` | NFKD | todo lo que no sea `a-z0-9 . ,` pasa a espacio | colapsados y recortados | `AttributeError` | emparejamiento, `proceso` (claves de búsqueda, «integral»), Open Food Facts | dominio (matching) |
| `personal.cupones.normalizar_nombre` | `str\|None -> str` | NFKD | todo lo que no sea `a-z0-9` pasa a espacio (también `, .`) | colapsados y recortados | `""` | casado de cupones, `proceso` | personal (no dominio) |
| `domain.lista._clave` | `str -> str` | **NFD** | se conservan | colapsados (`split`/`join`) y recortados | `AttributeError` | `marcar_en_casa` (comparar nombres) | dominio (lista) |
| `tiendas.base._sin_acentos` | `str -> str` | NFKD | se conservan | se conservan | `TypeError` | términos de búsqueda en tiendas; **no pasa a minúsculas** | candidata a capa de proveedores |
| `web.movil._norm` | `str\|None -> str` | **NFD** | quita solo `,` | solo recortados | `""` | orden de secciones en la lista móvil | presentación (no dominio) |

### Resultado de la equivalencia

- **Exactamente equivalentes:** `costes.normalizar_texto` y `valorar._norm`. Cuerpo idéntico, mismas entradas, mismas excepciones, comprobadas con las 23 entradas. **Consolidadas**: nuevo módulo `domain/texto.py`; `costes.normalizar_texto` se reexporta desde él (no cambia `comparador.costes`) y `valorar._norm` es un alias.
- **Coinciden solo sobre texto «limpio»** (letras, dígitos y espacios simples; test `test_coinciden_en_texto_limpio`), por lo que no se unifican:
  - `emparejar.normalizar` vs `normalizar_texto`: `normalizar` limpia símbolos y espacios. Riesgo de unificar: las expresiones regulares de `costes._PIEZAS` y de `valorar` esperan `%`, `x`, `+` y espacios originales.
  - `normalizar_nombre`: además descarta `, .`; cambiaría el casado de cupones con números como «0,5».
  - `_clave`: NFD frente a NFKD; con `ﬁbra`, `½` o `m²` da resultados distintos (`ﬁbra` frente a `fibra`). Cambiar a NFKD sería probablemente inocuo, pero cambia las claves y no es exacto; se deja.
  - `_sin_acentos` (tiendas): conserva mayúsculas; sirve para construir la búsqueda enviada a la web.
  - `movil._norm`: presentación; minúsculas tras NFD y quita comas.
- Uso no coincidente: ninguna de las cinco variantes distintas es intercambiable (`test_las_cinco_variantes_no_son_intercambiables`).

## 2. Números, unidades y cantidades

| Función | Entrada | Salida | Particularidades | Clasificación |
|---|---|---|---|---|
| `formatos._numero` | texto numérico | `float` | `1.234` = 1234 (punto de millares), `1.234,50` = 1234,5 | dominio (precios y formatos) |
| `lista._numero` | cantidad de la lista | `float` | `1.234` = 1,234; admite `½ ¼ ¾ ⅓ ⅔`, `~`, rangos (usa el máximo); rechaza `1.234,50` | dominio (lista) |
| `ofertas._num` | texto numérico | `float` | `1.234` = 1,234; solo `,`→`.` | dominio |
| `cupones._numero` | importe o porcentaje | `float` | admite `%` final | personal |
| `mercadona._numero` | JSON | `float` | `float(str(x))` | proveedores |
| `formatos._FACTORES` | unidad | (base, factor) | kg, g, gr, gramo(s), l, lt, litro(s), dl, cl, ml | dominio |
| `lista._PESO_VOLUMEN` | unidad | (base, factor) | kg, g, l, ml; subconjunto coherente con `_FACTORES` | dominio |
| `Cantidad` (`modelo`) | valor + unidad `g\|ml\|ud` | dataclass inmutable | sin validación de la unidad | dominio |

- Los cuatro parseadores numéricos coinciden en decimales simples (`1,5`, `1.5`, `0,5`) y difieren en el punto de millares, fracciones, `%`, `~` y rangos. **No se consolidan**: `formatos._numero` interpreta `1.234` como 1234 (precio de tienda) y `lista._numero` como 1,234 (cantidad); unificarlos cambiaría resultados.
- Las tablas de unidades son coherentes (la de la lista es un subconjunto de la de formatos), pero tienen cobertura y semántica distintas (la lista añade cucharada, lonchas, piezas); se deja.

## 3. Capa de proveedores (candidatas)

La normalización de respuestas externas a DTO vive hoy en `comparador/tiendas/*` (`_a_articulo`, `_contenido`, `_precio_unidad_base`, `mercadona._numero`) y en `tiendas.base._sin_acentos`/`simplificar`. Son candidatas a la futura capa de proveedores; no se tocan. Los DTO usan `interpretar_formato`/`interpretar_contenido` del dominio, que seguirán siendo la frontera.
