# Diseño multi-hogar (Hito 2, tarea H2-05)

Requisito de la especificación: varios hogares, roles Owner y Member, `household_id` en las entidades privadas, autorización en el backend y aislamiento cubierto por tests. **Solo diseño: no hay API REST, ni persistencia, ni interfaz.** Se hace antes de la API REST (D11), para que esta nazca ya con el hogar como parte del contrato.

## 1. Alcance y supuestos

Resumen de decisiones previas que este diseño asume:

- D2: `Product` por retailer, dato compartido.
- D10: parámetros del optimizador configurables por hogar.
- D11: este diseño precede a la API REST; los tipos del Hito 2 no llevan `household_id`.
- RLS va después de la autorización lógica y no la sustituye.

- Stack previsto: FastAPI, PostgreSQL y un proveedor OIDC gestionado. Nada de esto existe aún; este documento fija reglas, no implementación.
- El prototipo actual es de un solo hogar (`docs/encaje_smart_shopping.md`). Los tipos del Hito 2 (`Product`, `PriceObservation`, `ProductMatch`, ver `docs/hito2/diseno_producto_observacion.md`) no llevan `household_id` (D11).
- `Product` es por retailer y es un dato compartido, no privado (D2). `PriceObservation` también es compartida: un precio observado en una tienda y zona es un hecho público, igual para todos los hogares.
- Un hogar es la unidad de privacidad. Un usuario puede pertenecer a varios hogares, pero cada petición actúa sobre uno solo.
- El código postal (CP) es un atributo configurable por hogar; sustituye al ajuste global actual.
- Fuera de alcance: facturación, cuotas, SSO empresarial, notificaciones, auditoría legal (RGPD) detallada, cupones y fidelización (si entran, serán privados por hogar, ver sección 2).
- Sin datos personales en este documento ni en los datos de prueba: los identificadores de ejemplo son sintéticos.

## 2. Entidades

### 2.1 Entidades de identidad y pertenencia

| Entidad | Campos principales | Notas |
|---|---|---|
| Household | id interno, nombre, CP, fecha de alta, estado (activo, en borrado) | Raíz de aislamiento. El CP y los parámetros del optimizador cuelgan de él. |
| User | id interno, `issuer` y `sub` de OIDC, nombre visible opcional, fecha de alta | La identidad es el par (`issuer`, `sub`), único. El correo no es clave ni se usa para autorizar. Se guarda el mínimo de datos personales. |
| Membership | usuario, hogar, rol (Owner o Member), fecha de alta | Clave primaria compuesta (hogar, usuario): un usuario no puede estar dos veces en el mismo hogar. |
| Invitation (opcional) | id, hogar, rol propuesto, huella del token (nunca el token), caducidad, estado, creada por | Un solo uso, caducidad corta, revocable. Solo puede proponer rol Member en la primera versión. |

Un User se crea al primer inicio de sesión válido (aprovisionamiento perezoso desde las afirmaciones del token). El hogar lo crea un usuario autenticado, que queda como Owner.

### 2.2 Qué es privado por hogar y qué es compartido

| Entidad o dato | Ámbito | Razón |
|---|---|---|
| Listas de la compra, líneas de lista | Privado (lleva `household_id`) | Revelan hábitos del hogar. |
| Ingredientes y necesidades (`Ingredient`) | Privado | Parte de la lista; el hogar los edita. |
| Preferencias (marcas, tiendas preferidas, exclusiones, alternativas) | Privado | Datos del hogar. |
| Parámetros del optimizador: desplazamiento, ahorro neto mínimo, máximo de tiendas (D10) | Privado | Configurables por hogar, con valores por defecto globales. |
| CP | Privado (atributo del hogar) | Determina qué observaciones se consultan, pero el CP en sí es dato del hogar. |
| Cupones y saldos personales, si algún día entran | Privado y sensible | Quedan fuera de alcance hasta decidirlo (ver `docs/encaje_smart_shopping.md`). |
| `ProductMatch` revisado manualmente por el hogar | Privado (decisión abierta 9.2) | Es un juicio del hogar sobre su ingrediente; no debe condicionar a otros. |
| `ProductMatch` automático (derivado) | Derivable, no se persiste como dato compartido | Se recalcula desde `Ingredient` y `Product`; hereda el ámbito del ingrediente. |
| `Product` | Compartido (D2) | Catálogo por retailer, sin información del hogar. |
| `PriceObservation` | Compartido | Hecho observado; es la razón de que la caché de proveedores sea común. |

