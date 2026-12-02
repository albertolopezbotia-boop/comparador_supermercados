# Anexo al informe del Hito 1: respuesta a «Feedback DEV Hito 1»

Anexo a `docs/informe_arquitecto_hito1.md` (no lo sustituye). Rama `nucleo-dominio`, 2 de diciembre de 2026.
Base de comparación: `d982dcf` (estado del informe) frente a `HEAD` (`26855ad`). Solo documentación: este anexo
no cambia código.

## 1. Qué ha cambiado desde el informe

- El dominio ya no es `nucleo/` sino `src/smart_shopping/domain/` (layout `src`); `nucleo` se ha eliminado sin alias
  (`6573793`). Decisión 1 del informe: resuelta como indicó arquitectura (3.1).
- El guardián de independencia se amplía (FastAPI, requests, httpx, markupsafe, subpaquetes) y se añade una
  ejecución aislada con `python -I` (`8a96f13`).
- Los cupones manuales y `EstadoCupon` salen del dominio a `src/smart_shopping/personal/cupones.py`; el dominio
  expone puntos de extensión (`AjusteCoste`, `ResultadoAjuste`, `DescuentoCesta`) (`f1fc703`). Decisiones 3 y 5.
- Normalizadores: documentados 7 de texto y 4 numéricos; solo `normalizar_texto` y `valorar._norm` eran
  equivalentes y se consolidan en `domain/texto.py` (`f445008`). Se descarta unificar el resto (decisión 4,
  que proponíamos unificar, queda corregida por 3.4).
- Cantidad, formatos y envases: 77 tests nuevos y `domain/unidades.py` con `MagnitudIncompatible` y `convertir()`,
  aún sin uso en el prototipo (`7ea9673`).
- Instalación limpia con script y evidencia (`60e24b4`) y propuesta de Python sin fijar (`26855ad`, decisión 6).
- Suite completa: de 1046 a **1201 passed, 3 deselected** (+155). Cambio visible para usted: la dependencia
  `nucleo` desaparece y hace falta `pip install -e .` en cada entorno.

Evidencia de la suite (ejecutada para este anexo, `.venv\Scripts\python -m pytest -q`, Python 3.14.7):

```
........................................................................ [100%]
1201 passed, 3 deselected in 83.44s (0:01:23)
```

Subconjunto del dominio y lo personal (`tests/test_nucleo.py`, `test_cantidad_unidades.py`,
`test_normalizadores.py`, `test_nucleo_regresion.py`, `test_cupones.py`, `test_costes_cupones.py`,
`test_cestas_cupones.py`): 228 passed en 1,45 s.

## 2. DEV-01 a DEV-10

**Correspondencia inferida.** De su respuesta solo conocemos con certeza DEV-03, 04, 05, 06, 07, 08 y 10. Los
códigos **DEV-01 (estructura del paquete), DEV-02 (lectores como prototipo y referencia) y DEV-09 (alcance del
Hito 2) están inferidos por nosotros; usted debe confirmarlos** (decisión 4 de la sección 10).

