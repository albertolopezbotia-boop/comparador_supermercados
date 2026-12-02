# Informe al arquitecto: preparación del Hito 2

Documento nuevo; no rehace `docs/informe_arquitecto_hito1.md` ni su anexo. Responde al apartado 8 de la «Resolución de Arquitectura del Hito 1 y directrices para el Hito 2». Solo documentación: este informe no cambia código.

Convención de evidencias: entorno Windows 11 Pro 10.0.26200, rama `hito2-preparacion`, Python 3.14.7 (del sistema, `.venv` del repo) salvo que se indique otra cosa. Rango revisado: `git log --oneline 53d831d..HEAD` (10 commits, de `484a253` a `8755618`). Los comandos se ejecutan desde la raíz del repo.

## 1. Resumen

- Las decisiones 3.1 a 3.5 y 4.1 a 4.5 están aplicadas como pidió Arquitectura; no hay ningún adaptador real ni se ha llamado a ninguna API de proveedor.
- Suite completa ejecutada para este informe sobre `8755618`: **1349 passed, 7 skipped, 3 deselected** (82 s). Antes: 1201 passed (anexo del Hito 1).
- El dominio instalable ya no depende de `config/`: instalación limpia sin repo ni `config/`, **249 passed, 13 deselected**. Los antiguos 185 fallos eran pruebas del prototipo, no del dominio.
- 3.1: `cantidad_envase` del prototipo queda sin cambios; `convertir()` es estricto en el dominio; las pruebas están separadas. 3.2 (`cupon*` a `ajuste*`) está pospuesto, no hecho.
- Python: 3.11, 3.12 y 3.13 verificadas para el dominio (249 pruebas cada una); `requires-python` sigue en `>=3.14`. El mínimo 3.11 es una PROPUESTA, no aplicada.
- Contrato `GroceryProvider`, DTO, errores, límites, caché y batería de contrato definidos y probados con un proveedor falso. **No están validados con un proveedor real.**
- Requisitos de la sección 5: ninguno resuelto (3 parciales, 2 pendientes). El umbral de ahorro de 5 € no es un valor aprobado.
- PoC de proveedores (Hito 0): iniciada solo en el paso 1 (documentación pública); ninguna consulta realizada.

## 2. Estado actualizado de DEV-01 a DEV-10

Estado anterior: tabla de la sección 2 de `docs/informe_arquitecto_hito1_anexo_respuesta_arquitectura.md`. DEV-01 = revisar observaciones del Hito 1, DEV-02 = consolidar la estructura del dominio, DEV-09 = preparar el alcance del Hito 2.

| Código | Anterior → actual | Evidencia (commit, comando, conteo) | Pendiente |
|---|---|---|---|
| DEV-01 | Resuelta → Resuelta; las dos observaciones abiertas (3.6 en el prototipo, 3.3/3.8 con `config/`) pasan a decisión aplicada | `484a253`, `b86307e`; `python -m pytest -q`: 1349 passed, 7 skipped, 3 deselected | Ninguno propio; ver DEV-04 y DEV-05 |
| DEV-02 | Resuelta → Resuelta, sin cambios de estructura | `git diff 53d831d HEAD -- comparador src/smart_shopping/domain src/smart_shopping/personal` vacío (el desacoplamiento de `b86307e` ya estaba en el dominio; solo cambian pruebas y scripts); el dominio no importa `integrations` (`test_el_dominio_no_importa_la_integracion`, `tests/test_nucleo.py`) | `import *` en `comparador/` (sección 11) |
| DEV-03 | Resuelta → Resuelta, ampliada con la regla «el dominio no importa la integración» | `88278a6`; `python -m pytest -q tests/test_nucleo.py` | Guardián estático (`ast`), no ve imports dinámicos |
| DEV-04 | Resuelta parcialmente → Resuelta con dos comportamientos diferenciados (decisión 3.1) | `484a253`; `pytest -q tests/test_prototipo_cantidad_envase.py tests/test_cantidad_unidades.py`: 79 passed | `convertir()` aún no se usa en el prototipo (a propósito) |
| DEV-05 | Resuelta con limitación (185 fallos) → Resuelta sin limitación en el dominio | `b86307e`; `python scripts/verificar_instalacion.py --demostrar-prototipo`: 249 passed, 13 deselected | Los 13 deseleccionados son pruebas `prototipo` |
| DEV-06 | Propuesta sin verificar → Verificada en 3.11-3.14, sin fijar | `612cfbe`; matriz en la sección 5 | Decisión sobre `requires-python` (sección 12) |
| DEV-07 | Resuelta → Resuelta, sin cambios | Sin cambios en `personal/` desde `53d831d` | Renombrado `cupon*` pospuesto (sección 11) |
| DEV-08 | Resuelta → Resuelta; estado real de la sección 5 en la sección 10 de este informe | Sección 10 | Contrastar con Arquitectura |
| DEV-09 | Alcance preparado → Preparación ejecutada: contrato, DTO, falso, batería, diseño de modelo | `88278a6`, `5e981ea`, `e8f6120`, `a7231f5`, `8755618` | Sin adaptador real; depende del Hito 0 |
| DEV-10 | Plan actualizado → sin cambios de fechas; este informe añade el estado | Secciones 9 y 12 | Estimaciones orientativas |

