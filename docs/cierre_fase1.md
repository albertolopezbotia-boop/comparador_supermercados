# Cierre de la fase 1 — 01/12/2026

## Qué funciona

- `.venv\Scripts\python -m comparador` (ver README) consulta Dia, Condis y Lidl (solo ofertas) y genera:
  - `salidas/comparador_AAAA-MM-DD.html`
  - `salidas/resultado_AAAA-MM-DD.csv`
- La página tiene el aspecto del boceto v2:
  - **Cestas**: tres cestas para elegir (Dia + Condis, solo Dia, solo Condis), cada una en versión más sana o más barata.
  - **Productos**: tarjetas cara a cara con filtros.
  - **Lista**: lista de la compra editable. Se puede quitar, cambiar por otra opción (incluidas TM7 y casera) y cambiar unidades, con recálculo al momento.
  - **Lidl**: ofertas de la semana.
- Valoración por ingredientes con su motivo, sin Nutri-Score. Penaliza azúcares añadidos, aceites refinados, aditivos y harina refinada cuando el producto es integral.
- Ofertas por unidades: solo se aplican si la cantidad de la semana cumple la condición o si lo que sobra se consume antes de caducar.
- Si una tienda falla, el resto sigue y se usa su último precio marcado como antiguo. Las verificaciones anti-robot se esperan para que las resuelva Alberto, nunca se saltan.

## Cifras de la prueba real (lista completa, 71 productos para comprar)

- Primera ejecución: 5 min 18 s.
- Con caché: 17 s. El criterio era menos de 10 min.
- Refrescándolo todo (todas las fichas desde la web): 10 min 23 s. Solo hace falta con `--refrescar`.
- Precios verificados a mano en las webs: 10 de 10 coinciden (`docs/verificacion_2026-12-01.md`).
- Tests: 641 pasan.
- Sin encontrar (6):
  - Rabanitos y semillas de calabaza: probablemente las tiendas no los tienen.
  - Merluza o dorada, mozzarella para gratinar, cuscús integral y harina de avena de chocolate: hay que afinar la búsqueda o el emparejamiento (fase 1.1).

## Decisiones que tomé por ti (revísalas)

**Repositorio y proceso**
1. Git en esta carpeta, rama `fase-1`, con autor «Alberto <alberto@localhost>» para no publicar tu email. Antes de subir a GitHub hay que poner el que quieras.
2. Reescribí dos commits sin subir para que no quedaran en el historial identificadores de sesión de Dia ni 12 MB de páginas de Lidl. Hay un script que limpia las páginas de ejemplo y un test que lo vigila.
3. Algunas tareas grandes las partí en piezas y siempre usé Sonnet, como pediste.

**Tiendas**
4. Solo se lee la primera página de resultados de cada búsqueda (30 artículos).
5. «Al peso» solo cuando el nombre no trae peso. Si lo trae («800 g aprox.», «granel 900 g»), es un envase a su precio.
6. Las fichas se leen solo de los 3 mejores candidatos por producto y tienda. En Lidl, solo del más barato.
7. Pausas de 1,5 a 3 s por tienda, solapadas entre tiendas. Si una tienda falla 3 veces seguidas o se cierra el navegador, pasa a «fallida».
8. Si una tienda no devuelve nada, se reintenta con un término más simple (como mucho 2 veces) y se separan los «A o B».

**Emparejamiento**
9. El emparejamiento funciona por palabras: singular y plural, palabra principal obligatoria, conectores («arroz con leche» no es «leche»), palabras que excluyen, tipo de producto al inicio y categoría de la tienda. Todo se ajusta en `config/sinonimos.yaml`.
10. «Plátano muy maduro» pasó a «Plátano», con la nota «muy maduro (bizcocho)».
11. «Plátanos de Canarias» o «Naranjas de zumo» se aceptan, pero marcados para revisar.

**Valoración**
12. Open Food Facts solo se usa si el nombre coincide de verdad.
13. La harina refinada solo penaliza en productos integrales.
14. «Sin X» solo niega X y lo que venga seguido si también es una alegación genérica.

**Costes y cestas**
15. El yogur casero prorratea el yogur iniciador.
16. La vida útil se calcula por la palabra más concreta (fresco, congelado, UHT…).
17. Si en la lista pones unidades y la tienda vende por peso sin decir cuántas piezas trae, cuenta 1 envase y lo marca para revisar.

**Página**
18. Solo se enlazan direcciones http/https y el CSV no ejecuta fórmulas.
19. Los precios antiguos se marcan por artículo.
20. Los cambios en la lista se guardan en tu navegador.

## Pendiente para la fase 1.1 (lo haré yo)

- Los 4 productos sin encontrar por búsqueda o emparejamiento. El emparejamiento todavía exige las dos palabras de «Merluza o dorada».
- Ordenar por precio unitario cuando una tienda mezcla unidades (huevos mal etiquetados).
- La avena en Condis devuelve productos dietéticos.
- «Congelado» excluye también la fruta congelada.
- Revisar caracteres raros en algunos nombres guardados.
- Varios detalles menores anotados en el registro.

## Lo que necesito de ti

- **GitHub (T19)**:
  - Crea el repositorio privado, o instala `gh` e inicia sesión.
  - Dime con qué nombre y email firmar los commits.
  - Dime si `lista.csv` (tu lista) se sube o se queda solo en tu PC.
  - No subiré nada sin tu sí.
