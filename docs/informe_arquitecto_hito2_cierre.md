# Informe para el arquitecto: cierre del bloque de preparación del Hito 2

Documento nuevo; no rehace `docs/informe_arquitecto_hito1.md`, su anexo ni `docs/informe_arquitecto_hito2_preparacion.md`. Solo documentación: este informe no cambia código.

Convención de evidencias: cada una indica commit, entorno (Windows 11 Pro 10.0.26200, rama `hito2-preparacion`), Python 3.14.7 (`.venv` del repo) y comando, ejecutado desde la raíz del repo. Rango revisado: `git log --oneline e973933..HEAD` (11 commits, el último `2ac188d`; este informe y el registro de deuda añaden dos más).

**Separación de lo implementado y lo diseñado.** Cada apartado se rotula **IMPLEMENTADO** (hay código y pruebas ejecutadas) o **DISEÑO** (solo documento). Lo que no está en ninguna de las dos listas no se ha hecho (apartado 11).

## 1. Resumen

| Bloque | Estado | Commits |
|---|---|---|
| H2-01 tipos `Product`, `PriceObservation`, `ProductMatch` | IMPLEMENTADO | `832ea8f` |
| H2-02 adaptador reversible `Articulo` <-> tipos nuevos | IMPLEMENTADO | `f305efe`, `9f73154` |
| H2-03 matching por niveles (clasificador y política inyectables) | IMPLEMENTADO, sin umbrales definitivos | `d793243` |
| H2-04 frescura por proveedor y observación vigente | IMPLEMENTADO | `a6328ba` |
| H2-05 multi-hogar | DISEÑO (sin código) | `3188e70` |
| H2-06 registro de deuda de transición | DOCUMENTO | `236d3cc` |
| Hito 0, PoC de proveedores | PREPARADA en seco; ninguna consulta real | `febbb7c`, `6bae6a5`, `2ac188d`, `369053b`, `a8902df` |

- Suite completa: **1938 passed, 7 skipped, 3 deselected** (apartado 7). `comparador/` y `pyproject.toml` no cambian.
- No se migró ningún consumidor (`costes`, `emparejar`, `cestas`) ni se retiró `Articulo` (D5).
- Revisión independiente del bloque: **Needs fixes**, con 2 hallazgos Important, ya corregidos: `9f73154` (la vuelta a `Articulo` descartaba en silencio moneda no EUR y datos no representables) y `2ac188d` (el transporte de la PoC podía reenviar la clave en una redirección). La revisión confirmó D2, D3, D4, D8 y D11, la seguridad de la PoC y el CET/CEST manual (probado entre 1996 y 2060; las horas inexistentes o ambiguas dan `ValueError`).
- El **Hito 0 NO se declara superado**: no hay clave de ReefAPI ni consulta real (apartado 10).
- Decisiones pendientes para Arquitectura: apartado 9. Deuda: apartado 8.

## 2. Tipos nuevos y pruebas (H2-01) — IMPLEMENTADO

Commit `832ea8f`. Código: `src/smart_shopping/domain/productos.py`. Detalle: `docs/hito2/tipos_y_adaptador.md`.

- Tipos: `Product`, `PriceObservation`, `ProductMatch`, `ReferenciaProducto` y los enums `TipoPrecio`, `NivelEmparejamiento`, `DecisionEmparejamiento`. Inmutables y validados.
- D2: un `Product` por retailer; identidad `(retailer, id_externo)`; el EAN es solo un atributo (validado: 8 o 12-14 dígitos).
- D11: sin `household_id` en los tipos. Sin dependencias de SQLite, Playwright, `comparador/` ni config; lo vigila el guardián de `tests/test_nucleo.py`.
- `TipoPrecio`, `MONEDAS_ISO_4217` y la regex de EAN se movieron desde `integrations/dto.py`, que los reexporta (misma clase, sin cambio de comportamiento).
- `ProductMatch.puntuacion` es la de la heurística actual (0-100) y es **experimental**: no es una probabilidad.

