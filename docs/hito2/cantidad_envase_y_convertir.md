# cantidad_envase (prototipo) y convertir (dominio estricto)

Decisión 3.1: conviven dos comportamientos y cada uno tiene sus pruebas. No se ha cambiado código de producción.

| Comportamiento | Dónde | Pruebas |
|---|---|---|
| Prototipo: `cantidad_envase` devuelve `None` y `coste_semana` marca `revisar` ante magnitudes incompatibles | `smart_shopping.domain.costes` | `tests/test_prototipo_cantidad_envase.py` (marker `prototipo`) |
| Dominio estricto: `convertir()` lanza `MagnitudIncompatible` (masa/volumen, recuento/masa sin `peso_pieza`, recuento/volumen) | `smart_shopping.domain.unidades` | `tests/test_cantidad_unidades.py` (sección 2) |

## Salida de pytest

```
$ .venv\Scripts\python -m pytest -v tests/test_prototipo_cantidad_envase.py
tests/test_prototipo_cantidad_envase.py::test_prototipo_cantidad_envase_devuelve_none_si_la_magnitud_no_coincide[g-contenido0] PASSED [ 33%]
tests/test_prototipo_cantidad_envase.py::test_prototipo_cantidad_envase_devuelve_none_si_la_magnitud_no_coincide[ml-contenido1] PASSED [ 66%]
tests/test_prototipo_cantidad_envase.py::test_prototipo_coste_semana_marca_revisar_ante_magnitudes_incompatibles PASSED [100%]
============================== 3 passed in 0.11s ==============================
```

```
$ .venv\Scripts\python -m pytest -v tests/test_cantidad_unidades.py -k "masa or recuento or peso_de_pieza or unidad_desconocida or magnitudes"
tests/test_cantidad_unidades.py::test_magnitudes PASSED                 
tests/test_cantidad_unidades.py::test_masa_y_volumen_no_se_convierten[g-ml] PASSED
tests/test_cantidad_unidades.py::test_masa_y_volumen_no_se_convierten[ml-g] PASSED
tests/test_cantidad_unidades.py::test_masa_y_volumen_no_se_convierten[kg-l] PASSED
tests/test_cantidad_unidades.py::test_masa_y_volumen_no_se_convierten[l-kg] PASSED
tests/test_cantidad_unidades.py::test_recuento_y_peso_exigen_transformacion_explicita[ud-g] PASSED
tests/test_cantidad_unidades.py::test_recuento_y_peso_exigen_transformacion_explicita[g-ud] PASSED
tests/test_cantidad_unidades.py::test_recuento_y_peso_exigen_transformacion_explicita[ud-kg] PASSED
tests/test_cantidad_unidades.py::test_recuento_a_masa_con_peso_de_pieza_explicito PASSED
tests/test_cantidad_unidades.py::test_recuento_y_volumen_nunca_se_convierten[ud-ml] PASSED
tests/test_cantidad_unidades.py::test_recuento_y_volumen_nunca_se_convierten[ml-ud] PASSED
tests/test_cantidad_unidades.py::test_peso_de_pieza_invalido[0] PASSED  
tests/test_cantidad_unidades.py::test_peso_de_pieza_invalido[-5] PASSED 
tests/test_cantidad_unidades.py::test_unidad_desconocida PASSED         
====================== 14 passed, 62 deselected in 0.13s ======================
```