## 3. Evidencia de `cantidad_envase` y `convertir()` (decisión 3.1)

Detalle: `docs/hito2/cantidad_envase_y_convertir.md`. Commit `484a253`. No se cambió código de producción.

| Comportamiento | Dónde | Pruebas |
|---|---|---|
| Prototipo: `cantidad_envase` devuelve `None` y `coste_semana` marca `revisar` ante magnitudes incompatibles | `smart_shopping.domain.costes` | `tests/test_prototipo_cantidad_envase.py` (3 pruebas, marker `prototipo`) |
| Dominio estricto: `convertir()` lanza `MagnitudIncompatible` | `smart_shopping.domain.unidades` | `tests/test_cantidad_unidades.py` (76 pruebas; sección 2: masa/volumen, recuento/masa sin `peso_pieza`, recuento/volumen) |

Comando y resultado (ejecutado en `8755618`): `.venv\Scripts\python -m pytest -q tests/test_prototipo_cantidad_envase.py tests/test_cantidad_unidades.py` da `79 passed`. El marker `prototipo` no oculta pruebas en la suite por defecto: el 1349 passed del resumen las incluye.

## 4. Desacoplamiento de `emparejar` y `lista` respecto a `config/` (decisión 3.3)

Detalle: `docs/hito2/evidencia_instalacion.md`. Commit `b86307e`.

- `smart_shopping.domain.emparejar` y `smart_shopping.domain.lista` reciben reglas y filas como datos. Pruebas `ast` (`tests/test_dominio_emparejar.py`, `tests/test_dominio_lista.py`): no importan `pathlib`, `os`, `yaml`, `csv`, `sqlite3` ni `comparador` y no llaman a `open`.
- `config/` queda en el prototipo. No se copia a la instalación limpia. Las dos pruebas de regresión que la leían usan la copia congelada `tests/fixtures/nucleo/reglas/` con los mismos totales.
- 35 pruebas nuevas del dominio (17 en `test_dominio_emparejar.py`, 18 en `test_dominio_lista.py`).

Instalación limpia (venv aislado, sin repo y sin `config/`; wheel y sdist; 13 módulos importados con `python -I`):

```
python scripts/verificar_instalacion.py --demostrar-prototipo --informe <fichero>
249 passed, 13 deselected          (pytest -m "not prototipo")
186 failed, 18 passed              (informativo: test_emparejar.py y test_lista.py sin el repo)
RESULTADO: CORRECTO
```

Los antiguos 185 fallos eran pruebas del prototipo (`test_emparejar.py` y `test_lista.py`, 204 pruebas), que usan `comparador.emparejar` y leen `config/` por ruta relativa. Ahora llevan el marker `prototipo`. Fuera del repo dan 186 failed (una más que antes porque ya no se copia `config/`); en el repo pasan las 204. Entorno: Windows 11, `hito2-preparacion`, Python 3.14.7, ejecutado sobre `b86307e` más los cambios de evidencia de ese bloque.