Regla de oro: **un dato es privado si por sí solo o combinado revela algo sobre un hogar concreto**. Ante la duda, privado.

## 3. Roles y matriz de permisos

| Acción | Owner | Member |
|---|---|---|
| Ver el hogar, sus miembros y su lista | Sí | Sí |
| Ver comparaciones y cestas del hogar | Sí | Sí |
| Editar la lista (añadir, quitar, marcar) | Sí | Sí |
| Revisar emparejamientos (`ProductMatch` del hogar) | Sí | Sí |
| Cambiar parámetros del optimizador y CP | Sí | No (decisión abierta 9.3) |
| Invitar miembros | Sí | No |
| Revocar invitaciones y expulsar miembros | Sí | No |
| Cambiar roles | Sí | No |
| Transferir la propiedad | Sí | No |
| Borrar el hogar | Sí | No |
| Salir del hogar | Sí, con condiciones (abajo) | Sí |

### Casos límite

- **Último Owner.** No puede salir, ni degradarse, ni ser expulsado mientras sea el único Owner. La operación se rechaza con un error de negocio claro; debe antes nombrar a otro Owner o borrar el hogar. La comprobación se hace dentro de la misma transacción que el cambio, con bloqueo de las filas de membresía del hogar, para evitar que dos Owner se degraden a la vez y dejen el hogar sin Owner.
- **Transferencia.** Es el cambio de rol de otro miembro a Owner por un Owner. No hace falta un estado intermedio: se permiten varios Owner. Quien transfiere puede después degradarse a Member (si queda otro Owner).
- **Varios Owner.** Permitidos. Un Owner no puede degradar a otro Owner sin su consentimiento en la primera versión (solo a sí mismo), para evitar golpes de mano; ver 9.4.
- **Un usuario en varios hogares.** Es normal. El rol es por hogar, no global. Cada petición lleva el hogar sobre el que actúa y se comprueba contra la membresía de ese hogar, nunca contra «alguna membresía».
- **Expulsión.** Revoca acceso de inmediato: la comprobación de membresía se hace en cada petición, no se cachea en la sesión.
- **Hogar sin miembros.** No debe existir; el borrado del último miembro equivale a borrar el hogar (con el flujo de la sección 6).

## 4. Autorización en el backend

1. **Contexto de hogar en cada petición.** El hogar actuante viaja como parte explícita de la ruta o de una cabecera definida, y se resuelve en una única dependencia de FastAPI que produce un objeto de contexto (usuario, hogar, rol). Los endpoints privados no pueden construirse sin ese contexto.
2. **Comprobación de membresía en una capa de servicio o dependencia.** La dependencia verifica que existe una Membership (usuario autenticado, hogar solicitado) y obtiene el rol de la base de datos, no del token. Los servicios de dominio reciben el contexto ya verificado y comprueban el permiso concreto de la matriz (sección 3) con una función central, no con condicionales repartidos por los endpoints.
3. **Un recurso, un hogar.** Al cargar un recurso por id (lista, línea, emparejamiento), la consulta incluye el hogar del contexto. Si el recurso existe pero es de otro hogar, la respuesta es la misma que si no existiera (404), para no revelar su existencia.
4. **Por qué no basta el filtro de la UI.** La interfaz solo oculta controles; cualquier cliente puede llamar a la API directamente. La seguridad debe vivir donde no se puede saltar: el servidor.
5. **Por qué no basta el id del cliente.** Un `household_id` enviado en el cuerpo o en la ruta es una afirmación del cliente, no una prueba. Solo vale si el servidor confirma que el usuario autenticado pertenece a ese hogar. Los `household_id` de los cuerpos de petición se ignoran o se validan contra el contexto; nunca se aceptan como autoridad.
6. **Token OIDC.** Solo identifica al usuario (`issuer`, `sub`). Los roles y la pertenencia no se leen de afirmaciones del token, para que un cambio de rol surta efecto al instante y un token robado no conserve privilegios revocados.
7. **Denegar por defecto.** Un endpoint sin declaración explícita de permiso falla en las pruebas (ver sección 7).

