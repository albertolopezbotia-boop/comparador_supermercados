# Encaje entre «Smart Shopping v0.1» y el código actual

> Este análisis se ha elaborado a partir de un **resumen** de la especificación v0.1 del 2-dic-2026, no del documento original. El arquitecto debe contrastarlo con el original antes de darlo por bueno. Las referencias «§» apuntan a las secciones del resumen (Producto, Stack, Datos, Dominio, Comparador, Optimizador, UX, Fuera de alcance, Backlog/Plan).
> Fecha del análisis: 2-dic-2026. Rama `fase-1`. Nada de lo que se menciona de Superfudis o ReefAPI está validado: todo va marcado «por validar».

## 1. Resumen ejecutivo

- El código actual es un **prototipo local de un solo hogar**: Python 3.14, SQLite en `%LOCALAPPDATA%`, sin servidor, con un lector por tienda (`comparador/tiendas/`) que usa Playwright y el JSON de la propia web, y una salida estática (HTML + CSV + lista móvil). Unos 1020 tests con pytest.
- La especificación propone un **producto multi-hogar** (React, FastAPI, PostgreSQL, OIDC) con datos de APIs de terceros y **sin scraping propio** en el MVP (§Datos, §Fuera de alcance).
- Lo que más se reutiliza no es la infraestructura sino la **lógica de dominio**: emparejamiento (`emparejar.py`, `config/sinonimos.yaml`), coste real por envases (`costes.py`), ofertas multiunidad (`ofertas.py`), construcción de cestas (`cestas.py`), histórico y alertas (`almacen.py`, `alertas.py`, `historico.py`).
- Lo que no se reutiliza: capa de lectura con navegador (salvo como prototipo), salida estática, SQLite local y tarea de Windows.
- Choques con la especificación: **scraping propio** (4 tiendas ya leídas), **fidelización** (saldo y abonos, fuera de alcance salvo API autorizada) y el **estilo de producto** (un hogar local frente a multi-tenant).
- Hay funciones nuestras que la especificación no contempla (valoración por ingredientes, caducidad, «ya tengo en casa», cupones, alternativas TM7/casero…). Hay que decidir si entran como backlog o se quedan fuera.
- Riesgo principal: **toda la especificación depende del Hito 0** (APIs sin validar). Propongo migrar en hitos pequeños empezando por esa PoC, usando nuestros lectores como oráculo (§6).

## 2. Tabla módulo a módulo

Estado: **Hecho** / **Parcial** / **No existe**.