Evidencia (commit `2ac188d`, Windows 11 Pro, rama `hito2-preparacion`, Python 3.14.7):

| Comando | Resultado |
|---|---|
| `.venv\Scripts\python -m pytest -q tests/test_productos.py` | 68 passed |
| `.venv\Scripts\python -m pytest -q tests/test_nucleo.py tests/test_nucleo_regresion.py` | 68 passed |

## 3. Adaptador reversible y pruebas de conservación (H2-02) — IMPLEMENTADO

Commits `f305efe` (adaptador) y `9f73154` (arreglo de revisión). Código: `src/smart_shopping/domain/adaptador_articulo.py`.

- Funciones: `a_producto_y_observacion`, `a_articulo`, `a_candidato`; `Descomposicion` lleva producto, observaciones (la principal primero), `fecha_original`, `supuestos` y `match` opcional. Mapeo campo a campo: `tipos_y_adaptador.md`, apartado 2.
- Supuestos de migración (D8), registrados en `supuestos`: `moneda_eur_asumida`, `zona_horaria_asumida` (Europe/Madrid) y `fecha_sin_hora` (medianoche local). Fechas ilegibles, ambiguas o inexistentes fallan con `ValueError`.
- Zona de Madrid: `tzdata` no está instalado y `pyproject.toml` no se toca (D1), así que el adaptador trae reglas CET/CEST de la UE (`madrid_ue`, `madrid_a_aware`). Es deuda DT-09.
- Arreglo de revisión (`9f73154`): la vuelta a `Articulo` exige moneda EUR y rechaza con `ValueError` lo que `Articulo` no puede guardar (`zona`, `valido_hasta`, proveedor distinto de `prototipo:<tienda>`, observaciones incoherentes). No hay modo permisivo.

Pruebas de conservación (`tests/test_adaptador_articulo.py`):

- Ida y vuelta exacta de los 18 artículos de `tests/fixtures/nucleo/articulos.json` y de muestras de las 4 tiendas (Día, Lidl, Condis y Mercadona).
- `float -> Decimal(repr) -> float` reproduce el original en 9 000 valores.
- Redondeo igual a `ROUND_HALF_UP` en 5 000 casos aleatorios y en medios céntimos (0,835; 3,585; 1,005; 2,675).
- `coste_semana` es idéntico con el `Articulo` original y con el reconstruido: 7 cantidades, 3 unidades de lista y 3 vidas útiles.
- Fechas, moneda y zona en las transiciones de horario.

Evidencia (commit `2ac188d`, mismo entorno):

| Comando | Resultado |
|---|---|
| `.venv\Scripts\python -m pytest -q tests/test_adaptador_articulo.py` | 425 passed |

Límite: no se migró ningún consumidor; la equivalencia se prueba contra `coste_semana`, no contra una migración real.

## 4. Matching por niveles sin umbrales definitivos (H2-03) — IMPLEMENTADO

Commit `d793243`. Código: `src/smart_shopping/domain/clasificacion_emparejamiento.py`. Detalle: `docs/hito2/matching_y_frescura.md`, apartado 1.

- Tres partes separadas: **clasificación** (`EXACTA`, `EQUIVALENTE`, `ALTERNATIVA`, por un `Clasificador` inyectado), **confianza** (la puntuación experimental) y **decisión** (`ACEPTADA`, `REVISAR`, `RECHAZADA`, por una `PoliticaDecision` inyectada).
- D3: tres niveles; **ningún corte numérico aprobado**. `ClasificadorExperimental` y `PoliticaExperimental` están marcados `EXPERIMENTAL = True` y sus parámetros son obligatorios y por nombre, sin valores por defecto: no son reglas de negocio.
- Revisión manual: `aplicar_revision` devuelve un match nuevo con `revisado_manualmente=True`; la revisión prevalece sobre la política (`reevaluar` la respeta).
- D2: el match referencia el `product_ref` de un único `Product`; no existe ninguna función que cruce retailers (prueba explícita: un mismo EAN en dos retailers da dos matches independientes).
- No cambia `emparejar.py` ni `umbral`/`umbral_revisar`.