| Código | Acción | Estado | Módulos y pruebas afectados | Evidencia | Pendiente y riesgos |
|---|---|---|---|---|---|
| DEV-01 (inferido) | Estructura `src/smart_shopping/domain` | Resuelta | `src/smart_shopping/domain/*` (12 módulos, incluidos `texto.py` y `unidades.py`), `pyproject.toml` (`where = [".", "src"]`), imports de `comparador/` y tests | `6573793`; suite 1201 passed; `docs/hito1/inventario.md` sección 6 | Hay que ejecutar `pip install -e .` en cada entorno. Los adaptadores `comparador/` siguen con `import *`. |
| DEV-02 (inferido) | Lectores Playwright como prototipo y referencia, no adaptadores de producción | Resuelta como decisión; sin código nuevo | `comparador/tiendas/*` sin tocar; `docs/poc/lista_referencia.csv` | Este anexo y `docs/poc/README.md` (oráculo de la PoC); tests de tiendas siguen en verde | Los lectores quedan como oráculo; si el Hito 0 da No-Go habrá que reconsiderar. No hay `GroceryProvider` todavía (sección 5, Hito 2). |
| DEV-03 | Guardián de independencia | Resuelta | `tests/test_nucleo.py` (40 casos) | `8a96f13`, `f1fc703`; `test_nucleo.py`: 40 passed | El guardián es estático (`ast`) más una ejecución con `python -I`; no detecta imports dinámicos. Riesgo bajo. |
| DEV-04 | Normalización y pruebas (3.4, 3.6) | Resuelta parcialmente | `domain/texto.py`, `domain/unidades.py`; `tests/test_normalizadores.py` (61), `tests/test_cantidad_unidades.py` (77) | `f445008`, `7ea9673`; `docs/hito1/normalizadores.md`, `magnitudes_incompatibles.md` | Pendiente de su aprobación: que `cantidad_envase` lance `MagnitudIncompatible` en lugar de devolver `None` y marcar `revisar` (decisión 1). `convertir()` no se usa aún. |
| DEV-05 | Instalación limpia con evidencia y script | Resuelta con limitación | `scripts/verificar_instalacion.py`; `docs/hito1/evidencia_instalacion.md` | `60e24b4`; wheel y sdist construidos, 13 módulos importados, 228 tests pasan en un venv aislado | `test_emparejar.py` y `test_lista.py` dependen de `config/` y de rutas del repo (185 fallos fuera del repo): el wheel no empaqueta `config/` (decisión 3). |
| DEV-06 | Versión de Python (3.7), sin fijar | Resuelta como propuesta | `docs/hito1/propuesta_python.md`; `pyproject.toml` sin cambios (`>=3.14`) | `26855ad`; solo 3.14.7 instalada en el equipo | 3.11, 3.12 y 3.13 sin verificar. Sin lockfile. Decisión 5. |
| DEV-07 | Cupones personales aislados (3.3, 3.5) | Resuelta | `smart_shopping/personal/cupones.py`; `domain/costes.py`, `domain/cestas.py`; `tests/test_cupones.py` (27), `test_costes_cupones.py` (15), `test_cestas_cupones.py` (6) | `f1fc703`; los 48 casos pasan; guardián `test_el_dominio_no_importa_lo_personal` | Deuda de transición (sección 8): campos `cupon*` en `Coste`, helpers privados compartidos (`_eur`, `_num`, `_semanas`). |
| DEV-08 | Matriz de cumplimiento de la sección 5 | Resuelta (este anexo) | Ninguno | Sección 5 de este anexo, contrastada con el código | La matriz es de nuestro análisis; usted debe contrastarla. |
| DEV-09 (inferido) | Alcance del Hito 2 | Pendiente (depende del Hito 0) | Ninguno | Sección 7 de este anexo | Condicionado a la elección de proveedor. |
| DEV-10 | Plan actualizado | Resuelta (este anexo) | Ninguno | Sección 8 de este anexo | Las estimaciones son orientativas. |

## 3. Observaciones 3.1 a 3.8

