# Comparador de supermercados (fase 1): plan de implementación

> **Para los agentes:** SUB-SKILL OBLIGATORIA: usar superpowers:subagent-driven-development para ejecutar este plan tarea a tarea. Los pasos usan casillas (`- [ ]`) para el seguimiento. Cada tarea indica el agente que la hace (§ Agentes en `docs/diseno.md` §8).

**Objetivo:** un comando lee `lista.csv`, consulta Dia, Lidl y Condis (CP 08830) y genera una página web con las opciones de cada producto ordenadas por precio y valoración saludable, las cestas por tienda y combinadas, y la lista de la compra por tienda.

**Arquitectura:** paquete Python `comparador`. Cada tienda tiene funciones puras de extracción, probadas con fixtures, más una capa fina de navegador con Playwright. El dominio (lista, formatos, costes, valoración, emparejamiento, cestas) son funciones puras con dataclasses. SQLite hace de caché e histórico. La página es un HTML estático generado con Jinja2.

**Tecnologías:** Python 3.14, Playwright (Chromium, ventana visible), SQLite (`sqlite3`), Jinja2, rapidfuzz, PyYAML, pytest.

**Especificación:** `docs/diseno.md` (aprobado el 01/12/2026). Este plan argumenta desde él: leer los dos.

## Restricciones globales

- Idioma: español en identificadores de dominio, mensajes, interfaz y documentos.
- Nunca guardar contraseñas, tokens ni cookies en el repositorio. El perfil del navegador, la BD y la caché van en `%LOCALAPPDATA%\comparador_super\`.
- CP: `08830`. Tiendas de la fase 1: `dia`, `lidl`, `condis`.
- Pausa aleatoria entre peticiones a la misma tienda: 1,5–3,0 s. Caché: precios 12 h, ingredientes 30 días.
- Navegador visible (`headless=False`). Nunca intentar resolver ni saltar verificaciones anti-robot: si aparece una, se espera a Alberto (hasta 120 s) y, si no se resuelve, la tienda se marca como fallida.
- Si una tienda falla, se sigue con las demás y el aviso aparece en la página.
- Todo precio se guarda con su fecha (ISO 8601).
- No hay Nutri-Score: la valoración es solo por ingredientes (`config/penalizaciones.yaml`).
- Los precios de socio (Lidl Plus, Club Dia) se guardan pero no se aplican.
- Lista completa en menos de 10 minutos con la caché de ingredientes llena.
- Los commits terminan con: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Nada se sube a GitHub sin confirmación de Alberto.
- **Modelos (regla de Alberto, 01/12/2026):** nunca Opus, ni en la sesión principal ni en los subagentes. Se usa Sonnet, o Haiku para tareas sencillas, también en las revisiones finales. Los agentes de `.claude/agents/` llevan `model: sonnet`. Si una tarea parece pedir más capacidad, se parte en piezas más pequeñas.

## Reglas de trabajo para ahorrar tokens (aprobadas por Alberto el 02/12/2026)
1. Haiku para tareas sencillas (renombrar, formatear, documentación, tareas mecánicas, búsquedas). Sonnet para el resto. Nunca Opus.
2. Una sola ronda de revisión por bloque, y solo de lo que cambió. La revisión del código entero se hace solo al cerrar una fase.
3. Las pruebas reales se hacen con los 20 productos de prueba. La lista completa se usa solo al cerrar cada fase.
4. Durante el desarrollo se ejecutan solo los tests afectados. La suite completa se ejecuta antes del commit final de cada bloque.
5. Menos subagentes en paralelo y respuestas más cortas.
6. El orquestador no puede cambiar su propio modelo. Si la sesión no usa Sonnet, se avisa a Alberto una vez.

## Foco de revisión

1. **Tienda bloqueada o verificación sin resolver:** la ejecución termina, la página se genera con las otras tiendas y la cabecera dice qué tienda falló y por qué (Tarea 5, `test_tienda_que_falla_no_para_las_demas`).
2. **Producto que no aparece en ninguna tienda o se empareja mal:** sale como «no encontrado» o «revisar». Las cestas no inventan su coste y lo listan como «falta» (Tareas 12 y 14, `test_producto_sin_candidatos`, `test_cesta_lista_faltantes`).
3. **Formatos raros** («pack ahorro», «unidad», «aprox. 1 kg», «6 x 125 g»): no rompen nada. Si no se entienden, cuentan como 1 envase y el artículo se marca «revisar» (Tarea 3, `test_formato_ininterpretable`).
4. **Precios y cantidades con formato europeo o ambiguos** («1,95 €», «~1,5 kg», «6-7», «½ pieza»): se interpretan bien. Con rangos se usa el máximo (Tareas 2 y 3).
5. **Datos viejos:** si una tienda falla, sus precios en caché de más de 12 h no se presentan como actuales. Se muestran solo con la fecha y la marca «precio antiguo» (Tarea 4, `test_precio_caducado_marcado`).

---

## Tipos compartidos (definidos en la Tarea 2, `comparador/modelo.py`)

```python
Unidad = Literal["g", "ml", "ud"]

