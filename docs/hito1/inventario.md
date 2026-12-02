# Hito 1: inventario previo a la extracción del núcleo de dominio

Rama `nucleo-dominio` (desde `fase-1`). Fecha: 2-dic-2026. Solo documentación; el backlog del hito es DOM-01 (unidades y formatos), DOM-02 (matching y reglas), DOM-03 (envases y costes), DOM-04 (ofertas y promociones), DOM-05 (cestas) y DOM-06 (tests de regresión).

> **Nota (respuesta de arquitectura y Hito 2):** las rutas `nucleo/` y `nucleo.x` de estas secciones son históricas. Las pruebas de dominio de emparejar y lista están ahora en `tests/test_dominio_*.py`; `test_emparejar.py` y `test_lista.py` son del prototipo (marker `prototipo`, ver `docs/hito2/evidencia_instalacion.md`).
>
> **Nota anterior:** las secciones 1 a 5 son históricas y nombran el paquete `nucleo`. Ese paquete ya no existe: el dominio es `smart_shopping.domain` (sección 6) y los cupones manuales están en `smart_shopping.personal` (sección 7). Léase «nucleo» como `smart_shopping.domain`.

## 1. Tests

Datos de `pytest --collect-only -q`: **1020 tests seleccionados + 3 `en_vivo` deseleccionados = 1023**.

Tipos: **D** = unitario de dominio puro (sin BD, red ni navegador; algunos leen CSV/YAML de `config/` o escriben en `tmp_path`); **SQL** = usa `Almacen` (SQLite); **TIE** = lector de tienda contra fixtures y páginas falsas (sin navegador real); **WEB** = plantilla Jinja/JS comprobada sobre el HTML generado, sin navegador; **PW** = abre Chromium real con Playwright (se saltan si no está instalado); **SCR** = orquestación, CLI, tarea semanal, consola, empaquetado y utilidades de fixtures.

| Fichero | Tests | Tipo | Módulo que cubre | Área crítica v0.2 |
|---|---:|---|---|---|
| test_formatos.py | 43 | D | formatos | conversión y normalización de unidades; precio unitario |
| test_emparejar.py | 181 | D (importa `tiendas` solo para datos) | emparejar | normalización de productos; matching y confianza |
| test_valorar.py | 80 | D (lee `penalizaciones.yaml`) | salud/valorar | reglas de valoración (función propia, no en v0.2) |
| test_costes.py | 45 | D (lee `vida_util.csv`) | costes, ofertas | cálculo de envases; coste real por envases; ofertas multiunidad; precio unitario; ahorro |
| test_costes_cupones.py | 15 | D | costes, cupones | coste real con vales; ahorro |
| test_cupones.py | 27 | D (CSV en `tmp_path`) | cupones | condiciones de promoción/vale (fidelización: fuera de alcance v0.2) |
| test_cestas.py | 30 | D (lee `recetas.yaml`, `transformaciones.csv`) | cestas | reglas de cestas u optimizador; ahorro |
| test_cestas_cupones.py | 6 | D | cestas, cupones | optimizador con vales |
| test_alertas.py | 19 | D | alertas | ahorro / bajadas de precio |
| test_habituales.py | 15 | D | alertas | bajadas de habituales |
| test_historico.py | 17 | D | historico | comparación de totales de cesta |
| test_lista.py | 23 | D (CSV en `tmp_path`) | lista | unidades de la lista; consolidación mínima (solo parseo) |
| test_salida.py | 6 | D (escribe CSV) | salida | precio unitario en la salida |
| test_almacen.py | 20 | SQL | almacen | histórico de precios (persistencia) |
| test_off.py | 13 | SQL | salud/open_food_facts | ingredientes (propio) |
| test_tiendas_base.py | 54 | 43 SQL + 11 TIE (1 con módulo `playwright` falso) | tiendas/base | aislamiento de fallos; caché |
| tiendas/test_dia.py | 35 (+1 en_vivo) | TIE | tiendas/dia | normalización de productos (entrada de datos) |
| tiendas/test_condis.py | 58 (+1 en_vivo) | TIE | tiendas/condis | ídem |
| tiendas/test_lidl.py | 50 (+1 en_vivo) | TIE | tiendas/lidl | ídem |
| tiendas/test_mercadona.py | 41 | TIE | tiendas/mercadona | ídem |
| test_web.py | 60 | 58 WEB + 2 PW | web/generar | presentación de precio unitario y ahorro |
| test_web_cupones.py | 7 | WEB | web/generar, movil | presentación |
| test_web_comparativa.py | 19 | 12 WEB + 7 PW | web/vistas.js | comparativa (precio unitario) |
| test_web_portienda.py | 20 | 9 WEB + 11 PW | web/vistas.js | checklist por tienda |
| test_movil.py | 18 | 12 WEB + 6 PW | web/movil | lista móvil |
| test_edicion_js.py | 26 | 5 WEB + 21 PW | web/edicion.js | recálculo de costes en el navegador (réplica de `coste_semana`) |
| test_proceso.py | 48 | 40 SCR + 8 SQL | proceso | orquestación |
| test_proceso_cupones.py | 16 | 14 SCR + 2 SQL | proceso, cupones | orquestación |
| test_semanal.py | 15 | SCR (usa `subprocess` simulado) | semanal | tarea semanal |
| test_consola.py | 4 | SCR | proceso, semanal | codificación de consola |
| test_humo.py | 1 | SCR | rutas | rutas de datos |
| test_empaquetado.py | 2 | SCR | pyproject | empaquetado |
| test_limpiar_fixtures.py | 6 | SCR | tests/fixtures/limpiar | utilidad |
| **Total** | **1020** (+3 en_vivo) | | | |