Evidencia (commit `2ac188d`, mismo entorno):

| Comando | Resultado |
|---|---|
| `.venv\Scripts\python -m pytest -q tests/test_clasificacion_emparejamiento.py` | 21 passed |

## 5. Frescura y pruebas (H2-04) — IMPLEMENTADO

Commit `a6328ba`. Código: `src/smart_shopping/domain/frescura.py`. Detalle: `matching_y_frescura.md`, apartado 2.

- D4: `PoliticaFrescura({proveedor: timedelta})` sin valor por defecto; reloj inyectable (`Reloj`, `RelojFijo`, `vigente_ahora`); funciones puras con `ahora` con zona horaria.
- Estados: `VIGENTE`, `CADUCADA`, `NO_APLICABLE` (`SOCIO`: se conserva, no se aplica). Nada se borra ni se modifica.
- `valido_hasta` prevalece sobre el máximo (inclusivo). Sin `valido_hasta` y sin máximo del proveedor: `CADUCADA`.
- La zona debe coincidir exactamente; `zona=None` solo casa con observaciones sin zona.
- Prioridad entre vigentes: `OFERTA` > `LINEAL` > `POR_UNIDAD_MEDIDA`; luego la más reciente; el desempate es determinista e independiente del orden. Observaciones de productos distintos dan `ValueError`.
- No se considera `disponible` ni `promocion`.

Evidencia (commit `2ac188d`, mismo entorno):

| Comando | Resultado |
|---|---|
| `.venv\Scripts\python -m pytest -q tests/test_frescura.py` | 19 passed |

Nota de conciliación: `matching_y_frescura.md` apartado 5 habla de «22 pruebas nuevas» de H2-03 y H2-04 en la suite de entonces; el conteo por fichero medido hoy es 21 + 19 = 40. La cifra del documento queda desactualizada y conviene corregirla en un commit propio (no se toca aquí).

## 6. Diseño multi-hogar (H2-05) — SOLO DISEÑO

Commit `3188e70`. Documento: `docs/hito2/multihogar.md`. **No hay código, ni tests, ni persistencia, ni backend.**

- Supuestos: D2, D10 (parámetros del optimizador por hogar) y D11 (los tipos nacen sin `household_id`).
- Contiene: entidades y ámbitos (privado por hogar frente a compartido: `Product` y `PriceObservation` compartidos; `ProductMatch` revisado, privado), roles (Owner y Member) y permisos, autorización en backend, aislamiento, RLS de PostgreSQL como defensa en profundidad, amenazas (invitaciones, caché compartida, logs, borrado, abuso) y estrategia de pruebas de aislamiento.
- Todo lo que dice está pendiente de decisión (apartado 9, bloque B) y de una implementación que no está autorizada.

## 7. Informe actualizado de pruebas y compatibilidad

### 7.1 Suite completa

Evidencia: commit `2ac188d`, Windows 11 Pro 10.0.26200, rama `hito2-preparacion`, Python 3.14.7.

| Comando | Resultado |
|---|---|
| `.venv\Scripts\python -m pytest -q` | **1938 passed, 7 skipped, 3 deselected** en 89 s |

Los 7 skipped proceden de la batería de contrato de proveedores (ver 7.2). Las cifras son las que informa el propio pytest, sin cambios de configuración.

### 7.2 Conteos por bloque

Mismo commit, entorno y Python. Cada fila es un comando `.venv\Scripts\python -m pytest -q <ficheros>`.