| Módulo / sección de la especificación | Estado en nuestro código | Se reutiliza tal cual | Se adapta | Falta |
|---|---|---|---|---|
| Producto: web responsive, multi-hogar, Owner/Member (§Producto) | No existe. Un único usuario, sin servidor. La salida es HTML estático (`comparador/web/`) y lista móvil (`web/movil.py`). | Diseños de pestañas y textos (`docs/ux/`). | Plantilla `plantilla.html.j2` y `vistas.js` como referencia visual para React. | `household_id`, roles, sesión, API. |
| Proveedor OIDC, RLS PostgreSQL (§Producto) | No existe. | Nada. | Nada. | Todo. |
| Código postal 08830 por hogar (§Producto) | Parcial: el CP se fija en `preparar()` de cada tienda (`tiendas/*.py`) y en `config/ajustes.toml`, global. | Idea de CP como parámetro de la lectura. | Pasa de ajuste global a atributo del hogar. | Tabla de hogares y CP por hogar. |
| Supermercado principal: ninguno por defecto; estrategia híbrida (§Producto) | Parcial: `cestas.py` genera cestas por combinación de tiendas (Dia+Condis, solo Dia…) y elige por línea. | `construir_cestas`, `elegir_linea`. | Parametrizar «tienda principal» (hoy implícita). | Ajuste por hogar. |
| `users`, `households` (§Stack) | No existe. | Nada. | Nada. | Módulos y migraciones Alembic. |
| `recipes` (§Stack, §Dominio) | Parcial: `config/recetas.yaml` y `cestas._casera` solo para la alternativa «casera» de un producto. No hay escalado ni recetas de usuario. | Esquema ingrediente-cantidad de `recetas.yaml`. | Modelo de receta con escalado y raciones. | CRUD de recetas, escalado, UI. |
| `menus` (§Stack, §Dominio) | No existe. El plan dietético se dejó sin desarrollar (`docs/estado.md`, punto 6). | Nada. | Nada. | Menú semanal, y su paso a lista. |
| `shopping_lists` (§Stack, §Dominio) | Hecho en lo manual: `lista.csv` con `lista.py`, lista editable en la web (`web/edicion.js`) y lista móvil. | `lista.py` (parseo, unidades, «comprar», «en casa»). | De CSV a tabla por hogar; edición vía API. | Consolidación desde menú; listas múltiples; colaboración. |
| `products` (§Stack, §Dominio) | Hecho como `Articulo` y `Ficha` (`modelo.py`), tablas `articulos` y `fichas` en `almacen.py`. | Campos de `Articulo`: formato, contenido, precio unitario, EAN, categoría. | `Articulo` se parte en `Product` y `PriceObservation`. | Catálogo normalizado, imágenes, marcas. |
| `retailers` (§Stack) | Parcial: un módulo por tienda con un `Protocolo Tienda` (`tiendas/base.py`: `preparar`, `buscar`, `ficha`, `verificacion_resuelta`). | Aislamiento de fallos (`TiendaFallida`, `TiendaBloqueada`). | Tabla de tiendas y sus capacidades. | Datos de sucursal/CP. |
| `pricing` / `PriceObservation` (§Stack, §Dominio) | Hecho en local: tabla `precios` (precio de lineal, descuento, vale, efectivo, unidad base, fecha) y `busquedas`; `historico.py` y `alertas.py` (bajada ≥10 %, mínimo de 8 semanas). | La lógica de `alertas.detectar` y de `historico.comparar`. | `precios` pasa casi directo a `PriceObservation`, añadiendo tipo de precio y promo con condiciones. | Particionado/retención en PostgreSQL. |
| `ProductMatch` (EAN, similitud, revisión manual; exacta/equivalente/alternativa) (§Dominio) | Parcial: `emparejar.py` puntúa lista-contra-artículo (tokens, sinónimos, exclusiones, penalizaciones, variantes); marca «para revisar». No hay match entre tiendas por EAN. | Sinónimos y exclusiones (`config/sinonimos.yaml`, `penalizaciones.yaml`); test de `tests/test_emparejar.py`. | Reexpresar el resultado como confianza + tipo (exacta/equivalente/alternativa); añadir EAN. | Tabla de matches, cola de revisión manual, matching entre proveedores. |
| Ingredientes normalizados, sinónimos y unidades (§Dominio) | Hecho en gran parte: `Cantidad` (g/ml/ud) y no mezcla masa y volumen; `formatos.py`, `config/pesos_medios.csv`, `transformaciones.csv`. | `Cantidad`, `formatos.py`, `pesos_medios.csv`. | `sinonimos.yaml` pasa a datos de BD editables. | Catálogo de ingredientes propio. |
| Necesidad frente a producto frente a nº de envases (§Dominio) | Hecho: `costes.py` (`coste_semana`, `cantidad_envase`, envases enteros, vida útil). | Todo `costes.py`, `ofertas.py`. | Solo la entrada/salida. | Nada importante. |
| `integrations`: contrato `GroceryProvider` (`superfudis/`, `reefapi/`) (§Stack, §Datos) | No existe. Lo más cercano es `Tienda` (`tiendas/base.py`). | Forma del protocolo. | Dia, Condis, Lidl y Mercadona como adaptadores de `GroceryProvider` (provisionales). `Articulo` como DTO. | Adaptadores Superfudis y ReefAPI (por validar); capacidades opcionales. |
| Comparador: precio por envase y unitario, fecha, promos con condiciones (§Comparador) | Hecho: pestañas Productos, Por tienda y Comparativa; `ofertas.py`; fecha en `Articulo.fecha`. | `ofertas.parsear_oferta`, lógica de `costes._multiunidad`. | Presentación en React. | Promos con condiciones explícitas «no asumir que aplican» (hoy se aplican las multiunidad detectadas; revisar). |
| Optimizador híbrido: coste_total = productos + desplazamientos + penalizaciones; máx. 1 tienda adicional; umbral de 5 €; explicación (§Optimizador) | Parcial: `cestas.construir_cestas` compara cestas por tienda y combinación; elige línea por línea. No hay coste de desplazamiento ni límite de tiendas ni umbral de ahorro. | `cestas.py`, `config/penalizaciones.yaml` (penalización de producto, no de desplazamiento). | Añadir término de desplazamiento y límite; la «explicación del ahorro» parte de `_etiquetar`. | Umbral de 5 €, coste de desplazamiento configurable, pruebas de heurística. |
| UX: checklist por supermercado, fecha visible, degradación si falla un proveedor (§UX) | Parcial: «Por tienda» con casillas y subtotal; tiendas fallidas se aíslan y se avisan (`proceso.py`). | Comportamiento de aislamiento y avisos. | Checklist y fecha del precio a componentes React. | Estados de error por proveedor en UI; persistencia de checks por hogar. |
| `INF` (infraestructura) (§Backlog) | No existe: sin Docker, sin CI, sin PostgreSQL. | Estructura de tests. | Nada. | Docker Compose, CI, Alembic. |
| `HOG` (hogares) | No existe. | Nada. | Nada. | Epic completo. |
| `CAT` (catálogo) | Parcial: `articulos`/`fichas`. | Esquema SQLite como borrador. | Normalizar y versionar. | Búsqueda en catálogo, deduplicación. |
| `API` (proveedores) | No existe. | Contrato de `Tienda`. | Ver `integrations`. | Hito 0 completo. |
| `REC` (recetas/menús) | Parcial: `recetas.yaml`. | Datos de recetas. | Ver `recipes`. | Menús, escalado. |
| `LST` (listas) | Hecho en local. | `lista.py`. | A tabla con API. | Consolidación desde menú. |
| `CMP` (comparador) | Hecho en local. | Ver Comparador. | UI. | Comparación entre proveedores. |
| `OPT` (optimizador) | Parcial. | `cestas.py`. | Ver Optimizador. | Desplazamiento, umbral, límite. |
| `UI` | Hecho como HTML estático. | Diseño `docs/ux/`. | A React. | Responsive real, auth. |
| ADRs en `docs/decisions` | No existe: las decisiones están en `docs/diseno.md`, `docs/fase2.md` y `docs/plan.md`. | Contenido como material de ADRs. | Reorganizar como ADRs. | Carpeta `docs/decisions`. |