Totales por tipo (los 1020 seleccionados):

| Tipo | Tests |
|---|---:|
| Dominio puro (D) | 507 |
| Con SQLite (SQL) | 86 |
| Lectores de tienda con fixtures (TIE) | 195 |
| Web: plantilla y JS sin navegador (WEB) | 103 |
| Con Playwright / Chromium real (PW) | 47 |
| Scripts, CLI, empaquetado (SCR) | 82 |
| **Suma** | **1020** |
| `en_vivo` deseleccionados (Dia, Condis, Lidl; redes reales) | 3 |

La clasificación SQL/PW se ha hecho por uso de `Almacen` o de Chromium en el cuerpo del test o de sus fixtures; es fiable al ±1.

### Áreas críticas de la v0.2 y su cobertura

| Área | Cobertura actual |
|---|---|
| Conversión y normalización de unidades | test_formatos (43), `Cantidad` g/ml/ud, test_lista, test_costes (pesos medios) |
| Cálculo de envases | test_costes (`cantidad_envase`, techo de envases) |
| Coste real por envases | test_costes, test_costes_cupones |
| Ofertas multiunidad y condiciones | test_costes (`_multiunidad`), cupones. `ofertas.py` no tiene fichero de test propio (se cubre desde test_costes) |
| Normalización de productos | test_emparejar (`normalizar`, sinónimos) |
| Matching y niveles de confianza | test_emparejar (puntuación y «para revisar»). No existen niveles exacta/equivalente/alternativa ni EAN entre tiendas |
| Precio unitario | test_formatos (`precio_base`), web |
| Ahorro | test_cestas, test_alertas, test_historico |
| Reglas de cestas / optimizador | test_cestas. Sin coste de desplazamiento, límite de tiendas ni umbral de ahorro |

Áreas de la v0.2 que **no existen en el prototipo** (sin tests ni código): escalado de recetas por raciones, consolidación de ingredientes de varias recetas/menú en una lista, menú semanal, recetas de usuario, `ProductMatch` con confianza y tipo, matching por EAN entre proveedores, coste de desplazamiento y umbral de 5 € en el optimizador, hogares y roles, condiciones explícitas de promoción «no asumir que aplican» (hoy las multiunidad se aplican).

## 2. Módulos de `comparador/` y dependencias

Clasificación: **puro** (solo stdlib y módulos puros), **casi puro** (lógica pura, pero lee config de disco o escribe ficheros por ruta) y **no extraíble** (SQLite, navegador, Jinja, procesos, orquestación).