| Bloque | Ficheros | Resultado |
|---|---|---|
| H2-01 tipos | `tests/test_productos.py` | 68 passed |
| H2-02 adaptador | `tests/test_adaptador_articulo.py` | 425 passed |
| H2-03 matching | `tests/test_clasificacion_emparejamiento.py` | 21 passed |
| H2-04 frescura | `tests/test_frescura.py` | 19 passed |
| H2-05 multi-hogar | (ninguno: solo diseño) | 0 |
| PoC (Hito 0) | `tests/test_poc_cli.py`, `test_poc_cliente_contador.py`, `test_poc_traductores.py`, `test_poc_transporte_redirecciones.py` | 44 passed |
| Contrato de proveedores | `tests/test_contrato_proveedores.py`, `test_integraciones_contrato.py`, `test_integraciones_dto.py`, `test_proveedor_referencia.py` | 97 passed, 7 skipped |
| Guardián del núcleo | `tests/test_nucleo.py`, `tests/test_nucleo_regresion.py` | 68 passed |

Los bloques nuevos del Hito 2 suman 533 pruebas (68 + 425 + 21 + 19). La suma de filas no es la suite: hay muchos otros ficheros del prototipo y del núcleo previos.

### 7.3 Compatibilidad de Python

Documento: `docs/hito2/compatibilidad_python.md` (verificación de la fase de preparación, no repetida aquí).

- Dominio, imports y pruebas del dominio verificados en **3.11, 3.12, 3.13 y 3.14** (249 passed, 13 deselected, 0 failed en cada una). Instalación en 3.11 a 3.13 solo con `--ignore-requires-python`.
- La suite completa y Playwright con navegador solo se han ejecutado en 3.14. Solo Windows.
- **`requires-python` sigue en `>=3.14` (D1)**: `pyproject.toml` no se toca en el Hito 2. Bajar el mínimo es una decisión de Arquitectura (apartado 9).
- **La ejecución de los tipos nuevos (H2-01 a H2-04) en 3.11 a 3.13 no se ha comprobado**: la evidencia de esas versiones es anterior a ellos.

## 8. Registro de deuda técnica

Documento: `docs/hito2/deuda_transicion.md` (commit `236d3cc`). Separa la deuda de transición de los cambios autorizados. Diez deudas:

| Id | Deuda | Estado |
|---|---|---|
| DT-01 | `cupon*` a `ajuste*` (D6) | Pospuesta |
| DT-02 | Retirar `Articulo` (D5) | No autorizada |
| DT-03 | Retirar los 8 adaptadores `comparador/*` con `import *` (`alertas`, `cestas`, `costes`, `cupones`, `historico`, `lista`, `ofertas`, `salud/valorar`) | Abierta |
| DT-04 | Reescribir los normalizadores de tiendas para la capa de integración | Abierta |
| DT-05 | `web/edicion.js` replica `coste_semana` | Abierta |
| DT-06 | Helpers privados `_eur`, `_num`, `_semanas` compartidos con `personal/cupones.py` | Abierta |
| DT-07 | `pip install -e .` en cada entorno | Abierta |
| DT-08 | Nombres históricos `nucleo` en tests y fixtures y alias `_nucleo` en `comparador/cestas.py` | Parcial |
| DT-09 | CET/CEST a mano sin `tzdata` (D1) | Abierta |
| DT-10 | Migrar `costes`, `emparejar`, `cestas` a los tipos nuevos (pasos 3 a 7) | No autorizada |

## 9. Decisiones pendientes para Arquitectura

Ninguna de las recomendaciones se ha aplicado. Fuentes: `matching_y_frescura.md` apartado 4 (bloque A), `multihogar.md` apartado 9 (bloque B) y `tipos_y_adaptador.md` y `diseno_producto_observacion.md` (bloque C).

### A. Matching y frescura

