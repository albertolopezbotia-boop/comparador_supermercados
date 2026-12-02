# Contrato de proveedores (Hito 2)

Código en `src/smart_shopping/integrations/`: `contrato.py`, `dto.py`, `falso.py`. La integración puede importar el dominio (`smart_shopping.domain`); el dominio no importa la integración (guardián en `tests/test_nucleo.py`, `test_el_dominio_no_importa_la_integracion`). No hay adaptadores reales ni llamadas de red: la única implementación es el proveedor falso `ProveedorReferencia`.

## 1. El contrato `GroceryProvider`

`Protocol` (`runtime_checkable`), independiente de cualquier proveedor concreto.

| Miembro | Descripción |
|---|---|
| `id_proveedor: str` | Identificador estable y no vacío. |
| `capacidades: frozenset[Capacidad]` | `BUSQUEDA`, `DETALLE`, `EAN`, `PRECIO_POR_ZONA`, `PROMOCIONES`, `HISTORICO` (esta última reservada: aún no hay operación asociada). |
| `buscar_productos(consulta, *, zona, tienda=None, limite) -> list[ProductoObservado]` | Requiere `BUSQUEDA`. Devuelve como máximo `limite` (>= 1; si no, `ValueError`); lista vacía si no hay resultados. |
| `obtener_producto(id_externo, *, zona, tienda=None) -> ProductoObservado` | Requiere `DETALLE`. Si no existe, `NoDisponible`. |

`ProductoObservado(producto, observacion)` agrupa un `ProductoProveedor` con la `ObservacionPrecio` con la que se obtuvo (mismo proveedor e id externo).

Una operación sin la capacidad declarada lanza `NoSoportado`. Las capacidades `EAN`, `PRECIO_POR_ZONA` y `PROMOCIONES` son compromisos sobre los datos: sin `EAN` el campo `ean` es `None`; con `PRECIO_POR_ZONA` la observación lleva `zona`; sin `PROMOCIONES` no hay `promocion`.

## 2. DTO

`ProductoProveedor` (`dto.py`):

| Campo | Obligatorio | Tipo | Origen |
|---|---|---|---|
| `id_proveedor` | sí | `str` | el proveedor que sirve el dato |
| `id_externo` | sí | `str` | identificador del producto en el proveedor |
| `nombre` | sí | `str` | respuesta del proveedor |
| `ean` | no | `str \| None` (8, 12, 13 o 14 dígitos) | respuesta, solo si la da; no se infiere |
| `marca` | no | `str \| None` | respuesta, solo si la da |
| `formato` | no | `str \| None` | texto de envase de la respuesta |
| `cantidad` | no | `Cantidad \| None` | derivada del `formato` con `interpretar_formato` (dominio) o dada explícitamente |
| `al_peso` | no (por defecto `False`) | `bool` | derivado del `formato` («a granel») |
| `atributos` | no (por defecto `{}`) | `dict[str, str]` | pares extra del proveedor, sin interpretar |

`ObservacionPrecio`:

| Campo | Obligatorio | Tipo | Origen |
|---|---|---|---|
| `id_proveedor`, `id_externo` | sí | `str` | igual que el producto |
| `tienda` | sí | `str` | retailer al que corresponde el precio |
| `zona` | sí (puede ser `None`) | `str \| None` | CP o zona; `None` si el proveedor no lo da |
| `precio` | sí | `Decimal` finito, `>= 0` | respuesta; nunca `float` |
| `moneda` | sí | `str` ISO 4217 (lista de códigos admitidos en `dto.MONEDAS_ISO_4217`) | respuesta |
| `tipo_precio` | sí | `TipoPrecio`: `lineal`, `oferta`, `socio`, `por_unidad_medida` | normalizado por el adaptador |
| `observado_en` | sí | `datetime` con zona horaria | momento de la observación (no el de la petición si el proveedor da otro) |
| `promocion` | no | `str \| None` | condiciones de la promoción, tal cual |
| `origen` | no | `Origen(proveedor, referencia \| None)` | proveedor y referencia (URL o id de petición) |