@dataclass(frozen=True)
class Cantidad: valor: float; unidad: Unidad

@dataclass(frozen=True)
class ProductoLista:
    id: int; producto: str; cantidad: Cantidad; seccion: str
    alternativa_tm7: str | None; comprar: bool; notas: str

@dataclass(frozen=True)
class Articulo:
    tienda: str; id_tienda: str; nombre: str; marca: str | None; formato: str
    contenido: Cantidad | None      # None si al peso o no interpretable
    al_peso: bool; precio: float    # precio del envase, o €/kg si al_peso
    precio_unidad_base: float | None  # €/kg, €/l o €/ud
    en_oferta: bool; texto_oferta: str | None; precio_socio: float | None
    disponible: bool; url: str; categoria: str | None; ean: str | None
    fecha: str                      # ISO 8601

@dataclass(frozen=True)
class Ficha: ingredientes: str | None; ean: str | None; fuente: str
```

---

### Task 1: Esqueleto del proyecto, repositorio y agentes — *orquestador*

**Ficheros:**
- Crear: `pyproject.toml`, `.gitignore`, `README.md`, `comparador/__init__.py`, `tests/__init__.py`, `tests/test_humo.py`
- Crear: `.claude/agents/investigador-tiendas.md`, `backend.md`, `frontend.md`, `ux.md`, `verificador-precios.md`
- Crear: `config/ajustes.toml`

**Interfaces:** produce `comparador.__version__ = "0.1.0"` y `comparador.rutas.dir_datos() -> Path` (`%LOCALAPPDATA%\comparador_super`, creado si no existe).

- [ ] **Paso 1:** `git init` en la carpeta del proyecto. `.gitignore`: `__pycache__/`, `.venv/`, `salidas/`, `*.sqlite`, `.pytest_cache/`, `tests/fixtures/**/*.har`.
- [ ] **Paso 2:** `pyproject.toml` con `requires-python = ">=3.14"` y dependencias `playwright`, `jinja2`, `rapidfuzz`, `pyyaml`; en desarrollo, `pytest`. Marcador de pytest `en_vivo` excluido por defecto (`addopts = "-m 'not en_vivo'"`).
- [ ] **Paso 3:** Crear el entorno: `py -3.14 -m venv .venv`, `.venv\Scripts\pip install -e .[dev]` y `.venv\Scripts\playwright install chromium`.
- [ ] **Paso 4:** Escribir `tests/test_humo.py::test_dir_datos_fuera_de_onedrive`: `dir_datos()` existe y su ruta no contiene «OneDrive». Ejecutarlo y ver que FALLA.
- [ ] **Paso 5:** Implementar `comparador/rutas.py`. Ejecutar `pytest`: PASA.
- [ ] **Paso 6:** `config/ajustes.toml`: `cp = "08830"`, `tiendas = ["dia","lidl","condis"]`, `pausa_min = 1.5`, `pausa_max = 3.0`, `cache_precios_horas = 12`, `cache_salud_dias = 30`, `espera_verificacion_s = 120`.
- [ ] **Paso 7:** Definiciones de los agentes en `.claude/agents/`, con frontmatter `name`, `description` y `tools`, y en el cuerpo su papel según `docs/diseno.md` §8:
  - `investigador-tiendas`: solo lectura en las webs; guarda fixtures en `tests/fixtures/<tienda>/` y documenta en `docs/tiendas/<tienda>.md`; rechaza las cookies no esenciales; nunca resuelve verificaciones.
  - `backend` y `frontend`: el implementador de Superpowers (TDD estricto) con su ámbito de ficheros.
  - `ux`: produce bocetos HTML estáticos en `docs/ux/` y no toca `comparador/`.
  - `verificador-precios`: contrasta una muestra de la salida con la web de cada tienda (solo lectura) y escribe un informe en `docs/`.
- [ ] **Paso 8:** Commit «chore: esqueleto del proyecto y agentes».

### Task 2: Modelo y lista de la compra — *backend*

**Ficheros:** crear `comparador/modelo.py`, `comparador/lista.py`, `config/pesos_medios.csv`, `lista.csv`; test `tests/test_lista.py`.

**Interfaces:**
- Produce: los tipos de § Tipos compartidos.
- Produce: `leer_lista(ruta: Path, pesos: dict[str, float]) -> list[ProductoLista]`, `cargar_pesos(ruta: Path) -> dict[str, float]` y `interpretar_cantidad(texto_cantidad: str, unidad: str, producto: str, pesos) -> Cantidad`.

- [ ] **Paso 1:** Tests:
  - `test_kg_a_gramos`: `("1,5","kg")` → `Cantidad(1500,"g")`.
  - `test_rango_usa_maximo`: `("6-7","ud","cebolla")` → `Cantidad(7*180,"g")`, con cebolla = 180 en los pesos.
  - `test_fraccion`: `("½","pieza","lombarda")` → `0.5 * peso("lombarda")` g.
  - `test_aproximado`: `("~770","g")` → 770 g.
  - `test_unidades_sin_peso_quedan_en_ud`: `("22","ud","huevos")` → `Cantidad(22,"ud")`, porque los huevos se venden por unidades.
  - `test_envases_quedan_en_ud`: `("2","bote","garbanzos cocidos")` → `Cantidad(2,"ud")`.
  - `test_basicos_no_se_compran`: una fila con `comprar=no` llega con `comprar=False`.
- [ ] **Paso 2:** Ejecutar `pytest tests/test_lista.py`: FALLA.
- [ ] **Paso 3:** Implementar. Regla: las unidades de peso o volumen pasan a g o ml. Las unidades de pieza (`ud`, `pieza`, `cabeza`, `manojo`) pasan a g si el producto está en `pesos_medios.csv`, y si no se quedan en `ud`. Los envases (`bandeja`, `bolsa`, `bote`, `brik`, `tarrina`, `paquete`, `lata`, `botellín`) se quedan en `ud`. `loncha` → g, con el peso de la loncha en la tabla. `cucharada` → 15 g.
- [ ] **Paso 4:** `pesos_medios.csv` (`producto,gramos`): valores de `docs/diseno.md` §6.1 más brócoli 500, lombarda 1000, ajo (cabeza) 50, pimiento verde 150, naranja 200, rabanitos (manojo) 200, loncha de jamón 15. Convertir `docs/lista_semanal_2026-12-01.md` (solo en local) a `lista.csv` con todas las filas; los básicos van con `comprar=no`.
- [ ] **Paso 5:** Test `test_lista_real_se_lee_entera`: `leer_lista("lista.csv")` devuelve 78 productos sin excepción y 7 con `comprar=False`. Ejecutar todo: PASA.
- [ ] **Paso 6:** Commit.

### Task 3: Interpretar formatos y precios — *backend*

**Ficheros:** crear `comparador/formatos.py`; test `tests/test_formatos.py`.

**Interfaces:** produce `interpretar_formato(texto: str) -> tuple[Cantidad | None, bool]` (contenido, al_peso) y `interpretar_precio(texto: str) -> float`.

- [ ] **Paso 1:** Tests con estos casos exactos (entrada → salida):
  - `"Tomate pera bandeja 500 g"` → `(Cantidad(500,"g"), False)`.
  - `"3 x 390 g"` → `(Cantidad(1170,"g"), False)`.
  - `"1 L"` → `(Cantidad(1000,"ml"), False)`.
  - `"brik 500 ml"` → `(Cantidad(500,"ml"), False)`.
  - `"Huevos L 12 Unidades"` → `(Cantidad(12,"ud"), False)`.
  - `"Tomate ensalada granel"` → `(None, True)`.
  - `"Pechuga De Pollo Fileteada 400 G Aprox."` → `(Cantidad(400,"g"), False)`.
  - `"1,5 kg"` → `(Cantidad(1500,"g"), False)`.
  - `test_formato_ininterpretable`: `"pack ahorro"` → `(None, False)`.
  - Precios: `"1,95 €"` → 1.95; `"2.29€"` → 2.29; `"1.234,50 €"` → 1234.5.
- [ ] **Paso 2:** Ejecutar: FALLA. **Paso 3:** Implementar con expresiones regulares. «granel», «al peso» y «a granel» → `al_peso`. **Paso 4:** PASA. **Paso 5:** Commit.

### Task 4: Almacén SQLite y caché — *backend*

**Ficheros:** crear `comparador/almacen.py`; test `tests/test_almacen.py`.

**Interfaces:** produce `class Almacen(ruta: Path)` con:
- `guardar_busqueda(tienda: str, termino: str, articulos: list[Articulo]) -> None`, que guarda los artículos y los precios con fecha.
- `busqueda_reciente(tienda: str, termino: str, max_horas: float) -> list[Articulo] | None`.
- `ultima_busqueda(tienda: str, termino: str) -> tuple[list[Articulo], str] | None`, que devuelve la última aunque sea antigua, junto con su fecha.
- `guardar_ficha(tienda: str, id_tienda: str, ficha: Ficha, nombre: str, formato: str) -> None`.
- `ficha_reciente(tienda: str, id_tienda: str, max_dias: float, nombre: str, formato: str) -> Ficha | None`: None si caducó o si cambió el nombre o el formato.
- `guardar_off(clave: str, ingredientes: str | None) -> None` y `off_reciente(clave: str, max_dias: float) -> tuple[bool, str | None]`.

Esquema: las tablas de `docs/diseno.md` §6.8. Las fechas se pasan como parámetro `ahora: datetime` opcional para poder probarlas.

- [ ] **Paso 1:** Tests:
  - `test_busqueda_reciente_dentro_de_12h`.
  - `test_busqueda_caducada_devuelve_none`.
  - `test_precio_caducado_marcado`: `ultima_busqueda` devuelve la fecha antigua.
  - `test_ficha_invalida_si_cambia_formato`.
  - `test_historico_conserva_precios`: dos búsquedas en días distintos dejan dos filas en `precios`.
- [ ] **Pasos 2–4:** FALLA → implementar → PASA. **Paso 5:** Commit.

### Task 5: Base de tiendas, navegador y aislamiento de fallos — *backend*

**Ficheros:** crear `comparador/tiendas/__init__.py`, `comparador/tiendas/base.py`; test `tests/test_tiendas_base.py`.

**Interfaces:**
- Produce `class Tienda(Protocol)`: `nombre: str`, `preparar(pagina) -> None` (abrir la web, rechazar cookies, fijar el CP), `buscar(termino: str) -> list[Articulo]` y `ficha(articulo: Articulo) -> Ficha`.
- Produce `class Pausador(min_s: float, max_s: float, dormir=time.sleep)` con `esperar() -> None`.
- Produce `class VerificacionPendiente(Exception)` y `class TiendaFallida(Exception)`.
- Produce `abrir_navegador(dir_perfil: Path) -> ContextManager[BrowserContext]`, persistente y con `headless=False`.
- Produce `consultar(tiendas: list[Tienda], terminos: list[str], almacen: Almacen, refrescar: bool) -> Consulta`, donde `Consulta` es una dataclass con `articulos: dict[tuple[str, str], list[Articulo]]`, `fallidas: dict[str, str]` (tienda → motivo) y `antiguos: set[tuple[str, str]]`.

- [ ] **Paso 1:** Tests con tiendas falsas en memoria:
  - `test_tienda_que_falla_no_para_las_demas`: una tienda lanza `TiendaFallida` en `preparar`. Las otras devuelven resultados y `fallidas` tiene su motivo.
  - `test_fallo_en_un_termino_no_descarta_la_tienda`: un error en un término se apunta como aviso de ese término.
  - `test_usa_cache_reciente`: no llama a `buscar` si hay caché de menos de 12 h, y `refrescar=True` la ignora.
  - `test_tienda_fallida_usa_ultimo_precio_marcado_antiguo`.
  - `test_pausador_respeta_rango`, con un `dormir` falso.
- [ ] **Pasos 2–4:** FALLA → implementar (alternando tiendas por término) → PASA. **Paso 5:** Commit.

### Task 6: Investigación de Dia — *investigador-tiendas*

**Ficheros:** crear `docs/tiendas/dia.md` y `tests/fixtures/dia/busqueda_tomate.html`, `busqueda_clara.html`, `busqueda_sin_resultados.html`, `ficha_hummus.html` y `ficha_tomate_frito.html`.

- [ ] **Paso 1:** En el navegador, buscar en dia.es: «tomate», «clara de huevo», «xyzqwe», «hummus» y «tomate frito». Rechazar las cookies no esenciales. Guardar el HTML de cada página. Sin cuentas.
- [ ] **Paso 2:** Documentar en `dia.md`: dónde están los artículos (verificar `vike_pageContext` → `INITIAL_STATE.header.searchData.search_items`), qué campos hay y cómo se mapean a `Articulo`, dónde están los ingredientes y el EAN en la ficha, si hace falta CP y cómo se fija, si buscar desde la página con `fetch` a `/api/v1/search-back/...` funciona (enfoque C) o hay que cargar la página (B), y qué señal indica una verificación anti-robot.
- [ ] **Paso 3:** Commit.

### Task 7: Tienda Dia — *backend*

**Ficheros:** crear `comparador/tiendas/dia.py`; test `tests/tiendas/test_dia.py`.

**Interfaces:** consume `docs/tiendas/dia.md` y las fixtures. Produce las funciones puras `extraer_articulos(html: str, fecha: str) -> list[Articulo]` y `extraer_ficha(html: str) -> Ficha`, y `class Dia(Tienda)`.

- [ ] **Paso 1:** Tests sobre las fixtures:
  - En «tomate» hay un artículo con `nombre == "Tomate pera bandeja 500 g"`, `precio == 1.5` y `contenido == Cantidad(500,"g")` (o el que haya en la fixture guardada).
  - `precio_socio` se rellena cuando `is_club_price`.
  - La búsqueda sin resultados devuelve `[]`.
  - `extraer_ficha(hummus)` devuelve ingredientes no vacíos.
  - Un HTML de verificación lanza `VerificacionPendiente`.
- [ ] **Pasos 2–4:** FALLA → implementar → PASA.
- [ ] **Paso 5:** Test `en_vivo` `test_dia_en_vivo_tomate` (se ejecuta con `pytest -m en_vivo`): devuelve más de 0 artículos con precio > 0.
- [ ] **Paso 6:** Commit.

### Task 8: Investigación de Lidl — *investigador-tiendas*

Como la Tarea 6, con `lidl` y `https://www.lidl.es/q/search?q=…` (fixtures en `tests/fixtures/lidl/`, documento `docs/tiendas/lidl.md`). Además, el investigador documenta:
- si la búsqueda muestra todo el surtido de alimentación o solo una parte, comparando 10 productos de la lista;
- si el precio depende de la tienda o zona y cómo fijar 08830;
- si la ficha trae ingredientes;
- cómo distinguir el precio normal del de Lidl Plus.

