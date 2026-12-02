# DEV-04 / 3.6: magnitudes incompatibles en el dominio

Tests: `tests/test_cantidad_unidades.py` (77). Nuevo módulo `smart_shopping/domain/unidades.py`: `MagnitudIncompatible(ValueError)`, `magnitud(unidad)` y `convertir(valor, origen, destino, peso_pieza=None)`.

## Regla estricta nueva (`convertir`)

- Misma magnitud: se convierte (kg↔g, l/cl/dl↔ml).
- Masa↔volumen: `MagnitudIncompatible` siempre (no hay densidad).
- Recuento↔masa: solo con `peso_pieza` explícito (g por ud, > 0); sin él, `MagnitudIncompatible`.
- Recuento↔volumen: `MagnitudIncompatible` siempre, aunque se pase `peso_pieza`.
- Unidad desconocida o `peso_pieza <= 0`: `ValueError` con mensaje claro.

La función no se usa todavía en el prototipo ni en el dominio existente: no cambia ningún resultado.

## Comportamiento actual del prototipo (documentado, NO cambiado)

| Caso | Hoy | Cambio propuesto (para aprobar) |
|---|---|---|
| `cantidad_envase("g", artículo en ml)` y viceversa | devuelve `None`; `coste_semana` devuelve 1 envase al precio del envase con `revisar=True`, sin sobrante | mantener (no falla, marca revisión). Es una degradación segura y tiene tests |
| `cantidad_envase("ud", artículo en g/ml)` | cuenta piezas del nombre/formato (`3 x 80 g` = 3); si no hay, **1 ud = 1 envase** | mantener; con `unidad_lista` que no sea envase añade `revisar=True` |
| Necesidad en g con artículo en ud y sin peso medio | `None` → 1 envase con `revisar=True` | mantener |
| Necesidad en ud con artículo `al_peso` | 1 envase al precio por kg con `revisar=True` | mantener |
| `Cantidad(valor, unidad)` | no valida la unidad (acepta `"kg"`, `"x"`) | validar `unidad in {"g","ml","ud"}` en `__post_init__`; afectaría solo a construcciones erróneas, pero toca el tipo compartido |
| `cantidad_envase` rama ud→g | `c.valor * peso` si `peso` es truthy (un peso negativo se aceptaría) | sustituir por `convertir(..., peso_pieza=peso)`: idéntico salvo pesos <= 0 (que ahora fallarían) |
| `lista.interpretar_cantidad` con unidad desconocida | `ValueError("Unidad desconocida...")` | ya falla con error claro (test añadido) |

Ningún cambio de la tabla se aplica: alterarían resultados del prototipo (p. ej. convertir el `None` en excepción rompería `coste_semana` ante datos de tienda mal interpretados). Pendiente de aprobación de arquitectura.
