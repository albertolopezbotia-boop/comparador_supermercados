# Informe para el arquitecto: Hito 1 (núcleo de dominio) y estado del Hito 0

Rama `nucleo-dominio` (desde `fase-1`), 2 de diciembre de 2026. Base: especificación Smart Shopping v0.2 y
`docs/encaje_smart_shopping.md`. Este informe pide validación y cinco o seis decisiones (sección 5).

## 1. Resumen ejecutivo

El núcleo de dominio está extraído a un paquete Python `nucleo/` (11 módulos) sin dependencias de navegador,
SQLite, ficheros locales ni web. El prototipo (`comparador/`) conserva su API pública y reexporta o adapta
el núcleo; los lectores y la web siguen funcionando. Suite completa: **1046 passed, 3 deselected** (en vivo);
en `fase-1` eran 1020 (+26 tests nuevos del núcleo, del script de la PoC y de regresión).

Una revisión independiente del bloque concluyó **Approved, sin Critical ni Important**: cada `nucleo/X.py` se
comparó con `fase-1:comparador/X.py` y solo cambian la E/S, el paso de reglas y los renombres
(`_norm` a `normalizar_texto`/`normalizar_nombre`); no hay estado global; la API pública del prototipo está
intacta (solo desaparece `comparador.formatos.Cantidad`, que nadie usa).

| Criterio de salida | Estado | Evidencia |
|---|---|---|
| Los tests de dominio pasan importando el paquete extraído | Cumplido | Los tests de dominio puro (507 en el inventario) importan `nucleo`; `tests/test_nucleo.py` guarda la independencia. Suite: 1046 passed |
| Se conserva el comportamiento salvo cambios aprobados | Cumplido, sin cambios de comportamiento | `tests/test_nucleo_regresion.py` con `tests/fixtures/nucleo/`; ejecutado también contra el código de `fase-1`, mismos totales: condis 11,72, dia 10,97, lidl 8,28, combinada 11,03 |
| Los lectores y la web del prototipo siguen funcionando | Cumplido | Tests de tiendas, web y proceso sin tocar (195 TIE, 103 WEB, 47 PW, 82 SCR). `pyproject.toml` incluye `nucleo*` |
| Dependencias no extraíbles identificadas y su sustitución | Cumplido en documento | Inventario (`docs/hito1/inventario.md`, sección 2) y sección 4 de este informe |

Nota de entorno: tras la extracción hace falta `pip install -e .` para que `nucleo` se vea fuera de la raíz
del repositorio (ya hecho en el entorno local).

## 2. Lo hecho por bloque

| Bloque | Commit | Contenido |
|---|---|---|
| Inventario | `1c4d03f` | `docs/hito1/inventario.md`: 1020 tests clasificados, módulos con su dependencia y plan |
| DOM-01 unidades y formatos | `e8f5e77` | `nucleo/modelo.py`, `nucleo/formatos.py`; `comparador/` los reexporta. Test: `tests/test_formatos.py` (ajustado) y guardián `tests/test_nucleo.py` |
| DOM-02 matching y reglas | `40630c9` | `nucleo/emparejar.py` con sinónimos y reglas inyectables; `comparador/emparejar.py` conserva el adaptador YAML |
| DOM-04 ofertas, histórico, alertas | `e80edca` | `nucleo/ofertas.py`, `historico.py`, `alertas.py`; el comparador los reexporta |
| DOM-03 envases, costes, cupones | `98458ec` | `nucleo/costes.py`, `nucleo/cupones.py`; config inyectable, `comparador` conserva los cargadores (CSV a texto) |
| DOM-05 cestas, lista, valoración | `d10f6b9` | `nucleo/cestas.py`, `lista.py`, `valorar.py`; recetas, transformaciones y reglas por inyección |
| DOM-06 regresión y cierre | `a3225dc` | `tests/test_nucleo_regresion.py`, fixtures `articulos.json` y `lista.json`; estado final del hito |
| POC-01 lista de referencia | `dc56190` | `scripts/generar_lista_referencia.py`, `docs/poc/lista_referencia.csv`, `docs/poc/README.md`, `tests/test_generar_lista_referencia.py` |