### Task 9: Tienda Lidl — *backend*

Como la Tarea 7, con `comparador/tiendas/lidl.py`, `tests/tiendas/test_lidl.py` y `class Lidl(Tienda)`, siguiendo `docs/tiendas/lidl.md`: API JSON `items[].gridbox.data` (enfoque C) con respaldo `data-grid-data`. `ficha` devuelve `Ficha(ingredientes=None, ean=<gtin13>)`. La búsqueda nunca devuelve 0 resultados (es semántica): no filtres aquí, lo hace el emparejamiento. Lidl es **solo ofertas de la semana** (decisión de Alberto, `docs/diseno.md` §6.5): la clase expone `solo_ofertas = True` para que las cestas la excluyan. Test clave: en «tomate», `"Tomate ensalada granel"` sale con `al_peso=True`, `precio == 2.39` (precio sin Lidl Plus) y `precio_socio == 2.29` (o los valores de la fixture guardada).

### Task 10: Investigación de Condis — *investigador-tiendas*

Como la Tarea 6, con `https://compraonline.condis.es` (fixtures en `tests/fixtures/condis/`, documento `docs/tiendas/condis.md`). El investigador documenta además el CP o la tienda de recogida (08830), la ficha (ingredientes y EAN) y el formato de las promociones.

### Task 11: Tienda Condis — *backend*