## 5. Compatibilidad de Python (decisión 3.4)

Detalle: `docs/hito2/compatibilidad_python.md`, informes `docs/hito2/informe_verificacion_py311.txt` a `py314.txt`. Commit `612cfbe`. Intérpretes: 3.11.16, 3.12.14 y 3.13.15 instalados con `uv python install` a nivel de usuario, sin tocar el PATH; 3.14.7 del sistema.

Comando (por versión): `python scripts/verificar_instalacion.py --python <ruta> [--ignorar-requires-python] --congelar docs/hito2/dependencias_verificadas_py3XX.txt --informe docs/hito2/informe_verificacion_py3XX.txt`.

| Python | Wheel y sdist | Instalación | Imports (13 módulos) | Pruebas del dominio | Compilación sintáctica de `comparador/` y `src/` |
|---|---|---|---|---|---|
| 3.11.16 | OK | OK con `--ignorar-requires-python` | OK | 249 passed, 13 deselected | 0 errores |
| 3.12.14 | OK | OK con `--ignorar-requires-python` | OK | 249 passed, 13 deselected | 0 errores |
| 3.13.15 | OK | OK con `--ignorar-requires-python` | OK | 249 passed, 13 deselected | 0 errores |
| 3.14.7 | OK | OK | OK | 249 passed, 13 deselected | 0 errores |

Dependencias idénticas en las cuatro (rapidfuzz 3.14.7, PyYAML 6.0.4, Jinja2 3.1.6, playwright 1.65.3, greenlet 3.5.6). Única incompatibilidad: pip rechaza el wheel en 3.11-3.13 por `requires-python >=3.14`; se verificó con `--ignorar-requires-python`.

Límites de la evidencia: la suite completa solo se ejecutó en 3.14 (1349 passed, 7 skipped, 3 deselected). Playwright se instala pero no se probó un navegador en 3.11-3.13. La compilación del prototipo es solo sintáctica. Solo Windows.

**PROPUESTA (no aplicada):** mínimo 3.11 para el dominio. `requires-python` se mantiene en `>=3.14`. Para bajarlo habría que ejecutar la suite completa y Playwright en 3.11 y añadir 3.11-3.13 a la CI. No hay lockfile; hay `pip freeze` por versión.

## 6. Contrato `GroceryProvider` y DTO propuestos

Detalle: `docs/hito2/contrato_proveedores.md`. Código en `src/smart_shopping/integrations/` (`contrato.py`, `dto.py`, `falso.py`). Commits `88278a6` (contrato, DTO, errores, límites, caché), `a7231f5` (documento).

- `GroceryProvider` (`Protocol`, `runtime_checkable`) con `id_proveedor`, `capacidades`, `buscar_productos(consulta, *, zona, tienda=None, limite)` y `obtener_producto(id_externo, *, zona, tienda=None)`.
- Capacidades: `BUSQUEDA`, `DETALLE`, `EAN`, `PRECIO_POR_ZONA`, `PROMOCIONES` e `HISTORICO` (reservada, sin operación asociada). Una operación sin capacidad declarada lanza `NoSoportado`.
- DTO `ProductoProveedor` y `ObservacionPrecio`, inmutables y validados: `Decimal` finito y `>= 0` (nunca `float`), moneda ISO 4217, `observado_en` con zona horaria, EAN de 8, 12, 13 o 14 dígitos. Los campos ausentes son `None`, nunca `""`. Los precios de socio se guardan, no se aplican.
- Errores bajo `ErrorProveedor`: `NoDisponible`, `LimiteExcedido`, `TiempoAgotado`, `NoSoportado`, `RespuestaInvalida`.
- `ContadorConsultas` (con coste variable, por créditos), `PoliticaConsulta` (timeout) y `CacheProveedor` (TTL; clave proveedor, consulta, zona y tienda; los errores no se cachean).
- Evaluación de los normalizadores de `comparador/tiendas/` (sección 8 del documento): ninguno se mueve ni se modifica; `_contenido` y `_precio_base` son candidatos a la capa de integración.
- Mapeo de campos por proveedor (sección 9 del documento): **por validar** con respuestas reales; hoy se basa solo en documentación pública.