Mecanismo de independencia: `tests/test_nucleo.py` analiza con `ast` los imports de cada módulo de `nucleo/`
y prohíbe `comparador`, `sqlite3`, `playwright`, `pathlib`, `jinja2`, `yaml`, `os`, `subprocess`, `urllib`,
`tomllib`, `webbrowser` y llamadas a `open`. Se permite `csv` porque solo interpreta texto ya leído. Las
dependencias de terceros del núcleo: `rapidfuzz` (matching).

POC-01 (Hito 0): 23 productos de la lista de ejemplo ficticia (`lista.ejemplo.csv`) por 4 tiendas = 92 filas.
Cobertura de referencia: dia 22, condis 20, lidl 8 (solo ofertas), mercadona 23. Limitación: el artículo de
cada fila es el primer candidato del emparejamiento, no necesariamente el que elegiría la cesta por coste.
Se genera sin tocar el histórico ni `salidas/`.

## 3. Discrepancias entre la v0.2 / el documento de encaje y el repositorio

1. **Alcampo sin lector.** El encaje habla de cuatro tiendas leídas y de Alcampo; en `comparador/tiendas/` solo
   hay dia, condis, lidl y mercadona. Dos pruebas (`docs/tiendas/alcampo.md`): la verificación AWS WAF vuelve a
   los pocos minutos, así que no es viable como scraping. Es candidato a ReefAPI.
2. **`historico` y `alertas` ya eran puros.** No importaban nada del proyecto; el histórico SQL está en
   `almacen.py`. Su extracción fue un movimiento, no una refactorización.
3. **`cestas` depende de la valoración de salud y de los cupones**, que el Hito 1 no listaba. Entraron
   `valorar` y `cupones` al núcleo.
4. **Sinónimos.** Se leían por una ruta fija con `lru_cache` (estado global). Ahora son inyectables.
5. **No existen** el escalado de recetas por raciones ni la consolidación de ingredientes; el Hito 1 no puede
   extraer lo que el prototipo no tiene (queda para el Hito 2).
6. **Tests de dominio:** 507 de dominio puro frente a los «≈1020» citados (esa cifra es la suite completa).
7. **Orden DOM-03/DOM-04 invertido**: `costes` importa `ofertas`, así que ofertas fue antes.
8. **`EstadoCupon`** (clase de presentación) quedó en `nucleo/cupones.py`.
9. **Tres normalizadores de texto parecidos:** `emparejar.normalizar`, `costes.normalizar_texto`,
   `cupones.normalizar_nombre` (y `valorar._norm`, privado). Se mantienen separados para no cambiar el
   comportamiento.
10. **`CONTENEDORES`** (unidades de lista) vive en `nucleo.costes` y lo importa `lista`: dato de dominio en
    un módulo de costes.
11. Sin niveles de confianza exacta/equivalente/alternativa ni EAN entre tiendas, ni coste de desplazamiento,
    límite de tiendas o umbral de ahorro en el optimizador (ver inventario, sección 1).

## 4. Dependencias no extraíbles y su sustitución propuesta

| Hoy | Por qué no entra en `nucleo` | Sustitución propuesta |
|---|---|---|
| `almacen.py` (SQLite) | E/S de persistencia | Repositorio PostgreSQL detrás de una interfaz; el núcleo recibe listas ya leídas, como hoy `historico`/`alertas` |
| `tiendas/*` (Playwright, red) | Navegador | `GroceryProvider`; ver decisión 2 |
| `rutas.py`, `ajustes.toml`, `config/*` | Rutas y ficheros locales | Configuración por hogar (BD), pasada al núcleo ya cargada |
| `web/*`, `salida.py` (Jinja, JS) | Presentación | React sobre API REST (FastAPI); `web/edicion.js` replica `coste_semana` y debe desaparecer a favor de la API |
| `proceso.py`, `semanal.py` | Orquestación local, `subprocess`, Windows | Planificador del servidor que invoque casos de uso del núcleo |
| `salud/open_food_facts.py` | Red y SQLite | Adaptador de integraciones con caché propia |