Como la Tarea 7, con `comparador/tiendas/condis.py`, `tests/tiendas/test_condis.py` y `class Condis(Tienda)`. Test clave: `texto_oferta` recoge «Segunda Unidad 50%», y en una oferta «Antes X €», `en_oferta=True` con el precio rebajado.

### Task 12: Emparejamiento — *backend*

**Ficheros:** crear `comparador/emparejar.py` y `config/sinonimos.yaml`; test `tests/test_emparejar.py`.

**Interfaces:** produce `puntuar(producto: ProductoLista, articulo: Articulo) -> float` (0–100) y `candidatos(producto, articulos: list[Articulo], umbral: float = 60.0, maximo: int = 5) -> list[tuple[Articulo, float, bool]]`, donde el `bool` indica «revisar» (puntuación < 75).

- [ ] **Paso 1:** Tests:
  - «Tomate cherry» prefiere «Tomate cherry 500g» a «Salsa de tomate receta artesana».
  - «Garbanzos cocidos» descarta «Garbanzos secos».
  - «Yogur natural» admite marca blanca y Danone por igual.
  - «Parmesano» empareja con «Grana Padano rallado» gracias a `sinonimos.yaml`.
  - `test_producto_sin_candidatos`: ningún candidato por encima del umbral → `[]`.