## 3. Lo que tenemos y la especificación no contempla

| Función nuestra | Dónde está | ¿Choca con el alcance? | Comentario |
|---|---|---|---|
| Preferencias «natural/barato» y valoración por ingredientes (sin Nutri-Score) | `comparador/salud/valorar.py`, `open_food_facts.py` | No choca (no hay nutrición clínica). Excluyente de «nutrición clínica» solo si crece. | Depende de ingredientes: las APIs externas podrían no darlos (por validar). Hoy se obtienen de la ficha de tienda o de Open Food Facts. |
| Coste real por envases enteros | `costes.py` | No choca; encaja con §Dominio (necesidad frente a envases). | Reutilizable casi tal cual. |
| Caducidad (vida útil) y ofertas multiunidad | `costes.py`, `config/vida_util.csv`, `ofertas.py` | No choca. | La especificación pide «no asumir promos»: revisar el criterio de aplicación. |
| Saldo y abonos de fidelización (entrada manual) | `cupones.py`, `cupones.csv`; saldo Club pendiente de tipo «abono» (`docs/estado.md`) | **Choca**: fidelización fuera de alcance salvo API autorizada. Como entrada manual del usuario no accede a cuentas, pero el arquitecto debe decidir. | Datos sensibles si se centralizan en un servidor multi-hogar. |
| Cesta más sana | `cestas.py` (modo sana) + `salud/` | No choca. | Es una variante de optimización por objetivo. |
| Tarea semanal y alertas de bajada | `semanal.py`, `alertas.py`, aviso de Windows | No choca como idea; el mecanismo (tarea de Windows) no se reutiliza. | En servidor sería job programado + notificación. Notificaciones no definidas en la especificación. |
| «Ya tengo en casa» | `ProductoLista.en_casa` (`modelo.py`) | No choca. | Equivale a un inventario mínimo; no está en el dominio de la especificación. |
| Cupones manuales | `cupones.py` | Roza «fidelización/cuentas personales» según su origen; manuales sin cuenta no chocan. | Aclarar con el arquitecto. |
| Alternativas TM7/casero | `config/recetas.yaml`, `cestas._casera`, `ProductoLista.alternativa_tm7` | No choca; es afín a `recipes`. | Muy particular de un hogar; valorar si va a backlog. |
| Lista móvil | `web/movil.py`, `movil.js` | No choca; la especificación pide web responsive. | Sustituida por la UI responsive. |
| Pestañas Comparativa y Por tienda | `web/vistas.js`, `plantilla.html.j2` | No choca; encajan con checklist por supermercado y comparador. | Referencia de diseño. |