| Módulo | Líneas | Importa (interno) | Dependencias externas / de entorno | Clase |
|---|---:|---|---|---|
| modelo.py | 53 | – | dataclasses | puro |
| formatos.py | 87 | modelo | `re` | puro |
| ofertas.py | 44 | – | `re` | puro |
| historico.py | 113 | – | stdlib | puro |
| alertas.py | 185 | – | stdlib; recibe `informe` por duck typing (no importa `web.generar`) | puro |
| costes.py | 296 | cupones, modelo, ofertas | `csv`, `Path`: `cargar_vida_util(ruta)` | casi puro |
| cupones.py | 227 | – | `csv`, `Path`: `cargar_cupones(ruta)`; `EJEMPLO` = ruta fija al CSV de la raíz y copia a disco | casi puro |
| emparejar.py | 440 | formatos, modelo | `yaml`, `rapidfuzz`; `RUTA_SINONIMOS` fija y 6 funciones con `lru_cache` que releen `config/sinonimos.yaml` | casi puro (la config es global, no inyectable) |
| salud/valorar.py | – | emparejar, modelo | `yaml`, `Path`: `RUTA_DEFECTO` y `cargar_reglas(ruta)` | casi puro |
| cestas.py | 332 | costes, cupones, emparejar, modelo, salud.valorar | `yaml`, `csv`, `Path`: `cargar_recetas`, `cargar_transformaciones` | casi puro |
| lista.py | 137 | costes (`CONTENEDORES`), modelo | `csv`, `Path`: lee la lista, **crea `lista.csv` si falta**, `EJEMPLO` fijo | casi puro (mezcla parseo con E/S) |
| salida.py | 61 | formatos, **web.generar** | `csv`, escribe ficheros | no extraíble (depende de `web`) |
| almacen.py | 293 | modelo | **sqlite3**, `Path` | no extraíble |
| rutas.py | 12 | – | `os.environ`, `Path.mkdir` en `%LOCALAPPDATA%` | no extraíble |
| proceso.py | 640 | casi todo | `tomllib` (lee `ajustes.toml`), `webbrowser`, `argparse`, Almacen, tiendas (Playwright), web, OFF | no extraíble (orquestador) |
| semanal.py | 163 | proceso, web | `subprocess`, `webbrowser`, Windows, logs | no extraíble |
| salud/open_food_facts.py | – | almacen, emparejar, modelo | `urllib`, red, **sqlite3** (vía Almacen) | no extraíble |
| tiendas/base.py | – | almacen, emparejar, modelo | `playwright` (importación diferida), `time`, `random`, `Path`, caché en BD | no extraíble |
| tiendas/{dia,condis,lidl,mercadona}.py | – | tiendas.base | Playwright, red | no extraíble |
| web/generar.py, web/movil.py | – | alertas, cestas, cupones, costes, formatos, historico, lista, modelo, ofertas | **jinja2**, `markupsafe`, `Path`, plantillas y JS | no extraíble |

Observaciones sobre el acoplamiento:
- `emparejar.py` (matching) y `tiendas/base.py` se acoplan por `sinonimos_de_busqueda`: el lector necesita el diccionario de sinónimos. Con config inyectada el lector recibiría la función ya construida.
- `lista.py` importa `costes.CONTENEDORES` (tabla de unidades de lista): es dato de dominio en un módulo de costes.
- `cestas.py` depende de `salud.valorar.Valoracion` (valoración propia, no está en la v0.2). Hay que decidir si `valorar` entra en el núcleo o se inyecta como callable (ya se recibe `valorar_articulo` en parte).
- `alertas.py` es puro, pero lee el `Informe` de la web por atributos; el tipo `Informe` vive en `web/generar.py`.
- Las consultas de histórico (series de precios) están en `almacen.py`; `historico.py` y `alertas.py` solo reciben listas ya leídas, por eso son puros.

## 3. Discrepancias con `docs/encaje_smart_shopping.md`