- [ ] **Pasos 2–4:** FALLA → implementar con `rapidfuzz.fuzz.token_set_ratio`, tras normalizar acentos y minúsculas, con una penalización si el artículo tiene palabras excluyentes (`secos`, `salsa`, `frito`…) que el producto no tiene, y un ajuste por categoría → PASA. **Paso 5:** Commit.

### Task 13: Valoración saludable y Open Food Facts — *backend*

**Ficheros:** crear `comparador/salud/valorar.py`, `comparador/salud/open_food_facts.py` y `config/penalizaciones.yaml`; tests `tests/test_valorar.py` y `tests/test_off.py`.

**Interfaces:**
- Produce `@dataclass Valoracion(puntuacion: float | None, nivel: Literal["verde","ambar","rojo","sin_datos"], motivos: list[str])`.
- Produce `cargar_reglas(ruta: Path) -> Reglas` y `valorar(ingredientes: str | None, fresco: bool, reglas: Reglas) -> Valoracion`.
- Produce `es_fresco(articulo: Articulo, producto: ProductoLista) -> bool` (por la sección «Verdura y fruta» o «Carne, pescado y huevos» y por un artículo sin ingredientes elaborados).
- Produce `buscar_ingredientes_off(ean: str | None, nombre: str, almacen: Almacen, http=urllib) -> str | None`: primero por EAN y luego por nombre, con caché de 30 días. Un 503 o un error de red devuelven `None` sin excepción.