| Obs. | Petición | Estado | Módulos y pruebas | Evidencia | Pendiente y riesgos |
|---|---|---|---|---|---|
| 3.1 | Estructura `src/smart_shopping/domain`; independiente, sin SQLite, Playwright ni FastAPI; reglas probadas sin navegador, red ni BD | Resuelta | `domain/*`; `tests/test_nucleo.py`, `test_nucleo_regresion.py` | `6573793`, `8a96f13`; el guardián (`PROHIBIDOS` en `tests/test_nucleo.py`) cubre `comparador`, `sqlite3`, `playwright`, `fastapi`, `requests`, `httpx`, `pathlib`, `os`, `yaml`…; `python -I` importa el dominio solo con `src` en el path | Se permite `csv` (solo interpreta texto ya leído). Las dependencias externas se pasan como datos o `Protocol`. |
| 3.2 | Lectores como prototipo y referencia, no producción | Resuelta como decisión; sin código | `comparador/tiendas/*`, `docs/poc/lista_referencia.csv` | Sin cambios de código en `tiendas/` desde `d982dcf` | Los lectores tienen `buscar(termino)` (`comparador/tiendas/base.py:45`) sin contrato formal. Ver Hito 2. |
| 3.3 | Promociones públicas en dominio; cupones, saldos y descuentos de cuenta fuera, aislados | Resuelta | `domain/ofertas.py`, `smart_shopping/personal/cupones.py` | `f1fc703`; ver sección 4 | Los saldos y abonos de fidelización no existen como código. |
| 3.4 | No unificar por parecido; distinguir unidades del dominio de la normalización de respuestas externas | Resuelta | `domain/texto.py`; `tests/test_normalizadores.py` (61: batería de 23 entradas, `test_las_cinco_variantes_no_son_intercambiables`, `test_coinciden_en_texto_limpio`) | `f445008`; `docs/hito1/normalizadores.md` | Los normalizadores de respuestas externas (`_a_articulo`, `_contenido`, `mercadona._numero`, `_sin_acentos`) siguen en `comparador/tiendas/*` y son candidatos a la capa de proveedores (Hito 2). |
| 3.5 | `EstadoCupon` fuera del núcleo | Resuelta | `personal/cupones.py` | `f1fc703`; `test_lo_personal_si_depende_del_dominio_y_no_al_reves` | `motivo_no_vigente` (que en el informe quedaba en el núcleo) también pasa a `personal` (`personal/cupones.py:186`). |
| 3.6 | Reforzar pruebas de Cantidad, formatos, transformaciones y envases; prohibir convertir magnitudes incompatibles | Resuelta en `convertir()`; pendiente en el prototipo | `domain/unidades.py`; `tests/test_cantidad_unidades.py` (77) | `7ea9673`; `docs/hito1/magnitudes_incompatibles.md` | `cantidad_envase` (`domain/costes.py:108`) aún devuelve `None` y marca `revisar`. No se cambia sin su aprobación (decisión 1). |
| 3.7 | No fijar Python 3.13; propuesta con evidencia | Resuelta como propuesta | `docs/hito1/propuesta_python.md` | `26855ad`; sección 6 | Sin fijar. Verificación de otras versiones pendiente. |
| 3.8 | Instalación limpia con evidencia y script | Resuelta con limitación | `scripts/verificar_instalacion.py` | `60e24b4`; resumen en DEV-05 | `config/` no empaquetado. |

## 4. Promociones públicas frente a cupones personales

**En `smart_shopping/domain` (públicas, acreditables):**
- `ofertas.py` (`parsear_oferta`, `Oferta`): tipos `multiunidad` (NxM y «2.ª unidad al X %»), `descuento_unidad`,
  `informativa` y `desconocida`. Texto no entendido pasa a `desconocida` y no se asume descuento.
- `costes.py` (`coste_semana`, `_multiunidad`): respeta las condiciones. Si comprar el grupo supera la vida útil,
  no se aplica el ahorro y se avisa («caducan antes»); `reglas_vida_desde_filas` y `vida_util_para` aportan la vida útil.
- `Articulo` transporta `en_oferta`, `texto_oferta` y `precio_socio`; el dominio **no** usa `precio_socio` en
  ningún cálculo (solo `modelo.py` lo declara).
- Puntos de extensión: `AjusteCoste` y `ResultadoAjuste` en `costes.py`, `DescuentoCesta` en `cestas.py`
  (`construir_cestas(vales=...)`). El dominio no conoce quién los implementa.

**En `smart_shopping/personal` (fuera del alcance base):** `cupones.py` con `Cupon`, `EstadoCupon`,
`cupones_desde_texto`, `motivo_no_vigente`, `casa_con`, `AjusteCupon` y `coste_semana(..., cupon=...)`, que
compone el dominio con el ajuste. Vales de cesta: aplican por `DescuentoCesta`.
**No existen como código:** saldos de fidelización, abonos manuales y descuentos de cuentas personales (solo
cupones y vales de `cupones.csv`).

**Cómo lo vigila el guardián** (`tests/test_nucleo.py`):
- `test_el_dominio_no_importa_lo_personal` (por módulo): ningún módulo del dominio importa
  `smart_shopping.personal` ni un módulo `*.cupones`.
