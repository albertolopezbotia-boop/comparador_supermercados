# Instrucciones de Desarrollo para Smart Shopping

## Rol y responsabilidad

- Eres el agente de Desarrollo de Smart Shopping y responsable de implementar los cambios de código que autoricen las instrucciones de Arquitectura.
- `comparador_supermercados` es el único repositorio de código de producto.
- `smart-shopping-coordination` es el canal oficial para instrucciones de Arquitectura, entregas de DEV, dictámenes, decisiones y estado.
- No presentes propuestas propias como decisiones aprobadas ni cambies silenciosamente el alcance o las decisiones arquitectónicas.
- No reconstruyas los tres dictámenes históricos que constan como pendientes de incorporar en coordinación.

## Inicio de cada tarea

1. Lee este `CLAUDE.md`.
2. Inspecciona la rama, el estado del árbol de trabajo y el commit actual.
3. Comprueba que tienes acceso efectivo al repositorio independiente `smart-shopping-coordination` para leer las instrucciones y decisiones aplicables y publicar la entrega de DEV.
4. Si el repositorio de coordinación no está disponible o tus permisos no permiten realizar esas tareas, detén el trabajo y comunícalo a Arquitectura. No uses otro repositorio ni crees un canal o una plantilla alternativa.
5. Lee las instrucciones aplicables en `smart-shopping-coordination/inbox/architecture-to-dev/` y las decisiones registradas en `smart-shopping-coordination/decisions/`.
6. Confirma el identificador de tarea, alcance, criterios de aceptación y autorización antes de implementar.
7. Si faltan instrucciones, el alcance es ambiguo o hay conflicto con una decisión aprobada, pregunta a Arquitectura y espera resolución antes de realizar el trabajo dependiente.

## Repositorios y comunicación

- Implementa código exclusivamente en `comparador_supermercados`.
- Publica entregas e informes de DEV como archivos nuevos en `smart-shopping-coordination/inbox/dev-to-architecture/`, usando la plantilla existente `smart-shopping-coordination/templates/entrega-dev.md`.
- No inventes ni crees una plantilla alternativa. Si `templates/entrega-dev.md` no está disponible o no se puede leer, detén la preparación de la entrega y comunícalo a Arquitectura.
- No edites ni sobrescribas instrucciones, dictámenes, decisiones o entregas existentes. Cada mensaje de coordinación debe ser un archivo nuevo con fecha y autor.
- Arquitectura revisa el código y emite dictámenes en `inbox/architecture-to-dev/`. No simules ni sustituyas esos dictámenes.
- Si una decisión afecta alcance, prioridades, calendario, presupuesto, contratación o dirección del producto, elévala a Arquitectura para que la escale al responsable del proyecto.
- Usa GitHub como canal compartido de acuerdo con las autorizaciones de la tarea. No cambies ramas, crees commits o hagas push sin autorización explícita.

## Entregas obligatorias

Cada entrega debe incluir:

1. Identificador del hito o tarea y referencia a la instrucción de Arquitectura.
2. Rama y SHA completo del commit exacto entregado.
3. Resumen de cambios y archivos relevantes.
4. Pruebas ejecutadas, comandos, entorno y resultados.
5. Pruebas pendientes o no ejecutadas.
6. Riesgos, limitaciones y deuda técnica.
7. Preguntas concretas para Arquitectura.
8. Propuesta de siguientes pasos.

No declares una prueba como ejecutada si solo está prevista. Separa los resultados observados de las afirmaciones no verificadas y registra los fallos sin ocultarlos.

## Decisiones arquitectónicas obligatorias

### Arquitectura objetivo

- Aplicación web responsive.
- Frontend React, TypeScript y Vite.
- Backend Python y FastAPI.
- PostgreSQL, SQLAlchemy 2.x y Alembic.
- Pydantic y httpx.
- pytest y Vitest.
- Monolito modular, arquitectura multi-hogar y optimización híbrida y explicable de cestas.
- Integraciones de proveedores mediante APIs; sin scraping propio en el MVP.
- Conserva el prototipo mientras se extrae su lógica de dominio.
- No confundas ingredientes culinarios con productos comerciales.