`penalizaciones.yaml` según `docs/diseno.md` §6.3: fuertes −4 (azúcares añadidos, aceites refinados, edulcorantes, grasas hidrogenadas), medias −2 (harina refinada, conservantes y colorantes, potenciadores, aromas), leves −1 (espesantes y emulsionantes, más de 5 ingredientes). Cada categoría tiene su lista de palabras y códigos E. Niveles: ≥ 8 verde, 5–7,9 ámbar, < 5 rojo. Mínimo 0.

- [ ] **Paso 1:** Tests:
  - `"Garbanzos, agua, sal"` → 10, verde, sin motivos.
  - `"Garbanzos, aceite de girasol, azúcar, sal"` → 2, rojo, con motivos `["azúcar añadido", "aceite refinado (girasol)"]`.
  - `"aceite de oliva virgen extra"` no penaliza.
  - `"leche, fermentos lácticos"` → 10.
  - Fresco → 10.
  - `None` y no fresco → `sin_datos`.
  - «jarabe de glucosa-fructosa» cuenta como azúcar.
  - «E-202» cuenta como conservante.
  - OFF: un 503 simulado → `None`; la segunda llamada usa la caché.
- [ ] **Pasos 2–4:** FALLA → implementar → PASA. **Paso 5:** Commit.

### Task 14: Costes, ofertas, alternativas y cestas — *backend*

**Ficheros:** crear `comparador/costes.py`, `comparador/cestas.py`, `config/vida_util.csv`, `config/transformaciones.csv` y `config/recetas.yaml`; tests `tests/test_costes.py` y `tests/test_cestas.py`.

**Interfaces:**
- Produce `@dataclass Coste(envases: int, importe: float, sobra: Cantidad | None, oferta_aplicada: str | None, aviso: str | None, revisar: bool)`.
- Produce `coste_semana(necesario: Cantidad, articulo: Articulo, vida_util_semanas: float, pesos: dict) -> Coste`.
- Produce `@dataclass Opcion(producto_id: int, tienda: str, articulo: Articulo, tipo: Literal["normal","tm7","casera"], coste: Coste, valoracion: Valoracion, preparacion: str | None)`.
- Produce `@dataclass Cesta(lineas: list[Opcion], total: float, valoracion_media: float | None, faltan: list[int])`.
- Produce `@dataclass Cestas(por_tienda: dict[str, dict[Literal["barata","saludable"], Cesta]], combinada: dict[Literal["barata","saludable"], Cesta], etiquetas: dict[str, list[str]])`.
- Produce `construir_cestas(productos: list[ProductoLista], opciones: list[Opcion]) -> Cestas`.
- Produce `opciones_alternativas(producto, articulos_por_termino, recetas, transformaciones, ...) -> list[Opcion]`.

- [ ] **Paso 1:** Tests de costes:
  - Se necesitan 500 ml y el envase es de 1 L a 2,75 → 1 envase, 2,75 €, sobra 500 ml.
  - Se necesitan 1500 g de un artículo al peso a 2,39 €/kg → 3,585 €, que se redondea a 3,59 €.
  - Se necesitan 22 ud y el pack es de 12 → 2 envases.
  - Envase no interpretable → 1 envase, `revisar=True`.
  - 3x2 sobre arroz (vida útil 26 semanas, 340 g/semana, paquete de 1 kg) → se aplica, con aviso «te dura N semanas».
  - «2ª unidad 50 %» en arándanos (vida útil 1 semana, 1 bandeja) → no se aplica y queda como aviso.
  - Oferta ininterpretable → aviso.
- [ ] **Paso 2:** Tests de alternativas:
  - Yogur casero: con leche 1 L a 0,95 € y yogur natural pack de 4 a 1,20 € → 8 yogures, coste (0,95 + 0,30) = 1,25 €. Tipo `casera`, `preparacion` no vacío.
  - Parmesano TM7: una cuña de 200 g cubre 80 g. Tipo `tm7`, `preparacion == "rallar en TM7"`.