- `test_lo_personal_si_depende_del_dominio_y_no_al_reves`: la dependencia solo va de personal a dominio.
- `test_el_dominio_acepta_un_ajuste_externo_sin_conocer_cupones`: el dominio funciona con un ajuste ajeno.
- Limitación: el guardián es estático; un import dinámico no se detectaría.

## 5. Matriz de cumplimiento de la sección 5

Contrastada con el código en `HEAD`. «No existe» significa que no hay fichero ni símbolo.

| Requisito | Estado | Evidencia en el código | Hito |
|---|---|---|---|
| Multi-hogar: varios hogares, roles Owner/Member, `household_id` en entidades privadas, autorización en backend, aislamiento con tests; RLS posterior | Pendiente | No existe ningún concepto de hogar, rol ni `household_id` (sin código de hogares ni roles en `src/` ni `comparador/`); no hay backend ni FastAPI; el esquema de `comparador/almacen.py` no tiene columna de hogar | Hito 2 (diseño) y siguientes |
| Modelo con `Ingredient`, `Product`, `ProductMatch` y `PriceObservation` separados | Parcial | `modelo.py`: `ProductoLista` (necesidad de la lista, cercano a `Ingredient`), `Articulo` (producto de tienda **y** observación de precio mezclados: lleva `precio`, `fecha`, `en_oferta`), `Ficha` (ingredientes y EAN). No existe `ProductMatch` con confianza: `emparejar.py` devuelve candidatos ordenados sin nivel exacta/equivalente/alternativa. No existen `Ingredient`, `Product`, `ProductMatch` ni `PriceObservation` como tipos | Hito 2 |
| Trazabilidad de precios: producto, retailer, zona/CP, precio y moneda, tipo de precio, condiciones de promoción, fecha y hora, proveedor y origen, política de frescura | Parcial | `comparador/almacen.py`, tabla `precios`: guarda `precio_lineal`, `descuento_directo`, `valor_vale`, `precio_efectivo`, `en_oferta`, `texto_oferta`, `precio_socio`, `disponible` y `fecha`; la tabla `articulos` guarda `tienda`, `id_tienda`, `url`, `ean`. **Faltan:** CP por precio (el CP es un ajuste global, `config/ajustes.toml`), moneda (implícita en euros), proveedor y referencia de origen (la fuente es siempre el lector), tipo de precio explícito y hora (la fecha se compara con TTL, `busqueda_reciente(max_horas)`). Frescura: caché por horas configurable (`cache_precios_horas`) y TTL de vacíos, no una política por proveedor | Hito 2 |
| Contrato `GroceryProvider` con capacidades opcionales; traducción, errores, límites, timeouts y caché en la capa de integración | Pendiente | No existe. Hay un `Protocol` informal de tienda con `buscar(termino) -> list[Articulo]` (`comparador/tiendas/base.py:45`), excepciones `TiendaFallida` y `TiendaBloqueada` y caché en `Almacen`; no hay capacidades, DTO ni límites declarados | Hito 2 |
| Optimizador híbrido: coste, desplazamiento, máximo de tiendas adicionales, umbral de ahorro neto, alternativas, explicación, parámetros configurables | Parcial | `domain/cestas.py` (`construir_cestas`, `elegir_linea`, `_etiquetar`, `opciones_alternativas`): coste, alternativas y etiquetas. **Faltan:** coste de desplazamiento, límite de tiendas adicionales y umbral de ahorro neto (el de 5 € no existe en el código). La tienda «con coche» es manual: `con_coche = True` en `comparador/tiendas/mercadona.py:153` y la opción `--con-coche` en `proceso.py`; no se evalúa si compensa | Hito 2 y siguientes |

Resumen: 0 cumplidos, 3 parciales (modelo, trazabilidad, optimizador), 2 pendientes (multi-hogar, contrato).
Nada de esto se implementa en este bloque.

## 6. Propuesta de versión de Python (PROPUESTA, no fijada)

Detalle y fuentes en `docs/hito1/propuesta_python.md`.

- **Mínima (PROPUESTA): 3.11.** Es el suelo técnico real: `rapidfuzz` exige `>=3.11` y el prototipo usa `tomllib`.
  El análisis estático no encuentra sintaxis de 3.12 a 3.14.