- **Total de tests.** El análisis cita «≈1020»: coincide con los **1020 seleccionados** (1023 con los 3 `en_vivo`). Esos 1020 incluyen 507 de dominio puro; el oráculo del núcleo es por tanto ≈510 tests, no ≈1020. Los ≈1020 también cubren lectores, web, SQLite y orquestación.
- **Alcampo.** El encaje habla de «4 tiendas ya leídas» y de que «Alcampo bloquea con verificación AWS WAF»: en `comparador/tiendas/` hay `dia`, `condis`, `lidl`, `mercadona`; **no hay `alcampo.py`** (solo `docs/tiendas/alcampo.md` y fixtures de prueba manual). Las 4 tiendas leídas son Dia, Condis, Lidl y Mercadona.
- **`historico.py` y `alertas.py`** se describen junto a `almacen.py` como histórico; en realidad el histórico de precios (SQL) está en `almacen.py` y estos dos módulos son puros y no importan nada del proyecto. Se extraen sin adaptar.
- **Hito 1 lista `cestas, costes, ofertas, emparejar, formatos, alertas, historico` como paquete «sin navegador ni SQLite directo»**: ciertos, pero ninguno es independiente del disco salvo `formatos`, `ofertas`, `historico`, `alertas`, `modelo`. `emparejar`, `costes`, `cupones`, `cestas`, `lista` leen YAML/CSV por ruta (o por ruta global fija en `emparejar`).
- **`cestas` arrastra `salud.valorar`**, que no aparece en la lista del Hito 1.
- **`cupones.py`, `lista.py`** no se mencionan como parte del núcleo, y `cestas`/`costes` dependen de `cupones`.
- **`lista.py` crea `lista.csv`** si falta (efecto en disco): hay que separar parseo de E/S.
- **«Parametrizar tienda principal (hoy implícita)»**: no hay tal parámetro; las combinaciones salen de `construir_cestas` sobre las tiendas presentes.
- Las rutas y nombres citados (`config/sinonimos.yaml`, `penalizaciones.yaml`, `pesos_medios.csv`, `transformaciones.csv`, `recetas.yaml`, `vida_util.csv`, `ajustes.toml`, `docs/ux/`, `web/edicion.js`, `Tienda`, `TiendaFallida`, `TiendaBloqueada`, `elegir_linea`, `construir_cestas`, `_etiquetar`, `_casera`, `_multiunidad`, `parsear_oferta`, `detectar`, `comparar`) existen con ese nombre. `ProductoLista.alternativa_tm7` y `.en_casa` también.

## 4. Propuesta de paquete y orden de extracción

**Paquete.** Un paquete nuevo `nucleo` (hoy `smart_shopping.domain`, en `src/`) en la raíz del repositorio (junto a `comparador/`), añadido a `[tool.setuptools.packages.find] include = ["comparador*", "nucleo*"]`. Regla guardada por un test con `ast`: ningún módulo de `nucleo` importa `comparador`, `sqlite3`, `playwright`, `jinja2`, `pathlib`, `os`, `subprocess`, `urllib` ni abre ficheros. Dependencias de terceros permitidas: `rapidfuzz` (matching). `pyyaml` queda fuera del núcleo.

**Configuración como datos.** Cada función de dominio recibe sus tablas por parámetro (dicts o dataclasses: `ReglasVida`, `Sinonimos`, `Recetas`…). Los módulos actuales pasan a tener dos mitades: lógica en `nucleo` y cargador (YAML/CSV/TOML a datos) en un adaptador.

**Adaptadores.** La lectura de ficheros se queda en `comparador/` (en los módulos existentes, o en `comparador/config_disco.py` cuando haya que agruparla). Para no romper el prototipo, el cargador instancia la configuración al arrancar y la pasa al núcleo; las funciones de `emparejar` con config global pasan a recibirla (con un valor por defecto cargado perezosamente en el adaptador mientras dure la transición).

**Compatibilidad.** Los módulos antiguos de `comparador/` quedan como reexportaciones finas (`from nucleo.x import *` con `__all__` explícito) para no tocar los imports del prototipo ni de los tests; los tests de dominio se migran gradualmente a importar desde `nucleo`.

**Orden de extracción** (de menos a más acoplado; cada paso con su commit y la suite completa en verde):