Reglas: los campos ausentes son `None`, nunca `""`; los textos obligatorios no pueden ser vacíos; los DTO son inmutables. Los precios de socio (`TipoPrecio.SOCIO`) se guardan pero no se aplican (restricción global). La batería exige además `origen` con `referencia` para la trazabilidad completa.

## 3. Errores

Todos cuelgan de `ErrorProveedor`: `NoDisponible` (servicio caído, producto inexistente), `LimiteExcedido` (límite operativo o del proveedor), `TiempoAgotado`, `NoSoportado` (capacidad no declarada), `RespuestaInvalida` (no traducible a DTO). Un uso incorrecto (por ejemplo `limite < 1`) es `ValueError`, no `ErrorProveedor`.

## 4. Límites y timeouts

- `ContadorConsultas(limite, unidad)`: `reservar(coste=1)` lanza `LimiteExcedido` si `consumido + coste > limite`; la reserva rechazada no consume. `limite=None` no limita. Admite costes mayores que 1 (créditos de ReefAPI: Alcampo `search` = 3).
- `PoliticaConsulta(timeout_s, contador)`: el adaptador reserva antes de cada llamada y aplica `timeout_s`; al superarlo lanza `TiempoAgotado`.
- Límites operativos propuestos en `docs/poc/proveedores_limites.md`: Superfudis 15 peticiones (con espera >= 25 s entre ellas); ReefAPI 80 créditos (Mercadona 35, Alcampo 35, Lidl 10). Se configuran al construir el adaptador; la persistencia del contador fuera del repo (`%LOCALAPPDATA%`) es tarea del adaptador real.
- Una llamada que falla cuenta como consumida (criterio conservador del documento de límites).

## 5. Caché

`CacheProveedor(ttl, reloj)` es opcional y vive en la capa de integración. Clave: `clave_cache(id_proveedor, consulta, zona, tienda)` (la consulta se normaliza a minúsculas y espacios simples). `obtener_o_consultar(clave, consulta)` devuelve el valor guardado mientras no supere el TTL y no guarda errores. Un acierto de caché no consume el contador. TTL por proveedor según su frescura (el prototipo usa 12 h para precios; los proveedores candidatos no publican fecha de precio, por validar).

## 6. Trazabilidad

Cada observación lleva proveedor (`id_proveedor` y `origen.proveedor`), referencia de origen, zona, moneda, tipo de precio y `observado_en` con zona horaria. El proveedor falso toma la fecha del CSV como 00:00 UTC (el CSV no trae hora) y la fila del CSV como referencia.

## 7. Batería de contrato sobre adaptadores futuros

`tests/contrato_proveedor.py` define `ContratoProveedor`, una clase base (15 pruebas) que no se colecciona por sí sola. Un adaptador futuro la ejecuta así, en su propio módulo `test_*.py`:

```python
from tests.contrato_proveedor import ContratoProveedor

class TestContratoMiAdaptador(ContratoProveedor):
    consulta = "tomate"        # consulta con al menos 2 resultados
    id_conocido = "..."        # id existente para obtener_producto
    def crear_proveedor(self, *, limite_consultas=None, timeout_s=10.0, latencia_s=0.0):
        ...  # adaptador con transporte simulado (fixtures); sin red
```

La fábrica debe poder fijar el límite operativo, el timeout y una latencia simulada. Para adaptadores reales, el transporte se sustituye por respuestas guardadas en `tests/fixtures/`; ninguna prueba de contrato toca la red. Las pruebas de capacidades no declaradas se omiten (`skip`) si el proveedor sí las declara y viceversa. `tests/test_contrato_proveedores.py` la ejecuta sobre `ProveedorReferencia` en tres configuraciones (completo, solo búsqueda, solo detalle) y comprueba que la batería detecta un proveedor que ignora el límite o no trae origen.

## 8. Evaluación de los normalizadores de `comparador/tiendas/`

Sin moverlos ni modificarlos. Criterio: se reutiliza lo que traduce una respuesta concreta de tienda a campos normalizados; no lo que depende del navegador, del pipeline de consulta o de `Articulo`.