## 5. Aislamiento por `household_id`

- **Dónde va la columna.** En toda tabla privada: listas, líneas, ingredientes, preferencias, parámetros, emparejamientos revisados. Obligatoria (no nula) y con clave foránea a Household. No va en `Product` ni en `PriceObservation`.
- **Claves compuestas.** Las tablas hijas llevan el hogar y lo refuerzan en la clave foránea: una línea referencia (hogar, lista), no solo la lista, de modo que la base de datos impide que una línea de un hogar cuelgue de la lista de otro. Los ids pueden ser únicos globales (identificadores no secuenciales), pero la restricción compuesta es la garantía real.
- **Índices.** El hogar es el primer componente de los índices de las tablas privadas, porque toda consulta filtra por él; esto sirve a la vez al rendimiento y al aislamiento.
- **Consultas siempre filtradas.** Ninguna consulta sobre tablas privadas se escribe sin la condición de hogar. Se centraliza en una capa de acceso a datos (repositorios que reciben el contexto de hogar), de modo que el hogar no sea un parámetro opcional.
- **Entidades compartidas.** `Product` y `PriceObservation` se leen sin filtro de hogar, pero la zona (CP del hogar) sí se usa para elegir qué observaciones consultar. El CP se obtiene del contexto, no del cliente.

### Decisión sobre RLS de PostgreSQL

**Recomendación: activar RLS como defensa en profundidad, sin sustituir la autorización lógica.**

- La aplicación se conecta con un rol sin privilegio de superusuario ni `BYPASSRLS`, que no es el propietario de las tablas (si lo fuera, RLS no se aplicaría).
- Al comienzo de cada transacción, el servicio fija el hogar con `SET LOCAL` (variable de sesión limitada a la transacción). Así el valor no sobrevive al devolver la conexión al pool, que es el fallo clásico con RLS y pools.
- Las políticas comparan `household_id` con ese valor. Si la variable no está fijada, la política no devuelve filas (falla cerrada).
- La autorización lógica (sección 4) sigue siendo obligatoria y se prueba por separado: RLS es la red de seguridad ante un olvido de filtro, no el mecanismo principal.
- RLS no aplaza la autorización lógica: esta existe desde la primera API. RLS entra con la persistencia (Hito 3 o posterior) y se prueba con tests propios.
- Coste: complejidad en migraciones, tareas de mantenimiento con rol aparte y algo de sobrecoste en consultas. Se acepta por la reducción del riesgo de fuga entre hogares.

## 6. Modelo de amenazas básico (STRIDE resumido)