Estado: definido y probado con el falso; **no validado con ningún proveedor real**. Los campos que ningún proveedor dé (EAN, marca, fecha) quedan en `None` y la validación real puede obligar a ajustar el DTO.

## 7. Pruebas del proveedor falso

Commits `5e981ea` (`ProveedorReferencia`) y `e8f6120` (batería). Comando, en `8755618`: `.venv\Scripts\python -m pytest -q tests/test_contrato_proveedores.py` da **43 passed, 7 skipped**.

- `ProveedorReferencia` se alimenta de `docs/poc/lista_referencia.csv` (23 productos), con latencia, errores y límites simulados. La fecha del CSV se toma como 00:00 UTC (documentado; el CSV no trae hora). EAN y marca son `None` porque la lista no los tiene.
- Batería `tests/contrato_proveedor.py` (`ContratoProveedor`, 15 pruebas, no se colecciona sola). Se ejecuta sobre 3 configuraciones del falso (completo, solo búsqueda, solo detalle): 43 passed y 7 skipped por capacidades no declaradas.
- Dos pruebas más demuestran que la batería detecta proveedores defectuosos.
- Otras pruebas: `tests/test_integraciones_dto.py`, `tests/test_integraciones_contrato.py`, `tests/test_proveedor_referencia.py`.
- Nit conocido de la revisión independiente: la batería no prueba la caché; está cubierta en otras pruebas.
- Revisión independiente del bloque: Approved, sin Critical ni Important.

Alcance: demuestra coherencia interna del contrato, no que un proveedor real lo cumpla. Ninguna prueba toca la red.

## 8. Diseño de la separación producto/observación (decisión 3.5)

Detalle: `docs/hito2/diseno_producto_observacion.md`. Commit `8755618`. **Solo diseño, sin migración.**

- Hoy `Articulo` mezcla producto de tienda, observación de precio y datos de lista; el documento mapea cada campo a `Product`, `PriceObservation` o `ProductMatch`.
- Modelo propuesto: `Ingredient`, `Product`, `PriceObservation` (inmutable, solo se inserta), `ProductMatch` (derivado, con nivel y confianza). Cardinalidades `Ingredient` 1-N `ProductMatch` N-1 `Product` 1-N `PriceObservation`.
- Plan de migración en 7 pasos reversibles (tipos en paralelo, adaptador de ida y vuelta, `costes`, `emparejar`, `cestas`/`valorar`, persistencia, retirar `Articulo`). Riesgos altos: `float` a `Decimal` en `costes` (paso 3) y datos reales en la persistencia (paso 6).
- Esquema PostgreSQL futuro propuesto y transición desde SQLite; sin implementar.
- Decisiones abiertas (sección 7 del documento): niveles y umbrales de confianza; identidad de `Product` entre tiendas (se propone un `Product` por retailer); política de frescura por proveedor; observación vigente; zona horaria y moneda de los datos históricos; relación con `ProductoLista`. Los cortes de confianza son una propuesta sin evidencia que los respalde.

## 9. Estado de la PoC de proveedores (Hito 0)

Alberto autorizó empezarla con 0 € de pago, solo cuentas gratuitas, credenciales por proveedor y secretos fuera del repo. Commit `7467c18`, `docs/poc/proveedores_limites.md`.

- **Paso 1 (documentación pública): hecho.** Solo lectura de documentación; ninguna cuenta ni clave.
- **Paso 2 (cuenta gratuita de ReefAPI): en curso**, a cargo de Alberto.
- **No se ha hecho ninguna consulta a ninguna API.** Los contadores, los límites operativos y el mapeo de campos son propuestas, sin respuestas reales.

Plantilla por rellenar con Alberto. «Por confirmar» = no consta en la documentación pública leída o falta decisión.

### Superfudis (candidato principal)