## 5. Bloqueos y decisiones que necesitamos del arquitecto

**No hay bloqueos para seguir.** Lo que queda depende de sus decisiones y de las cuentas de las APIs. Para cada
decisión indicamos nuestra recomendación.

1. **Nombre y ubicación del paquete:** `nucleo` en la raíz frente a `src/smart_shopping/domain`.
   Recomendación: mantener `nucleo` durante el Hito 0 y mover a `src/smart_shopping/domain` al empezar el
   Hito 2 (movimiento mecánico, los tests guardianes lo cubren).
2. **Lectores actuales: ¿adaptador provisional de `GroceryProvider` u oráculo?** Recomendación: solo oráculo
   (junto a `docs/poc/lista_referencia.csv`). Sus fallos de bloqueo y su dependencia de Playwright no encajan
   con un servidor. Si Hito 0 da No-Go, se reconsidera.
3. **Fidelización y cupones manuales (fuera de alcance de la v0.2).** Recomendación: dejarlos en el núcleo
   como módulo aislado (`nucleo/cupones.py`), sin exponerlos en la API del Hito 2 hasta decidir; borrar
   cuesta más que conservarlos y tienen tests.
4. **Unificar los normalizadores de texto** (discrepancia 9). Es un cambio de comportamiento potencial
   (tildes, signos, espacios). Recomendación: aprobarlo, con un único `normalizar_texto` y la regresión
   `tests/test_nucleo_regresion.py` como red de seguridad; si algún total cambia, se revisa caso a caso.
5. **Dónde vive `EstadoCupon`.** Recomendación: sacarlo del núcleo a la capa de presentación/API; en el
   núcleo queda solo la función que decide la vigencia (`motivo_no_vigente`).
6. **Política de versiones de Python.** Hoy `requires-python >= 3.14` (la local). Recomendación: fijar 3.13
   como mínimo para el servidor (más extendida en imágenes y proveedores), salvo que se use algo de 3.14.
   Si no, confirmar 3.14 y fijarlo en el CI y los contenedores.
7. **Credenciales y coste para POC-02** (Superfudis, ReefAPI): ¿quién abre las cuentas y con qué límite de
   gasto? Recomendación: cuentas de prueba/gratuitas, límite explícito por proveedor y claves fuera del
   repositorio.

## 6. Siguientes pasos y riesgos

**Hito 0 (con Alberto).** POC-02 credenciales; POC-03 cobertura en 08830; POC-04 comparar con los lectores,
usando `docs/poc/lista_referencia.csv` como oráculo y los criterios de `docs/poc/README.md` (mismo artículo,
equivalente, tolerancia de precio 0,02 euros o 2 %); POC-05 documentar precio, promociones, EAN, límites y
caché; POC-06 Go/No-Go.

**Hito 2.** API REST (FastAPI), PostgreSQL y React sobre el núcleo; repositorio PostgreSQL y planificador
(sección 4). Se puede iniciar el diseño en paralelo, condicionado a las decisiones 1, 3 y 5.

**Riesgos.**
- APIs de proveedores sin validar: cobertura, frescura de precios y promociones desconocidas hasta POC-03/04.
- Términos de uso y licencias de Superfudis/ReefAPI (redistribución de precios, cuotas, coste por llamada).
- Divergencia de matching: el artículo de la API puede no coincidir con el de los lectores; sin EAN fiable
  entre tiendas la comparación es aproximada (Lidl solo ofertas).
- Privacidad: la lista real de un hogar se enviaría a terceros al consultar APIs; usar consultas por
  producto genérico y no por identidad, y limitar los datos que salen del servidor.
- Referencia envejecida: los precios de `lista_referencia.csv` cambian cada día; sirve para comparar el
  mismo día de la lectura, no como verdad permanente.
