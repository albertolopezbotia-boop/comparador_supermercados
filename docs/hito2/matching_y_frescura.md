# Matching por niveles y frescura (H2-03 y H2-04)

Capas nuevas en `src/smart_shopping/domain/`. **No cambian** `emparejar.py`, `comparador/`, `pyproject.toml`, la persistencia ni los umbrales aprobados (no hay ninguno aprobado). Decisiones aplicadas: D2 (un `Product` por retailer, sin matching global ni fusión entre retailers), D3 (tres niveles; ningún corte numérico aprobado) y D4 (frescura configurable por proveedor).

## 1. Matching (`clasificacion_emparejamiento.py`)

Tres cosas separadas:

| Parte | Qué es | Quién la fija |
|---|---|---|
| Clasificación | `NivelEmparejamiento`: `EXACTA`, `EQUIVALENTE`, `ALTERNATIVA` | `Clasificador` (Protocol) inyectado |
| Confianza | `ProductMatch.puntuacion`: la puntuación 0-100 de `emparejar`. **Experimental**, no es una probabilidad calibrada | heurística actual, sin cambios |
| Decisión | `ACEPTADA`, `REVISAR`, `RECHAZADA` | `PoliticaDecision` (Protocol) inyectada |

- `Candidato(producto_lista, product, puntuacion, aproximado)` es la salida de `candidatos` ya con su `Product`. `crear_match(candidato, clasificador, politica)` devuelve un `ProductMatch` con nivel, puntuación, motivo (el del clasificador más «puntuación experimental N») y decisión. `crear_matches` rechaza el par (producto de lista, producto de retailer) duplicado.
- `ClasificadorExperimental(corte_exacta=, corte_equivalente=)` y `PoliticaExperimental(aceptar_desde=, revisar_desde=)` son ejemplos marcados `EXPERIMENTAL = True`; sus parámetros son obligatorios y por nombre, sin valores por defecto. No son reglas de negocio.
- Revisión manual: `aplicar_revision(match, Revision(accion, nivel))` devuelve un match nuevo con `revisado_manualmente=True`. `ACEPTAR` y `RECHAZAR` fijan la decisión; `CAMBIAR_NIVEL` fija el nivel y acepta. Producto y puntuación no cambian. `reevaluar(...)` devuelve el match tal cual si ya está revisado: la revisión prevalece sobre la política.
- D2: el match referencia siempre el `product_ref` de un único `Product`. Un mismo EAN en dos retailers produce dos matches independientes; no existe ninguna función que cruce retailers (prueba explícita).

## 2. Frescura (`frescura.py`)

`PoliticaFrescura({proveedor: timedelta})` sin valor por defecto; el reloj es inyectable (`Reloj`, `RelojFijo`, `vigente_ahora`); las funciones puras reciben `ahora` con zona horaria.

Estado por observación (`evaluar`, mismo orden de entrada, nada se modifica ni se borra):
`VIGENTE`, `CADUCADA` o `NO_APLICABLE` (SOCIO: se conserva, no se aplica a la cesta).

`vigente(observaciones, ahora, politica, *, zona)` devuelve la observación vigente o `None`. Las caducadas nunca se devuelven como actuales.

### Tabla de casos

| Caso | Resultado |
|---|---|
| `SOCIO`, con cualquier fecha | `NO_APLICABLE`; nunca vigente |
| Con `valido_hasta` | vigente si `ahora <= valido_hasta` (inclusivo); **prevalece** sobre el máximo, también si es más vieja que el máximo |
| Sin `valido_hasta`, proveedor con máximo | vigente si `ahora - observado_en <= máximo` (inclusivo) |
| Sin `valido_hasta` y proveedor ausente o sin máximo | `CADUCADA` (sin base para darla por actual; nada se inventa) |
| `observado_en` posterior a `ahora` | edad negativa: se juzga igual por `valido_hasta` o máximo (se tolera desfase de reloj) |
| Zona | debe coincidir exactamente; `zona=None` solo casa con observaciones sin zona; no hay comodín ni degradación a «sin zona» |
| Varias vigentes | gana el tipo `OFERTA` sobre `LINEAL`, y este sobre `POR_UNIDAD_MEDIDA` (dato derivado, solo si no hay otro) |
| Varias del mismo tipo | gana la de `observado_en` más reciente |
| Mismo instante | desempate determinista, independiente del orden: `valido_hasta` mayor (ausente, el menor), luego precio mayor (prudente para el coste), luego `proveedor` y `referencia_origen` en orden de texto (ausente = vacío) |
| Oferta caducada y lineal vigente | la lineal; la oferta se devuelve marcada `CADUCADA` en `evaluar` |
| Observaciones de productos distintos | `ValueError` (se filtra por producto antes) |
| Nada vigente | `None` |

No se considera `disponible` ni `promocion` (condiciones): quedan fuera de esta capa.

## 3. Qué es experimental

La puntuación, `ClasificadorExperimental`, `PoliticaExperimental` y sus cortes. No hay valores aprobados de corte, ni de antigüedad máxima.

## 4. Parámetros que debe fijar Arquitectura

1. Criterio de nivel (señales y cortes) y política de decisión (si `ALTERNATIVA` puede aceptarse sin revisión, cortes de aceptar/revisar).
2. Antigüedad máxima por proveedor (`PoliticaFrescura`).
3. Qué hacer con un proveedor sin máximo y sin `valido_hasta` (hoy: `CADUCADA`).
4. Si una observación sin zona puede servir a una zona concreta (hoy: no).
5. Prioridad de `POR_UNIDAD_MEDIDA` y desempate de igual instante (precio mayor).
6. Si una observación futura debe rechazarse (hoy: se tolera).

## 5. Verificación

- Comando: `.venv\Scripts\python -m pytest -q`. Pruebas nuevas: `tests/test_clasificacion_emparejamiento.py` y `tests/test_frescura.py`.
- Conteo: suite completa 1910 passed, 7 skipped, 3 deselected (22 pruebas nuevas de H2-03 y H2-04 incluidas: 1888 antes de H2-04 más 22). Base: commit d793243 (H2-03). Entorno: Windows 11, Python 3.14.7.