1. **DOM-01** `modelo` (`Cantidad`, `ProductoLista`, `Articulo`, `Ficha`) y `formatos`. Puros, sin configuración. Es la base de todo lo demás.
2. **DOM-04** `ofertas` (puro, 44 líneas) y `historico`, `alertas` (puros; solo mover).
3. **DOM-02** `emparejar`: separar la lectura de `sinonimos.yaml` (hoy `RUTA_SINONIMOS` + `lru_cache`) en un objeto de configuración que se pasa al matching. Es el paso con más cambios internos; el oráculo son sus 181 tests. Incluye decidir dónde viven `sinonimos_de_busqueda` (usado por `tiendas/base`) y `categoria_excluida` (usado por `valorar`).
4. **DOM-03** `cupones` (separar parseo de texto/filas del cargador) y `costes` (`cargar_vida_util` a adaptador; `CONTENEDORES` pasa al núcleo y `lista` lo importa de allí).
5. **DOM-05** `cestas` (recetas y transformaciones como datos) y la valoración mínima que necesita (`Valoracion`; decidir si `salud.valorar` entra o se inyecta como callable).
6. **DOM-06** tests de regresión: mover o duplicar los 507 tests de dominio apuntando a `nucleo`, con la config cargada por un fixture común; mantener el test guardián de imports.

**Se queda fuera del dominio (`smart_shopping.domain`):** `almacen`, `rutas`, `proceso`, `semanal`, `salida`, `tiendas/*`, `salud/open_food_facts`, `web/*` y la lectura de `lista.csv`/`ajustes.toml`.

## 5. Estado final del Hito 1

### Qué hay en `smart_shopping.domain` (antes `nucleo/`)

| Módulo | Contenido | Backlog |
|---|---|---|
| modelo, formatos | `Cantidad`, `ProductoLista`, `Articulo`, `Ficha`; interpretación de formatos y precio unitario | DOM-01 |
| emparejar | matching; recibe `ReglasEmparejamiento` (construidas con `construir_reglas(dict)`) | DOM-02 |
| costes, cupones | coste real por envases, ofertas aplicadas, vales; `reglas_vida_desde_filas`, `cupones_desde_texto` | DOM-03 |
| ofertas, historico, alertas | parseo de ofertas, comparación histórica, bajadas de precio | DOM-04 |
| cestas, lista, valorar | cestas y alternativas (reciben recetas, transformaciones y reglas como datos), parseo de filas de la lista (`productos_desde_filas`, `pesos_desde_filas`), valoración por ingredientes (`construir_reglas_valoracion`) | DOM-05 |

Todos los módulos pasan el guardián de `tests/test_nucleo.py` (el nombre del fichero de pruebas se conserva) (ver abajo).

### Qué queda en adaptadores y por qué