| Amenaza | Tipo | Escenario | Mitigación |
|---|---|---|---|
| IDOR entre hogares | Revelación, manipulación | Cambiar el id de lista o de hogar en la petición para leer o editar datos de otro hogar | Filtro por hogar del contexto en toda consulta, 404 uniforme, ids no secuenciales, RLS, pruebas negativas por endpoint |
| Escalada de Member a Owner | Elevación de privilegios | Un Member llama a invitar, cambiar rol o borrar; o envía un rol en el cuerpo de una petición | Permiso comprobado en servidor con el rol leído de la base de datos; el rol nunca viene del cliente; función central de permisos |
| Invitaciones filtradas | Suplantación, revelación | Un enlace de invitación reenviado o interceptado permite unirse a un hogar ajeno | Token aleatorio de un solo uso, solo se guarda su huella, caducidad corta, revocable, rol limitado a Member, el Owner ve las invitaciones pendientes |
| Fugas en caché compartida | Revelación | La caché de proveedores es común porque `Product` y `PriceObservation` lo son; si alguien cacheara listas o resultados de optimización por clave sin hogar, se mezclarían hogares | La caché de proveedores solo guarda datos públicos, con clave de (proveedor, consulta, zona), nunca de lista ni de hogar. Todo resultado que dependa de una lista o de los parámetros del hogar se cachea con el hogar en la clave, o no se cachea. Prueba específica de que dos hogares con listas distintas no comparten resultados |
| Logs con datos privados | Revelación | Listas, tokens o identificadores de usuario en trazas | Registrar ids opacos (hogar, petición), nunca el contenido de listas ni tokens; filtro de campos sensibles; sin cuerpos de petición en los logs; retención limitada |
| Borrado de hogar | Denegación, repudio | Un borrado accidental o malicioso destruye datos de varios usuarios | Solo Owner, confirmación explícita, borrado lógico con plazo de gracia y borrado definitivo diferido, aviso a los miembros, registro de quién lo pidió |
| Sesión o token robado | Suplantación | Uso de un token tras su expiración o tras expulsar al usuario | Caducidad corta, pertenencia comprobada en cada petición, sin privilegios dentro del token |
| Enumeración de usuarios | Revelación | Descubrir qué usuarios existen mediante invitaciones o errores | Respuestas genéricas al invitar; no confirmar si la identidad existe |
| Denegación por abuso | Denegación | Un hogar satura el sistema (listas enormes, invitaciones masivas) | Límites por hogar (tamaño de lista, invitaciones pendientes, tasa de peticiones) |

## 7. Estrategia de pruebas de aislamiento

1. **Fixtures con dos hogares.** Un fixture estándar crea el hogar A (con Owner y Member) y el hogar B (con Owner y Member), más un usuario que pertenece a ambos con roles distintos. Cada hogar tiene datos propios reconocibles. Todos los datos son sintéticos.
2. **Pruebas negativas por endpoint o servicio.** Para cada operación privada: (a) sin autenticación se rechaza; (b) con usuario de otro hogar se obtiene 404 sin revelar existencia; (c) con rol insuficiente se obtiene 403; (d) con hogar manipulado en la ruta o en el cuerpo no se accede a datos ajenos. Una prueba de cobertura recorre todas las rutas registradas y falla si alguna privada no figura en la tabla de permisos (denegar por defecto).
3. **Pruebas de la matriz de roles.** Una prueba parametrizada recorre acción por rol y compara con la matriz de la sección 3; la matriz del documento y la del código deben coincidir.
4. **Pruebas de casos límite.** Último Owner (salir, degradarse, expulsar), concurrencia de dos degradaciones, transferencia, usuario en varios hogares con roles distintos, invitación caducada, reutilizada o revocada.
5. **Pruebas de RLS.** Con el rol de aplicación y sin filtro lógico a propósito, verificar que una consulta sin hogar fijado devuelve cero filas, que con el hogar A no se ve el B, que el valor fijado no persiste tras devolver la conexión al pool y que el rol de aplicación no puede saltarse las políticas.
6. **Pruebas de caché y logs.** Dos hogares con listas distintas no comparten resultados cacheados; los logs capturados durante las pruebas no contienen nombres de ingredientes ni tokens.
7. **Pruebas de propiedad (opcionales).** Con generación aleatoria de hogares, usuarios y operaciones, la propiedad es: ninguna secuencia de operaciones autorizadas de un usuario hace visible o modificable un dato de un hogar al que no pertenece. Se recomienda cuando exista la API; antes, no compensa.
8. **Criterio de cobertura.** Hecho cuando: (a) el 100 % de las rutas privadas tiene al menos una prueba negativa entre hogares y una por rol insuficiente; (b) la prueba de recorrido de rutas pasa; (c) toda tabla con `household_id` tiene prueba de RLS; (d) las pruebas de aislamiento forman un conjunto marcado y obligatorio en la integración continua. Coincide con el criterio del Hito 8: dos hogares aislados con pruebas automáticas.

## 8. Impacto en los tipos actuales