- [ ] **Paso 3:** Tests de cestas:
  - La saludable elige la mejor valoración aunque sea más cara, y desempata por precio.
  - La barata elige el menor importe y desempata por valoración.
  - `test_cesta_lista_faltantes`: una tienda sin el producto X → X en `faltan` y fuera del total.
  - La combinada elige tienda por producto.
  - `test_lidl_solo_ofertas`: las opciones de una tienda con `solo_ofertas` (Lidl) no generan cesta propia ni entran en la combinada; `Cestas` expone `ofertas_solo: list[Opcion]` con ellas (una por producto, la más barata).
  - En las etiquetas aparecen «la más barata» y «X € más cara que la más barata».
  - `sin_datos` se ordena detrás de los valorados.
- [ ] **Pasos 4–6:** FALLA → implementar → PASA. **Paso 7:** Commit.

### Task 15: Bocetos de la página — *ux* (decisión de Alberto)

**Ficheros:** crear `docs/ux/boceto.html` (estático, con datos de ejemplo de 5 productos y 3 tiendas) y `docs/ux/notas.md`.

- [ ] **Paso 1:** Boceto de las 5 secciones de `docs/diseno.md` §6.6, mobile-first y legible en el PC. Los motivos de la valoración siempre visibles, colores accesibles (no solo color: icono y texto), modo claro y oscuro.
- [ ] **Paso 2:** El orquestador se lo envía a Alberto. **Esta es una de las pocas paradas: el aspecto lo decide él.** Mientras tanto, el resto de tareas sigue adelante.
- [ ] **Paso 3:** Aplicar sus cambios y hacer commit.

### Task 16: Generación de la página y del CSV — *frontend*

**Ficheros:** crear `comparador/web/plantilla.html.j2`, `comparador/web/generar.py` y `comparador/salida.py`; tests `tests/test_web.py` y `tests/test_salida.py`.

**Interfaces:**
- Consume `Cestas`, `Opcion`, `ProductoLista` y `Consulta.fallidas`/`antiguos`.
- Produce `@dataclass Informe(fecha: str, tiendas: list[str], fallidas: dict[str,str], productos: list[ProductoLista], opciones: list[Opcion], cestas: Cestas, no_encontrados: list[int], basicos: list[ProductoLista])`.
- Produce `generar_pagina(informe: Informe, ruta: Path) -> Path` y `escribir_csv(informe: Informe, ruta: Path) -> Path`.

- [ ] **Paso 1:** Tests sobre el HTML generado con un `Informe` de ejemplo:
  - Contiene el nombre de cada tienda y su total con coma decimal («64,20 €»).
  - Una tienda fallida aparece en la cabecera con su motivo.
  - Los motivos de valoración aparecen en el texto.
  - Los básicos aparecen en su sección.
  - Un producto no encontrado aparece como «no encontrado».
  - El HTML no tiene `<script src=` ni `<link href=` externos.
  - La sección «Lista de la compra» agrupa por tienda las líneas de la cesta combinada saludable, con marca, formato, envases y precio.
  - El CSV tiene estas columnas (producto, tienda, opción, artículo, marca, formato, envases, coste_semana, precio_unidad_base, sobra, en_oferta, valoración, motivos, revisar, fecha, url).
- [ ] **Pasos 2–4:** FALLA → implementar siguiendo el boceto aprobado (o el provisional si Alberto aún no ha contestado) → PASA. **Paso 5:** Commit.

### Task 17: Comando principal — *backend*

**Ficheros:** crear `comparador/__main__.py` y `comparador/proceso.py`; test `tests/test_proceso.py`.

**Interfaces:**
- Produce `ejecutar(lista: Path, tiendas: list[Tienda], almacen: Almacen, ajustes: dict, refrescar: bool) -> Informe`, que es todo el proceso sin navegador, inyectable.
- Produce `main(argv: list[str] | None = None) -> int` con las opciones `--lista lista.csv`, `--refrescar`, `--tiendas dia,lidl,condis` y `--sin-abrir`.
- Escribe `salidas/comparador_AAAA-MM-DD.html` y `salidas/resultado_AAAA-MM-DD.csv`, abre la página (`webbrowser.open`) e imprime el tiempo total y los avisos.

- [ ] **Paso 1:** Test de extremo a extremo con 3 tiendas falsas que leen las fixtures de las Tareas 7, 9 y 11, y 5 productos. Comprueba que se genera el informe, que las tres cestas tienen total y que una tienda falsa que falla aparece en `fallidas`.
- [ ] **Pasos 2–4:** FALLA → implementar → PASA. **Paso 5:** Commit.