## 4. Riesgos

1. **Scraping frente a APIs sin validar.** La especificación prohíbe scrapers propios en el MVP (§Datos, §Fuera de alcance). Hoy leemos 4 tiendas con navegador visible y Alcampo bloquea con verificación AWS WAF, que vuelve a los pocos minutos (`docs/tiendas/alcampo.md`). Hay además un aspecto de **términos de uso** de cada web que no hemos analizado jurídicamente. Hay que decidir si los lectores quedan como **prototipo de referencia** (no se despliegan) o como **adaptador provisional** detrás de `GroceryProvider`. Mi propuesta: prototipo y oráculo, nunca en el servicio.
2. **Multi-hogar, OIDC y RLS excesivos para un MVP.** Hoy hay un hogar y ningún servidor. Multi-tenant, roles y RLS añaden mucho coste antes de validar el valor (precios fiables). Se puede dejar `household_id` en el modelo y diferir OIDC/RLS.
3. **Plazo de 5 semanas y Hito 0.** Si Superfudis/ReefAPI no cubren el 08830, no dan EAN, o su licencia no permite caché, S1-S4 cambian. El plan no tiene alternativa documentada (por validar).
4. **Datos personales y fidelización.** Saldos, abonos y cupones, sumados al histórico de compra por hogar, son datos personales. Con APIs de cuenta personal estarían fuera de alcance. Hay que definir qué se guarda en servidor y qué no (RGPD).
5. **Divergencia de matching.** Nuestro `emparejar.py` está afinado con unos 1020 tests y reglas propias (mezclas, congelados, variantes); las APIs pueden devolver su propia categoría o coincidencia (por validar). Dos criterios distintos darán listas distintas. Hoy además quedan pendientes los casos de mezclas y congelados en frescos (`docs/estado.md`, punto 2), y muchos productos salen «para revisar».
6. **Cobertura por tienda.** Hoy Dia, Condis y Lidl aportan solo ofertas en parte de los casos y Mercadona requiere «con coche»; si las APIs tampoco cubren una cadena, la comparación queda incompleta (por validar).

## 5. Preguntas abiertas para el arquitecto

1. ¿Los lectores actuales (Playwright) pueden vivir como prototipo fuera del servicio, o hay que retirarlos del repositorio del MVP?
2. ¿Alguien ha revisado los términos de uso de las 4 webs que leemos hoy?
3. Si el Hito 0 falla (cobertura, coste o caché), ¿cuál es el plan B?
4. ¿Qué cobertura mínima de tiendas hace válido el MVP en el 08830?
5. ¿El MVP necesita realmente multi-hogar y OIDC, o basta un hogar con `household_id` ya en el modelo?
6. ¿Se difiere RLS hasta tener más de un hogar real?
7. ¿La entrada manual de saldo, abonos y cupones es aceptable, o se excluye de v0.1?
8. ¿Dónde vive el matching: en el servicio (nuestra lógica portada) o se confía en el proveedor?
9. ¿El EAN es obligatorio para considerar un `ProductMatch` «exacto»?
10. ¿Se porta `emparejar.py` a FastAPI tal cual (Python 3.14) o se reescribe?
11. ¿La valoración por ingredientes («natural/barato») entra en el alcance? ¿Y «cesta más sana»?
12. ¿«Ya tengo en casa» se considera inventario (fuera de alcance) o preferencia de la lista?
13. ¿Las alertas de bajada requieren notificaciones (email/push) en el MVP? La especificación no las menciona.
14. ¿Cómo se trata una promoción con condiciones: se muestra sin aplicar o se calcula con aviso, como hacemos hoy?
15. ¿Qué umbral de similitud separa exacta, equivalente y alternativa?
16. ¿Se mantiene el histórico local (SQLite) como semilla de `PriceObservation` o se empieza en limpio?

## 6. Orden de migración propuesto