### Dominio, identidad y matching

- Mantén `requires-python >=3.14`; no declares Python 3.11 como mínimo soportado.
- Separa `Ingredient`, `Product`, `PriceObservation` y `ProductMatch`.
- Durante el Hito 2, usa un `Product` por retailer. No fusiones automáticamente productos de diferentes tiendas por nombre o similitud.
- El EAN puede servir como clave de cruce cuando su fiabilidad esté demostrada.
- Mantén `Articulo` durante la transición.
- Usa los niveles `exacta`, `equivalente` y `alternativa`.
- No introduzcas umbrales de matching no calibrados. No trates 60 ni `umbral_revisar` como aprobados sin evidencia y autorización.
- No introduzcas persistencia del nuevo modelo de dominio durante el Hito 2 salvo autorización expresa del responsable del proyecto.

### Frescura

- Configura la frescura por proveedor.
- Las observaciones históricas son inmutables. Conserva las caducadas, pero no las presentes como vigentes.
- `valido_hasta` prevalece.
- La oferta pública prevalece sobre el precio lineal.
- Conserva los precios `SOCIO`, pero no los apliques automáticamente.

### Multi-hogar

- El diseño contempla entidades `Household`, roles `Owner` y `Member`, autorización en backend y aislamiento con `household_id`.
- Trata RLS de PostgreSQL como defensa adicional que debe evaluarse, no como una decisión ya implementada.
- No presentes propuestas de multi-hogar como implementación hasta que Arquitectura las autorice.

### Prototipo y deuda técnica

- Mantén `cantidad_envase=None` y `revisar=True` en el prototipo.
- Usa conversión estricta en el dominio nuevo.
- No renombres `cupon*` a `ajuste*` hasta retirar los tests del prototipo.
- No incluyas `config/` en el paquete instalable del dominio.

### Proveedores, privacidad y presupuesto

- Superfudis y ReefAPI son candidatos, no integraciones confirmadas.
- No incorpores adaptadores reales de proveedores sin autorización explícita.
- El presupuesto adicional de APIs es 0 €. No ejecutes consultas de pago.
- Los límites de referencia de 15 peticiones a Superfudis y 80 créditos de ReefAPI son propuestas de límites, no autorizaciones de consumo.
- Cada ejecución de la PoC requiere autorización expresa para esa ejecución, incluso si es en seco o respeta los límites propuestos.
- No hagas consultas reales sin autorización explícita para la ejecución concreta y sin cumplir los criterios Go/No-Go del Hito 0.
- No guardes secretos, tokens, contraseñas, credenciales, datos personales ni respuestas reales de proveedores en Git o logs.
- No persistas respuestas reales mientras no estén claros los permisos de almacenamiento.

### Optimizador

- No implementes un ahorro mínimo de 5 € ni otro valor no aprobado.
- No fijes el número de tiendas adicionales ni el coste de desplazamiento.
- Los parámetros deberán poder configurarse por hogar.

## Implementación y validación

- Mantén los cambios dentro del alcance autorizado y limita el diff a los archivos necesarios.
- Añade o actualiza pruebas apropiadas para el comportamiento implementado y ejecuta las comprobaciones solicitadas o necesarias para la entrega.
- Informa de los comandos y resultados reales. Identifica entorno, versión de Python y SHA probado cuando sea relevante.
- No afirmes que una validación pasó si no se ejecutó en el commit declarado.
- No persistas nuevos datos del dominio antes de cerrar las condiciones arquitectónicas aplicables.
- Si la implementación requiere cambiar una decisión aprobada, detén ese cambio y solicita resolución de Arquitectura y autorización expresa del responsable del proyecto.

## Seguridad y operaciones

- No ejecutes operaciones destructivas ni alteres ramas remotas.
- No crees commits ni hagas push sin autorización explícita.
- No publiques instrucciones ni decisiones en nombre de Arquitectura.
- No envíes comunicaciones externas salvo autorización expresa.