| Fila | Valor |
|---|---|
| Cuota gratuita | Por confirmar (no consta; no hay planes ni precios publicados) |
| Límite de consultas | 3 peticiones por minuto e IP; 10 productos por petición. Límite operativo propuesto: 15 peticiones |
| Consultas previstas | ~3 para los 23 productos de la lista; ~6 con reintentos y segunda pasada (cálculo propio; por confirmar si una petición devuelve todas las tiendas) |
| Frecuencia y concurrencia | 3 por minuto e IP; espera mínima propuesta de 25 s entre peticiones. Concurrencia: por confirmar |
| Almacenamiento y caché | Por confirmar (sin términos ni política; no apta para extracción masiva ni redistribución comercial) |
| Mecanismo de control | Contador local propuesto fuera del repo (15 peticiones, parada al agotar). Cabeceras de cuota y panel: por confirmar |

Cobertura: Dia, Mercadona y Alcampo sí; Condis y Lidl no. Por confirmar: EAN, cobertura por CP, fecha del precio, autenticación (el ejemplo no usa clave) y razón social.

### ReefAPI (candidato complementario)

| Fila | Valor |
|---|---|
| Cuota gratuita | 1.000 créditos al registrarse (plan Free, sin tarjeta); compartidos entre APIs; no caducan |
| Límite de consultas | Por créditos (Mercadona 1 por endpoint; Alcampo `search` 3, `product` 1; Lidl 1). Límite por clave: por confirmar. Límite operativo propuesto: 80 créditos (Mercadona 35, Alcampo 35, Lidl 10) |
| Consultas previstas | Hasta ~74 créditos: Mercadona 29, Alcampo 33, Lidl 12 (cálculo propio; Lidl y Alcampo solo si se confirma cobertura) |
| Frecuencia y concurrencia | Por confirmar (no consta límite por clave ni concurrencia) |
| Almacenamiento y caché | Por confirmar (los términos no lo regulan; prohíben eludir límites o la medición de créditos y redistribuir en masa; respetar la atribución de `meta`) |
| Mecanismo de control | `meta.credits` en cada respuesta y contador local propuesto en créditos (80, parada al agotar). Alertas y cabeceras de cuota: por confirmar. Clave en `x-api-key`, nunca en la URL |

Cobertura: Mercadona (por CP), Alcampo (por coordenadas) y Lidl (sin CP); Dia y Condis: no constan. Por confirmar: razón social, licencia de datos, coordenadas de Sant Boi para Alcampo y riesgo de renovación automática si se contrata un plan de pago (no se contrata).

## 10. Requisitos de la sección 5: estado real

Ninguno está resuelto. Contrastado con el código en `8755618`.

| Requisito | Estado real | Qué hay | Qué falta |
|---|---|---|---|
| Multi-hogar | Pendiente | Nada: ni hogares, ni roles, ni `household_id`, ni backend | Diseño y tests de aislamiento; el diseño de modelo solo menciona dónde irá `household_id` |
| Modelo `Ingredient`/`Product`/`ProductMatch`/`PriceObservation` | Parcial | Diseño y plan (`8755618`); `ProductObservado` y DTO en la capa de integración | Los tipos del dominio no existen; `Articulo` sigue mezclado; no hay migración |
| Trazabilidad de precios | Parcial | `ObservacionPrecio` con proveedor, origen, zona, moneda, tipo y hora con zona horaria, validada con el falso | El almacén real (`almacen.py`) no lo guarda; falta política de frescura por proveedor; sin datos reales |
| Contrato `GroceryProvider` | Parcial | Definido y probado con el proveedor falso (43 passed, 7 skipped) | **No validado con un proveedor real**; mapeo por validar |
| Optimizador híbrido | Pendiente (parcial heredado del Hito 1) | `domain/cestas.py`: coste, alternativas y etiquetas | Sin coste de desplazamiento, sin límite de tiendas adicionales, sin umbral de ahorro neto |

El umbral de ahorro de 5 € **no es un valor aprobado**: no existe en el código y se cita solo como hipótesis de trabajo. Debe fijarlo Arquitectura o el producto, y debe ser un parámetro configurable por hogar.

## 11. Deuda de transición visible