1. **Criterio de nivel y política de decisión** (señales, cortes, si `ALTERNATIVA` puede aceptarse sin revisión). Recomendación: aprobar la estructura de tres niveles y fijar los cortes **después** de medir con datos reales; hoy no hay evidencia que los respalde.
2. **Antigüedad máxima por proveedor** (`PoliticaFrescura`). Recomendación: un máximo por proveedor, fijado tras conocer la fecha de actualización real de cada fuente (Hito 0).
3. **Proveedor sin máximo y sin `valido_hasta`.** Hoy `CADUCADA`. Recomendación: mantenerlo; es lo prudente y obliga a configurar cada proveedor.
4. **¿Una observación sin zona sirve a una zona concreta?** Hoy no. Recomendación: mantener el no hasta que los proveedores den zona de forma fiable.
5. **Prioridad de `POR_UNIDAD_MEDIDA` y desempate de igual instante (precio mayor).** Recomendación: conservar `OFERTA` > `LINEAL` > `POR_UNIDAD_MEDIDA` y el desempate por precio mayor (prudente para el coste).
6. **¿Rechazar una observación futura?** Hoy se tolera por desfase de reloj. Recomendación: tolerar hasta un margen pequeño fijado por Arquitectura; rechazar más allá.

### B. Multi-hogar

7. **¿`household_id` en los tipos de dominio o solo en la persistencia?** Recomendación: solo en persistencia y servicio (D11).
8. **¿`ProductMatch` revisado privado por hogar?** Recomendación: sí.
9. **¿Un Member puede cambiar parámetros del optimizador y el CP?** Recomendación: no en la primera versión; solo Owner.
10. **¿Varios Owner y consentimiento para degradar?** Recomendación: varios Owner; un Owner solo se degrada a sí mismo.
11. **¿Invitaciones en el MVP?** Recomendación: enlace de un solo uso, caducidad corta y solo rol Member.
12. **¿RLS desde la primera persistencia?** Recomendación: sí, en las tablas privadas, además de la autorización lógica.
13. **Resolución del hogar en la petición.** Recomendación: segmento de ruta, verificado contra la membresía.
14. **Política de borrado de hogar.** Recomendación: borrado lógico con plazo de gracia (por ejemplo 30 días) y borrado definitivo diferido.
15. **Datos personales en servidor (RGPD).** Recomendación: guardar el mínimo y definir exportación y borrado antes de abrir a hogares reales; requiere revisión legal fuera de este informe.
16. **Cupones y fidelización privados por hogar.** Recomendación: fuera de alcance por ahora.

### C. Tipos, adaptador y modelo

17. **Añadir `tzdata`** (y sustituir las reglas CET/CEST manuales). Recomendación: sí, cuando se autorice tocar dependencias; reduce DT-09 sin riesgo.
18. **`OFERTA` frente a `al_peso` en la observación principal.** Hoy un artículo al peso y en oferta da tipo `OFERTA` y `al_peso` queda solo en `Product`. Recomendación: mantenerlo; la oferta manda y el €/kg vuelve a calcularse desde la observación `POR_UNIDAD_MEDIDA`.
19. **Fecha sin hora como medianoche de Madrid.** Hoy se toma la medianoche local y se anota el supuesto `fecha_sin_hora`. Recomendación: mantenerlo para la migración de datos históricos, no para proveedores reales (que deben dar la hora).
20. **`nivel` y `decision` opcionales hasta clasificar** (`tipos_y_adaptador.md`, decisión abierta 7.1). Recomendación: mantenerlos opcionales mientras el matching siga sin umbrales aprobados.
21. **Relación entre `ProductoLista` e `Ingredient`.** Recomendación: conservar `ProductoLista` como tipo de lectura.
22. **Python mínimo.** Recomendación: no bajar `requires-python` hasta ejecutar la suite completa y Playwright en 3.11; declarar 3.11 como mínimo del dominio solo en la documentación.
23. **Orden de la migración (pasos 3 a 7).** Recomendación: no empezar la persistencia (paso 6) hasta cerrar las decisiones 1 a 5 y la identidad de `Product` por retailer (D2 ya lo fija).

## 10. Estado del Hito 0 — NO SUPERADO

Documentos: `docs/poc/proveedores_limites.md`, `docs/poc/terminos_uso.md`, `docs/poc/guia_ejecucion.md`. Commits `febbb7c`, `6bae6a5`, `2ac188d`, `369053b`, `a8902df`.