- **Recomendada (PROPUESTA): 3.14 mientras sea la única verificada.** Construye (wheel y sdist), instala y pasa
  228 tests en venv aislado, y la suite completa da 1201 passed. Soporte de CPython hasta oct-2030.
- **3.12 y 3.13: candidatas, no verificadas.** Solo hay 3.14.7 en el equipo; `py -3.13/-3.12/-3.11` no
  encuentran intérprete. No recomendamos fijar ninguna sin pasar `python scripts/verificar_instalacion.py --python <ver>`.
- Compatibilidad de dependencias: `rapidfuzz` 3.14.7 `>=3.11`, PyYAML 6.0.4 `>=3.10`, Jinja2 3.1.6 `>=3.7`,
  playwright 1.65.3 `>=3.10`.
- Falta lockfile o restricciones; se propone congelar el `pip list --format=freeze` del entorno verificado.
- `pyproject.toml` no se ha tocado (`requires-python = ">=3.14"`).

## 7. Alcance del Hito 2

Se mantiene el objetivo: contrato `GroceryProvider`, DTO y adaptador del proveedor seleccionado, condicionado al
Hito 0. La secuencia de hitos no cambia.

**Si el Hito 0 elige proveedor:** contrato + DTO + adaptador real (Superfudis o ReefAPI) con su informe y Go/No-Go.

**Si el Hito 0 no decide**, solo se avanza en contrato, DTO y pruebas con datos reproducibles, sin validar
integraciones reales:
1. Definir `GroceryProvider` (con capacidades opcionales) y los DTO de producto y observación de precio, con
   los campos de trazabilidad de la sección 5 (CP, moneda, tipo de precio, fecha y hora, proveedor, referencia
   de origen).
2. Un proveedor falso alimentado por `docs/poc/lista_referencia.csv` y por fixtures de `tests/fixtures/`.
3. Pruebas de contrato (la misma batería para cualquier proveedor, también para el falso) y de errores, timeouts y límites con el falso.
4. Traducción de respuestas externas a DTO con los normalizadores candidatos de `comparador/tiendas/*` (`_a_articulo`,
   `_contenido`, `_sin_acentos`), usando `interpretar_formato` e `interpretar_contenido` del dominio como frontera.
5. Separar `Articulo` en producto y observación de precio (a decidir con usted antes).

Quedan fuera sin Hito 0: cualquier adaptador real, cobertura en 08830 y comparación con los lectores.

## 8. Plan actualizado (DEV-10)

Tamaños: S = 1 día o menos, M = 2-4 días, L = 5 días o más. Estimaciones orientativas.

| Entregable | Depende de | Tamaño | Riesgo |
|---|---|---|---|
| Hito 0: cuentas, POC-02 a POC-06, informe y Go/No-Go por proveedor | Credenciales y límite de gasto (decisión del informe, punto 7) | M | Cobertura, licencias, cuotas |
| Contrato `GroceryProvider` y DTO | Decisión 4; puede ir antes del Hito 0 | M | Contrato demasiado ajustado a un proveedor |
| Proveedor falso y pruebas de contrato | Contrato | S | Bajo |
| Adaptador del proveedor elegido | Go del Hito 0 | M a L | Depende de la API |
| Separar `Articulo` en producto y observación | Contrato y DTO | M | Rompe adaptadores y tests |
| Trazabilidad de precios (esquema y política de frescura) | DTO | M | Migración de `almacen.py` |
| Multi-hogar (modelo, roles, autorización, tests de aislamiento) | API REST | L | Alto, sin base actual |
| Optimizador híbrido (desplazamiento, límite de tiendas, umbral de ahorro) | Parámetros por hogar | L | Alto |
| Cierre de `cantidad_envase` con `MagnitudIncompatible` | Su decisión 1 | S | Cambia resultados del prototipo |
| Verificar Python 3.11, 3.12 y 3.13 con el script | Instalar intérpretes | S | Pueden aparecer fallos |

**Tareas de transición (deuda conocida):**
1. `Coste` conserva `cupon`, `descuento_cupon`, `cupon_motivo` y `cupon_mas_hoy`, y `Opcion.cupon` es un objeto
   opaco; renombrar a «ajuste» cambiaría aserciones (decisión 2).