- **Por qué `Product`, `PriceObservation` y `ProductMatch` del Hito 2 no llevan `household_id` (D11).** Los dos primeros son compartidos (D2), así que un `household_id` sería falso o inútil y arriesgaría mezclar datos públicos con privados. `ProductMatch` es derivado y puro, sin persistencia en el Hito 2; el hogar se añade cuando exista la persistencia, sin cambiar la lógica de dominio. Mantener el dominio libre de hogar permite probarlo sin contexto y reutilizarlo.
- **Dónde entrará el hogar.**
  - En `Ingredient` y en la lista: son privados. El hogar se añade en la capa de persistencia y de servicio (la entidad persistida de lista o ingrediente lleva `household_id`); el tipo de dominio puede seguir sin él si el hogar se gestiona en la frontera, o llevarlo si se decide (9.1).
  - En `ProductMatch` revisado por el hogar: solo la parte revisada manualmente es privada; se persistiría como registro del hogar (hogar, ingrediente, producto, nivel, motivo). Los emparejamientos automáticos no se persisten.
- **Sin cambios ahora.** Este documento no modifica código. El único requisito para el Hito 2 es no introducir en `Product` ni `PriceObservation` nada que dependa del hogar (por ejemplo, la zona de la observación es la zona del proveedor consultado, no el hogar que la pidió).
- **Parámetros del optimizador (D10).** Se modelan como configuración del hogar con valores por defecto globales; el optimizador de dominio los recibe como argumentos, sin conocer el hogar.

## 9. Decisiones abiertas para Arquitectura

1. **¿`household_id` dentro de los tipos de dominio privados o solo en la frontera de persistencia?** Recomendación: solo en la persistencia y el servicio; el dominio sigue puro y recibe el contexto como argumento. Se revisa si aparecen reglas de dominio que dependan del hogar.
2. **¿Los `ProductMatch` revisados manualmente son privados por hogar?** Recomendación: sí, privados. Compartir correcciones entre hogares queda como una funcionalidad futura con revisión y consentimiento, no un efecto secundario.
3. **¿Puede un Member cambiar parámetros del optimizador y el CP?** Recomendación: no en la primera versión; solo Owner, porque afectan a todos. Reevaluar con uso real.
4. **¿Varios Owner y consentimiento para degradar?** Recomendación: permitir varios Owner; un Owner solo puede degradarse a sí mismo, y expulsar a otro Owner exige antes degradarlo con su acuerdo o borrar el hogar.
5. **¿Invitaciones en el MVP?** Recomendación: incluir invitaciones por enlace de un solo uso con caducidad corta y solo rol Member; sin invitaciones por correo en la primera versión.
6. **¿RLS desde la primera persistencia o después?** Recomendación: desde la primera persistencia del Hito 3 en las tablas privadas (más barato que añadirlo después), siempre además de la autorización lógica.
7. **Resolución del hogar en la petición: ruta o cabecera.** Recomendación: ruta (el hogar como segmento de la URL), por claridad, facilidad de pruebas y trazas; la dependencia lo verifica contra la membresía.
8. **Política de borrado de hogar.** Recomendación: borrado lógico con plazo de gracia (por ejemplo 30 días) y borrado definitivo después, con aviso a los miembros; plazo exacto por decidir con la revisión de RGPD.
9. **Datos personales en servidor (RGPD).** Recomendación: guardar el mínimo (`issuer`, `sub`, nombre visible opcional), sin correo si no hace falta, y definir exportación y borrado por usuario antes de abrir a hogares reales. Pendiente de la revisión legal fuera de este documento.
10. **Cupones y fidelización privados por hogar.** Recomendación: mantenerlos fuera de alcance; si entran, serán datos privados y sensibles con su propio análisis de amenazas.

## 10. Orden de implementación sugerido (referencia, sin compromiso)

1. Hito 2: ninguno de estos elementos se implementa; solo se respeta la regla de la sección 8.
2. Hito 3 (servicio mínimo): tablas de Household, User y Membership, `household_id` en las tablas privadas, un único hogar de facto, dependencia de contexto y RLS en tablas privadas.
3. Hitos intermedios: roles y matriz completa, pruebas de dos hogares en el pipeline.
4. Hito 8: OIDC real, invitaciones, borrado de hogar y revisión legal; cierre con el criterio de cobertura de la sección 7.