| Adaptador (`comparador/`) | Se queda | Motivo |
|---|---|---|
| emparejar | `cargar_reglas_emparejamiento`, `reglas()` con `lru_cache`, `RUTA_SINONIMOS` | lee `sinonimos.yaml` |
| costes | `cargar_vida_util` | lee `vida_util.csv` |
| cupones | `cargar_cupones`, `crear_si_falta`, `EJEMPLO` | lee/crea `cupones.csv` |
| cestas | `cargar_recetas`, `cargar_transformaciones`, `opciones_alternativas` (inyecta las reglas de emparejamiento) | lee `recetas.yaml` y `transformaciones.csv` |
| lista | `leer_lista`, `cargar_pesos`, `crear_lista_si_falta` | lee y crea ficheros |
| salud/valorar | `cargar_reglas`, `es_fresco` con reglas por defecto | lee `penalizaciones.yaml` |
| modelo, formatos, ofertas, historico, alertas | reexportación pura | compatibilidad de imports |
| almacen, rutas, proceso, semanal, salida, tiendas/*, salud/open_food_facts, web/* | no se tocan | SQLite, `%LOCALAPPDATA%`, orquestación, Playwright, red, Jinja |

### Criterios de salida del Hito 1 (§6 del encaje) y cómo se cumplen

- **Paquete Python sin navegador ni SQLite directo:** `nucleo/` solo importa stdlib y `rapidfuzz`. `tests/test_nucleo.py` recorre con `ast` cada `nucleo/*.py` y prohíbe `comparador`, sqlite3, playwright, pathlib, jinja2, os, yaml, tomllib, subprocess, urllib y llamadas a `open`. `csv` se permite porque solo interpreta texto ya leído.
- **Los tests de dominio pasan importando el paquete extraído:** `test_nucleo.py` ejercita `nucleo` con configuración como datos (sin YAML ni disco) y `test_nucleo_regresion.py` construye cestas de extremo a extremo solo con `nucleo`. Los tests antiguos (≈507 de dominio) siguen pasando a través de los adaptadores sin cambiar aserciones, y `test_formatos.py` importa ya de `nucleo`.
- **Sin cambio de comportamiento:** suite completa en verde en cada commit (1020 de `fase-1` más los nuevos); los totales de la regresión coinciden con los del prototipo (`comparador.*` con config de disco) sobre las mismas fixtures.
- **Los lectores y la web siguen funcionando:** no se han tocado; consumen los adaptadores con la misma API (incluidos los 47 tests con Chromium real).

### Ruido y deuda que quedan

- `CONTENEDORES` (envases de la lista) vive en `nucleo.costes` y lo importa `nucleo.lista`: sería mejor un módulo de unidades.
- Hay tres normalizadores de texto parecidos con comportamiento distinto: `emparejar.normalizar`, `costes.normalizar_texto`, `cupones.normalizar_nombre` (y `valorar._norm`, `lista._clave`). No se unifican para no cambiar comportamiento.
- `EstadoCupon` (presentación de resultados) está en `nucleo.cupones`.
- `nucleo.cestas` depende de `nucleo.valorar` (valoración por ingredientes, función propia fuera de la v0.2).
- Los adaptadores reexportan con `import *`; conviene sustituirlo por listas explícitas cuando se migren los imports del prototipo a `nucleo`.
- El prototipo instalado en modo editable no expone `nucleo` fuera de la raíz del repositorio (los tests y `python -m comparador` desde la raíz funcionan); tras añadir `nucleo*` a `pyproject.toml` hay que reinstalar con `pip install -e .`.
- No existen aún en el núcleo escalado de recetas, consolidación de ingredientes, `ProductMatch` con confianza ni coste de desplazamiento (ver sección 1).

## 6. Decisión de estructura y nombre del paquete (respuesta de arquitectura, decisión pendiente nº1)

- El dominio vive ahora en `src/smart_shopping/domain/` (paquetes `smart_shopping` y `smart_shopping.domain`), con layout `src`. `pyproject.toml` usa `packages.find` con `where = [".", "src"]` e `include = ["comparador*", "smart_shopping*"]`: el prototipo `comparador` sigue instalándose desde la raíz y el dominio desde `src`.
- El paquete `nucleo` se **elimina** (sin alias): se han actualizado todos los imports del prototipo y de los tests a `smart_shopping.domain`. Tras el cambio hay que ejecutar `pip install -e .`.
- Los adaptadores de `comparador/` siguen reexportando el dominio para no tocar el resto del prototipo.

## 7. Aislamiento de los cupones personales (decisiones 3.3 y 3.5 de arquitectura)

- Los cupones manuales y `EstadoCupon` salen del dominio a `src/smart_shopping/personal/cupones.py` (paquete `smart_shopping.personal`, junto al dominio y no en `comparador/`: así queda aislado técnicamente, es importable sin el prototipo y un test puede vigilar la dirección de la dependencia). El adaptador de disco `comparador/cupones.py` sigue leyendo y creando `cupones.csv`.
- Las promociones públicas (`ofertas.py`: descuento directo, multiunidad, condiciones) se quedan en `domain`.
- Puntos de extensión del dominio, sin importar la capa personal: `AjusteCoste` y `ResultadoAjuste` en `domain/costes.py` (`coste_semana(..., ajuste=...)`) y `DescuentoCesta` en `domain/cestas.py` (`construir_cestas(vales=...)`, estructural). `personal.cupones.AjusteCupon` implementa el primero y `personal.cupones.coste_semana(..., cupon=...)` compone ambos; `comparador.costes` reexporta esta versión, por lo que el prototipo no cambia.
- Deuda: `Coste` conserva los campos `cupon`, `descuento_cupon`, `cupon_motivo`, `cupon_mas_hoy` (datos del ajuste externo) y `Opcion.cupon` es opaco; renombrarlos a «ajuste» queda para cuando se retiren los tests del prototipo.