2. `AjusteCupon` usa helpers privados de `domain.costes` (`_eur`, `_num`, `_semanas`): hacerlos públicos o duplicarlos.
3. Los adaptadores de `comparador/` siguen con `import *`: sustituir por listas explícitas.
4. `pip install -e .` en cada entorno (documentado en `inventario.md`, sección 6).
5. `config/` fuera del wheel: `test_emparejar.py` y `test_lista.py` no corren fuera del repo (decisión 3).
6. Retirar `web/edicion.js` (replica `coste_semana`) cuando exista la API.
7. `docs/hito1/inventario.md` aún menciona `nucleo` en las secciones 1 a 5: se ha añadido una nota al principio
   (históricas, el paquete es `smart_shopping.domain`).

## 9. Criterios de cierre de la sección 8

No tenemos el texto de su sección 8. Proponemos estos criterios, tomados de los criterios de salida del Hito 1 y
de las peticiones 3.1 a 3.8. **Usted debe contrastarlos con su sección 8.**

| Criterio | Evidencia |
|---|---|
| Dominio en `src/smart_shopping/domain`, importable sin el prototipo (3.1) | `6573793`; `test_el_dominio_se_ejecuta_aislado_sin_comparador_ni_la_raiz` |
| Sin SQLite, Playwright ni FastAPI en el dominio (3.1) | `PROHIBIDOS` en `tests/test_nucleo.py`, 40 passed |
| Comportamiento conservado | `tests/test_nucleo_regresion.py`; suite 1201 passed, 3 deselected |
| Lectores como prototipo y referencia (3.2) | Decisión recogida en este anexo; `tiendas/` sin cambios |
| Promociones públicas separadas de lo personal (3.3, 3.5) | `personal/cupones.py`; 3 guardianes; 48 casos de cupones |
| Normalizadores solo con equivalencia probada (3.4) | `docs/hito1/normalizadores.md`; 61 passed |
| Magnitudes incompatibles con error claro y test (3.6) | `domain/unidades.py`; 77 passed; **pendiente el uso en `cantidad_envase`** |
| Python propuesto, no fijado (3.7) | `docs/hito1/propuesta_python.md` |
| Instalación limpia (3.8) | `docs/hito1/evidencia_instalacion.md`; 228 passed; **limitación `config/`** |
| Matriz de cumplimiento y plan (DEV-08, DEV-10) | Secciones 5 y 8 |

## 10. Decisiones que necesitamos de usted

1. **`cantidad_envase` ante magnitudes incompatibles.** ¿Aprobar que lance `MagnitudIncompatible` o mantener `None`
   y `revisar=True`? **Recomendación: mantener `revisar` en el prototipo** (degradación segura con tests) y exigir
   `convertir()` estricto en el dominio nuevo y en las capas nuevas; reconsiderar cuando haya DTO validados.
2. **Renombrar `cupon*` a `ajuste*` en `Coste` y `Opcion`.** **Recomendación: renombrar** al retirar los tests del
   prototipo, en un commit propio con la regresión como red; no antes.
3. **`config/`: empaquetar o dejar en el prototipo.** **Recomendación: dejarla en el prototipo** y convertir `emparejar`
   y `lista` en funciones que reciben la configuración como datos; si no, el dominio instalable no es verificable
   al completo.
4. **Confirmar la correspondencia DEV-01 (estructura), DEV-02 (lectores) y DEV-09 (alcance del Hito 2).**
   Recomendación: confirmarla o corregirla; no afecta al código.
5. **Python.** Tras instalar 3.11, 3.12 y 3.13 y pasar el script, ¿fijar mínima 3.11 y recomendada la que usted
   elija? **Recomendación:** bajar `requires-python` a `>=3.11` solo si todas pasan; mientras tanto, 3.14.
6. **Separar `Articulo` en producto y observación de precio** en el Hito 2. **Recomendación: sí**, antes del
   adaptador real, para cumplir la trazabilidad.
7. **Credenciales y límite de gasto para el Hito 0** (punto 7 del informe, sin resolver). **Recomendación:** cuentas
   gratuitas y límite explícito por proveedor.