### Task 20: Alternativas solo como sugerencia y tres cestas elegibles — *backend*

Decisión de Alberto del 01/12/2026 (`docs/diseno.md` §6.4, §6.5).

**Ficheros:** modificar `comparador/cestas.py`; tests en `tests/test_cestas.py`.

- [ ] **Paso 1:** Tests:
  - `test_alternativas_no_entran_en_cestas`: con una opción casera más barata y más sana que la comprada, ninguna cesta (por tienda ni combinada) contiene opciones de tipo `tm7` o `casera`, pero siguen en `opciones`.
  - `test_cestas_elegibles`: `Cestas` expone las tres cestas elegibles en orden (combinada, cada tienda completa), cada una con sus versiones `barata` y `saludable`.
- [ ] **Pasos 2–4:** FALLA → implementar → PASA. **Paso 5:** Commit.

### Task 21: Página con el aspecto del boceto v2 y edición de la lista — *ux* y *frontend*

Decisión de Alberto del 01/12/2026 (`docs/diseno.md` §6.6).

**Ficheros:** modificar `comparador/web/plantilla.html.j2`, `estilos.css`, `orden.js` (o crear `edicion.js`) y `generar.py`; tests en `tests/test_web.py` y `tests/test_edicion_js.py`.

**Interfaces:** la página incrusta un `<script type="application/json" id="datos">` con, por producto, sus opciones: id, tienda, tipo, precio por envase, contenido, al_peso, oferta interpretada, valoración, preparación y cantidad necesaria. Los nombres van escapados para JSON dentro de HTML: `<`, `>` y `&` en forma `<`, `>` y `&`.

- [ ] **Paso 1:** Rehacer la plantilla con el aspecto de `docs/ux/boceto-v2.html`. Pestañas Cestas, Productos, Lista y Lidl. Selector de las tres cestas × más sana/más barata. Tarjetas cara a cara y chips de filtro con contador. Los tests de `test_web.py` siguen pasando, adaptados donde cambie el marcado.
- [ ] **Paso 2:** Edición en la lista de la cesta elegida: quitar un producto, cambiarlo por otra opción (incluidas TM7 y casera) y cambiar las unidades. Los envases, el coste, el total por tienda y el total general se recalculan en JavaScript. Los cambios se guardan en localStorage con la clave de la fecha de la página, siempre dentro de try/catch, y un botón «Deshacer cambios» los borra.
- [ ] **Paso 3:** `tests/test_edicion_js.py` abre la página generada en Chromium headless de Playwright, sin red, como fichero local. Comprueba:
  - Que cambiar 8 → 6 yogures con un pack de 4 deja 2 envases y el importe que da `coste_semana` para 6.
  - Que quitar un producto resta su importe del total.
  - Que cambiar «parmesano rallado» por su alternativa TM7 actualiza la lista y el total.
  - Que con una oferta «2ª unidad 50 %» el JS da el mismo importe que `coste_semana`.
  - Que los cambios se mantienen tras recargar la página.
- [ ] **Paso 4:** Commit.

### Task 18: Prueba real y verificación — *orquestador* y *verificador-precios*

(Se ejecuta después de las Tareas 20 y 21.)

- [ ] **Paso 1:** Crear `lista_prueba.csv` con los 20 productos de `docs/diseno.md` §6.10 (filtrando `lista.csv`).
- [ ] **Paso 2:** Ejecutar `.venv\Scripts\python -m comparador --lista lista_prueba.csv`. Si aparece una verificación anti-robot, avisar a Alberto (parada de seguridad). Ajustar el umbral de emparejamiento y los pesos con lo que salga, y anotar las decisiones en el registro.
- [ ] **Paso 3:** El verificador de precios contrasta 10 artículos con la web y escribe `docs/verificacion_AAAA-MM-DD.md` con lo que coincide, lo que no y el porqué.
- [ ] **Paso 4:** Ejecutar con `lista.csv` completa dos veces: la primera para llenar la caché y la segunda cronometrada, que debe tardar menos de 10 minutos. Apuntar los dos tiempos.
- [ ] **Paso 5:** Ejecutar `pytest`: todos pasan. Revisión final de la fase (revisor). Commit.

### Task 19: Repositorio en GitHub — *orquestador* (requiere a Alberto)

- [ ] **Paso 1:** Pedir a Alberto que cree el repositorio privado (o que instale `gh` e inicie sesión él) y que dé su confirmación para subir.
- [ ] **Paso 2:** `git remote add origin …` y `git push -u origin main`, solo con su sí.

---

## Registro de decisiones

El orquestador anota aquí cada decisión no bloqueante tomada durante la ejecución: `Decisión: <qué> — <por qué> — <coste si es errónea>`.
