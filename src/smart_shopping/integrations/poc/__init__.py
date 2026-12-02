"""CÓDIGO DE PoC del Hito 0 (no es un adaptador de producción).

Sirve para medir, con cuentas gratuitas y un gasto de 0 €, qué devuelven ReefAPI y
Superfudis. Reglas: la clave solo se lee de una variable de entorno y viaja en cabecera;
no se persisten respuestas reales (solo un resumen sin datos de producto); el gasto lo
limita un contador persistente fuera del repo. Los formatos de respuesta están «por
validar» hasta la primera ejecución real.
"""