| Función | Evaluación |
|---|---|
| `_contenido` (`mercadona.py`): `unit_size` + `size_format` a `Cantidad` | Reutilizable en un adaptador que reciba el JSON de Mercadona (ReefAPI lo expone, por validar). Convendría pasarla a un módulo de integración y que `comparador/` la importe en un cambio posterior. |
| `_formato`, `_legible` (`mercadona.py`) | Parcial: solo si el proveedor entrega los mismos campos `price_instructions`; en otro caso no. |
| `_precio_base` (`mercadona.py`), `_precio_unidad_base` (`lidl.py`, `condis.py`) | Reutilizables para `TipoPrecio.POR_UNIDAD_MEDIDA`; hoy devuelven `float`: habría que convertir a `Decimal` en la frontera. |
| `_a_articulo` (`mercadona.py`, `dia.py`, `lidl.py`, `condis.py`) | No reutilizables tal cual: devuelven `Articulo`, que mezcla producto y observación (pendiente de decidir, sección 7 del anexo), y codifican la forma de la API de cada tienda. Sirven como guía de qué campos mapear. |
| `interpretar_formato`, `interpretar_contenido` (dominio) | Son la frontera: los DTO ya los usan (`ProductoProveedor.formato` a `cantidad`). Los normalizadores de tienda que los llaman (`dia.py`, `lidl.py`, `condis.py`) ya los reutilizan. |
| `_sin_acentos` (`base.py`) | No: el dominio ya tiene `normalizar_texto` (minúsculas y sin acentos), que usa el proveedor falso. Su equivalencia está en `tests/test_normalizadores.py`. |
| `simplificar`, `alternativas`, `cadena_reintentos` (`base.py`) | No: pertenecen a la estrategia de consulta del pipeline, no a un proveedor. |
| `rechazar_cookies`, `abrir_navegador`, `fetch_json`, `post_json`, `Pausador`, `consultar` (`base.py`) | No: navegador y pausas del prototipo; un adaptador de API no los necesita. |

## 9. Mapeo orientativo de campos (por validar en el Hito 0)

Basado solo en `docs/poc/proveedores_limites.md` (documentación pública leída; no se ha llamado a ninguna API). «no consta» significa que el campo no aparece en la documentación. Todo lo de esta tabla está **por validar en el Hito 0** con respuestas reales.

| Campo DTO | Superfudis | ReefAPI |
|---|---|---|
| `id_externo` | no consta | Mercadona/Lidl/Alcampo: id de producto de cada API (por validar) |
| `ean` | no consta (búsqueda por descripción): `None` | Mercadona `ean`; Alcampo `gtin` (solo si la etiqueta lo imprime); Lidl `gtin` (puede ser null) |
| `nombre`, `marca`, `formato` | no consta | no consta el detalle de campos; Mercadona usa `price_instructions` en el lector actual |
| `tienda` | Dia, Mercadona, Alcampo (no Condis ni Lidl) | Mercadona, Alcampo, Lidl, Carrefour (no Dia ni Condis, no consta) |
| `zona` | no consta cobertura por CP: `None` | Mercadona `postal_code`; Alcampo `latitude`+`longitude` (`postal_code` opcional); Lidl sin CP (`regional_prices[].region_id` sin explicar) |
| `precio`, `moneda` | no consta; moneda presumible EUR (por validar) | no consta; moneda presumible EUR (por validar) |
| `tipo_precio` / `promocion` | no consta promociones; avisan de confirmar en tienda | Mercadona `deals` (`original_price`, `discount_percent`); Alcampo `on_offer` y condiciones en `/product`; Lidl `deals` y `store_offers[]` |
| `observado_en` | no consta fecha («según la información disponible en el momento de la consulta»): se usaría la hora de la petición, marcándolo | Mercadona sin marca temporal (consulta en vivo): hora de la petición; Lidl `price_valid_from/until` |
| `origen` | URL del endpoint `.../api/v1/compare-basket` + id de petición si lo hay | `meta.credits` y URL del endpoint; la referencia exacta no consta |
| Límite operativo | 15 peticiones, 3 por minuto e IP | 80 créditos (Mercadona 35, Alcampo 35, Lidl 10) |