Hechos verificados:

- La cuenta gratuita de ReefAPI la creó Alberto. **La clave sigue pendiente**: falta su «hecho».
- **No se ha hecho ninguna consulta real** a ninguna API.
- PoC preparada en modo en seco (código de PoC, no adaptador de producción; transporte inyectable, contador persistente, CLI en seco por defecto): plan de **54 peticiones y 74 créditos** (límite operativo 80) y Superfudis en **3 peticiones** (límite 15), desactivado por defecto. Pruebas: 44 passed, todas con transporte falso.
- `2ac188d`: el transporte `urllib` no sigue redirecciones y toda 3xx es `RespuestaInvalida`, sin filtrar la clave.
- Términos de uso de los dos proveedores: **inciertos** (no hay permiso ni prohibición de caché; origen de los datos no declarado). Decisión de producto de Alberto (2 dic 2026), solo para uso personal: acepta esa incertidumbre. **No está confirmada por escrito con los proveedores, no es un «Go» y no requiere validación del arquitecto.** Regla vigente: no se persisten ni redistribuyen respuestas reales hasta aclarar los permisos de almacenamiento.
- Por validar: la URL base, las rutas y la forma de respuesta de ReefAPI, que no son públicas.

Criterios D9 y estado (texto de la «Resolución de Arquitectura y autorización del Hito 2», D9). Se aplica a Mercadona con los dos candidatos si ambos son viables, usando la lista de 23 productos si la cobertura lo permite. Se registran las consultas, las respuestas normalizadas, los créditos o peticiones consumidos y las limitaciones. No se aprueba un proveedor si sus términos no permiten el uso previsto.

| # | Criterio D9 | Estado |
|---|---|---|
| 1 | Autenticación y consulta real | Pendiente (clave de ReefAPI sin entregar; Superfudis sin probar) |
| 2 | Productos de Mercadona en 08830 | Pendiente |
| 3 | Identificación de producto y retailer | Pendiente |
| 4 | Precio numérico válido, moneda y fecha/hora | Pendiente |
| 5 | Correspondencia con los DTO | Pendiente (solo probado con el proveedor falso) |
| 6 | Comportamiento ante errores, timeout y límites | Pendiente con datos reales (cubierto con transporte falso: 44 passed) |
| 7 | Cobertura real de EAN (cuántos sí y cuántos no) | Pendiente |
| 8 | Términos que permitan el uso previsto, incluidos almacenamiento y caché | Pendiente: inciertos. La decisión de producto de Alberto cubre solo el uso personal y no sustituye este criterio |

Además siguen por validar la URL base, las rutas y la forma de respuesta de ReefAPI, que no son públicas.

## 11. Lo no autorizado que no se ha hecho

- **Persistencia** de los tipos nuevos (ni almacén ni migración de `almacen.py`).
- **API REST**, backend y autenticación.
- **UI** nueva o cambios en `web/`.
- **Adaptador real** de proveedor (la PoC es de PoC, no de producción).
- **Matching global** entre retailers (D2 lo excluye) y fusión por EAN.
- **Umbrales** de matching y de frescura: ninguno aprobado.
- **Umbral de ahorro de 5 €**: no es un valor aprobado; no existe en el código.
- Migración de consumidores, retirada de `Articulo`, renombrado `cupon*` a `ajuste*`, cambios en `comparador/` o en `pyproject.toml`.
- Multi-hogar: ningún código ni prueba.
- Ninguna consulta real a ningún proveedor y ninguna respuesta real guardada en el repositorio.

## Anexo: comandos de reproducción

```
git log --oneline e973933..HEAD
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m pytest -q tests/test_productos.py
.venv\Scripts\python -m pytest -q tests/test_adaptador_articulo.py
.venv\Scripts\python -m pytest -q tests/test_clasificacion_emparejamiento.py tests/test_frescura.py
```