Idea: no reescribir; **extraer el núcleo** a una librería pura y lo demás se monta alrededor. Los lectores y la salida estática se quedan como **prototipo de referencia**; los ~1020 tests se quedan como **oráculo** de la lógica de dominio.

**Hito 0. PoC de proveedores (Sprint 0)**
- Objetivo: validar Superfudis y ReefAPI (credenciales, coste, límites, cobertura del 08830, caché permitida, EAN, ofertas) con una lista de ejemplo del prototipo.
- Se reutiliza: `lista.ejemplo.csv`, `Articulo`, el protocolo `Tienda` como contrato; los lectores actuales como **oráculo**: se comparan precios y cobertura de la API con los lectores para las tiendas comunes.
- Hecho cuando: informe con cobertura (% de líneas con resultado), diferencia de precios frente a nuestros lectores (cifras agregadas), costes y límites, y decisión go/no-go.

**Hito 1. Núcleo de dominio extraído**
- Objetivo: paquete Python sin navegador ni SQLite directo (`emparejar`, `costes`, `ofertas`, `cestas`, `formatos`, `alertas`, `historico`).
- Se reutiliza: todo ese código y sus tests, sin cambios de comportamiento.
- Hecho cuando: los tests de dominio pasan importando el paquete extraído; los lectores y la web siguen funcionando.

**Hito 2. Contrato `GroceryProvider` y adaptadores**
- Objetivo: `search_products` y `get_product`, con adaptador de la API elegida en el Hito 0.
- Se reutiliza: `Articulo` como DTO; `TiendaFallida` para degradación.
- Hecho cuando: el mismo núcleo calcula cestas con datos de la API; los lectores quedan como adaptadores provisionales fuera del MVP (o como fixtures).

**Hito 3. Servicio mínimo de un hogar**
- Objetivo: FastAPI + PostgreSQL + Alembic con `Product`, `PriceObservation`, `ShoppingList`; `household_id` presente pero un único hogar.
- Se reutiliza: esquema de `almacen.py` como borrador; `lista.py`; histórico y alertas.
- Hecho cuando: lista y precios se persisten y se consultan por API; migración opcional del histórico SQLite.

**Hito 4. `ProductMatch` y comparador**
- Objetivo: matches con confianza y revisión manual; precio por envase/unitario, fecha y promos con condiciones.
- Se reutiliza: `emparejar.py`, `sinonimos.yaml`, `penalizaciones.yaml`.
- Hecho cuando: sobre un conjunto de líneas de referencia, el matching por API coincide con el del prototipo en un % acordado (cifra a definir con el arquitecto) y las discrepancias quedan en cola de revisión.

**Hito 5. Optimizador híbrido**
- Objetivo: coste_total con desplazamiento y penalizaciones, máximo 1 tienda adicional, umbral de 5 € y explicación.
- Se reutiliza: `cestas.py`; las cestas del prototipo son el oráculo para el caso sin desplazamiento.
- Hecho cuando: con desplazamiento = 0 coincide con el prototipo; con desplazamiento > 0 cumple el umbral y explica el ahorro.

**Hito 6. UI React responsive**
- Objetivo: lista, comparador y checklist por supermercado con fecha visible y degradación.
- Se reutiliza: diseños de `docs/ux/`, `web/vistas.js`, `web/edicion.js`.
- Hecho cuando: flujo completo lista → comparador → checklist en móvil.

**Hito 7. Recetas y menús**
- Objetivo: recetas con escalado, menú semanal y lista consolidada.
- Se reutiliza: `config/recetas.yaml`, `Cantidad`, `pesos_medios.csv`.
- Hecho cuando: un menú de la semana genera una lista consolidada sin mezclar masa y volumen.

**Hito 8. Multi-hogar, OIDC, RLS y despliegue**
- Objetivo: roles Owner/Member, proveedor OIDC, RLS y Docker Compose.
- Se reutiliza: nada específico; es lo nuevo.
- Hecho cuando: dos hogares aislados con pruebas automáticas de aislamiento.

**Se mantiene como prototipo y oráculo:** lectores (`comparador/tiendas/`), salida estática (`comparador/web/`), `lista.csv` y tarea semanal. **Funciones propias a decidir** (sección 3): valoración por ingredientes, caducidad, cupones/abonos, alternativas TM7/casero; se proponen como backlog posterior al Hito 6 una vez el arquitecto confirme el alcance.