| Deuda | Estado |
|---|---|
| `cupon*` a `ajuste*` en `Coste` y `Opcion` | **Pospuesto** (decisión 3.2); no hecho. Se hará en un commit propio al retirar las pruebas del prototipo |
| Helpers privados `_eur`, `_num`, `_semanas` compartidos con `personal/cupones.py` | Abierta |
| `import *` en los adaptadores de `comparador/` | Abierta (8 adaptadores, todos en `comparador/`: `alertas`, `cestas`, `costes`, `cupones`, `historico`, `lista`, `ofertas` y `salud/valorar`; ninguno en `src/`) |
| `pip install -e .` en cada entorno | Abierta, documentada en `docs/hito1/inventario.md` |
| `config/` fuera del paquete | **Resuelta en el dominio** (`b86307e`); el prototipo la sigue leyendo por ruta |
| `web/edicion.js` replica `coste_semana` | Abierta; se retira cuando exista la API |
| Referencias a `nucleo` | **Resuelta en la documentación** (`b166d7d`: nota en el inventario del Hito 1). Quedan nombres de ficheros y fixtures de prueba (`test_nucleo*.py`, `tests/fixtures/nucleo`) y el alias local `_nucleo` en `comparador/cestas.py`. En `domain/emparejar.py`, «núcleo» es la palabra principal del producto (`tope_conector_tras_nucleo`), no el antiguo paquete |
| Normalizadores de respuestas externas en `comparador/tiendas/` | Abierta; evaluados, no movidos |

## 12. Decisiones que necesitamos de Arquitectura

1. **Python mínimo.** ¿Bajar `requires-python` a `>=3.11`? **Recomendación:** no todavía. Mantener `>=3.14` hasta ejecutar la suite completa y Playwright en 3.11; después, bajar y añadir 3.11-3.13 a la CI. Mientras, declarar 3.11 como mínimo del dominio en la documentación.
2. **Identidad de `Product` entre tiendas** (diseño, 7.2). **Recomendación:** opción A, un `Product` por retailer en el Hito 2. El cruce global por EAN espera a validar que los proveedores lo dan de forma fiable (Lidl puede dar `null`).
3. **Niveles y umbrales de confianza** (`exacta`, `equivalente`, `alternativa`; diseño, 7.1). **Recomendación:** aprobar la estructura, pero fijar los cortes tras medir con datos reales; los actuales (60 y `umbral_revisar`) son solo una propuesta.
4. **Política de frescura y observación vigente** (7.3 y 7.4). **Recomendación:** un máximo por proveedor, precio caducado marcado «no vigente» (no borrado), la oferta pública prima sobre el precio lineal y `SOCIO` nunca se aplica; `valido_hasta` del proveedor prima sobre el máximo.
5. **Orden de la migración.** ¿Empezar los pasos 1 y 2 (tipos en paralelo y adaptador de ida y vuelta) antes de tener un proveedor real? **Recomendación:** sí, son de bajo riesgo; no empezar el paso 6 (persistencia) hasta cerrar las decisiones 2 y 4.
6. **`cupon*` a `ajuste*`.** **Recomendación:** mantener pospuesto hasta retirar las pruebas del prototipo; no antes.
7. **`cantidad_envase` del prototipo.** **Recomendación:** mantener `None` y `revisar`; usar `convertir()` estricto en el dominio y capas nuevas; reconsiderar cuando haya DTO validados con un proveedor real.
8. **Zona horaria y moneda de los datos históricos del prototipo.** **Recomendación:** `Europe/Madrid` y `EUR` explícitos en el adaptador de migración, documentados; por confirmar.
9. **Criterio de «Go» del Hito 0.** ¿Qué evidencia mínima de respuestas reales (campos, EAN, fecha, cobertura de CP 08830) permite aprobar un adaptador? **Recomendación:** Superfudis y ReefAPI deben cubrir al menos Mercadona con zona, precio, moneda y fecha, con los límites operativos respetados.
10. **Umbral de ahorro neto y parámetros del optimizador** (incluido el valor de 5 €). **Recomendación:** no fijar ningún valor hasta definir el coste de desplazamiento; hacerlo parámetro por hogar.
11. **Multi-hogar.** **Recomendación:** abrir un diseño propio (modelo, roles, autorización en backend, tests de aislamiento) antes de la API REST; no condiciona el Hito 2 si los tipos nuevos nacen sin `household_id` pero con un hueco documentado.
