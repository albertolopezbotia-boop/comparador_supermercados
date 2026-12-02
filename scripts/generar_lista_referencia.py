"""Genera docs/poc/lista_referencia.csv: el artículo que elige el comparador por producto y tienda.

Sirve de referencia para comparar las APIs de proveedores con nuestros lectores (POC-03/04).
Usa las funciones del pipeline (consulta, emparejamiento, costes) y escribe SOLO el CSV: no
genera página, no escribe en salidas/ ni guarda totales de cesta en el histórico. La caché de
precios de %LOCALAPPDATA%\\comparador_super sí se reutiliza.

Uso (desde la raíz del repositorio):
    .venv\\Scripts\\python scripts\\generar_lista_referencia.py [--lista lista.ejemplo.csv]
        [--tiendas dia,condis,lidl,mercadona] [--salida docs/poc/lista_referencia.csv]
"""

import argparse
import csv
import sys
from contextlib import ExitStack
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

COLUMNAS = ["producto", "cantidad", "unidad", "seccion", "tienda", "encontrado", "articulo",
            "id_tienda", "formato", "precio_envase", "precio_unitario", "unidad_precio",
            "envases", "coste_linea", "en_oferta", "revisar", "fecha_precio"]
TIENDAS = ["dia", "condis", "lidl", "mercadona"]
UNIDAD_PRECIO = {"g": "€/kg", "ml": "€/l", "ud": "€/ud"}


def _num(x: float | None) -> str:
    return "" if x is None else f"{x:.2f}"


def _cantidad(p) -> str:
    v = p.cantidad.valor
    return str(int(v)) if float(v).is_integer() else f"{v:g}"


def _unidad_precio(a) -> str:
    if a.al_peso:
        return "€/kg"
    return UNIDAD_PRECIO.get(a.contenido.unidad, "") if a.contenido else ""


def filas_referencia(productos, tiendas, articulos_por, pesos, reglas_vida, calcular_coste,
                     candidatos, vida_util_para, fallidas=None, maximo=None) -> list[dict]:
    """Una fila por producto y tienda con el primer candidato del emparejamiento.

    `articulos_por[(tienda, producto)]` son los artículos de la búsqueda. Las funciones del
    pipeline se reciben como argumentos para probar sin importar el navegador.
    """
    fallidas = fallidas or {}
    filas = []
    for p in productos:
        vida = vida_util_para(p.seccion, None, p.producto, reglas_vida)
        for t in tiendas:
            base = {c: "" for c in COLUMNAS}
            base.update(producto=p.producto, cantidad=_cantidad(p), unidad=p.cantidad.unidad,
                        seccion=p.seccion, tienda=t, encontrado="no")
            if t in fallidas:
                base["revisar"] = "tienda fallida"
                filas.append(base)
                continue
            disponibles = [a for a in articulos_por.get((t, p.producto), []) if a.disponible]
            elegidos = candidatos(p, disponibles, maximo=maximo)
            if not elegidos:
                filas.append(base)
                continue
            a, _, revisar = elegidos[0]
            vida_a = vida_util_para(p.seccion, a.categoria, a.nombre, reglas_vida)
            coste = calcular_coste(p.cantidad, a, vida_a, pesos, p.unidad_lista)
            base.update(encontrado="si", articulo=a.nombre, id_tienda=a.id_tienda,
                        formato=a.formato, precio_envase=_num(a.precio),
                        precio_unitario=_num(a.precio_unidad_base),
                        unidad_precio=_unidad_precio(a), envases=coste.envases,
                        coste_linea=_num(coste.importe),
                        en_oferta="si" if a.en_oferta else "no",
                        revisar="si" if (revisar or coste.revisar) else "no",
                        fecha_precio=a.fecha[:10])
            filas.append(base)
    return filas


def escribir(filas: list[dict], ruta: Path) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNAS)
        w.writeheader()
        w.writerows(filas)


def main(argv=None) -> int:
    from comparador import proceso
    from comparador.almacen import Almacen
    from comparador.costes import cargar_vida_util, coste_semana, vida_util_para
    from comparador.emparejar import candidatos
    from comparador.lista import cargar_pesos, leer_lista
    from comparador.rutas import dir_datos
    from comparador.tiendas.base import Pausador, abrir_navegador, consultar

    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--lista", type=Path, default=RAIZ / "lista.ejemplo.csv")
    parser.add_argument("--tiendas", default=",".join(TIENDAS))
    parser.add_argument("--salida", type=Path, default=RAIZ / "docs" / "poc" / "lista_referencia.csv")
    args = parser.parse_args(argv)
    proceso.consola_tolerante()

    nombres = [n.strip() for n in args.tiendas.split(",") if n.strip()]
    ajustes = proceso.cargar_ajustes()
    pesos = cargar_pesos(proceso.DIR_CONFIG / "pesos_medios.csv")
    reglas_vida = cargar_vida_util(proceso.DIR_CONFIG / "vida_util.csv")
    productos = [p for p in leer_lista(args.lista, pesos) if p.comprar]
    buscado = proceso._sin_repetir([p.producto for p in productos])
    terminos = list(dict.fromkeys(buscado.values()))
    tiendas = proceso.crear_tiendas(nombres)

    datos = dir_datos()
    almacen = Almacen(datos / "comparador.sqlite")
    try:
        with ExitStack() as pila:
            contexto = pila.enter_context(abrir_navegador(datos / "perfil"))
            pausador = Pausador(ajustes.get("pausa_min", 1.5), ajustes.get("pausa_max", 3.0))
            consulta = consultar(tiendas, terminos, almacen, False, contexto,
                                 max_horas=ajustes.get("cache_precios_horas", 12),
                                 pausador=pausador,
                                 espera_verificacion_s=ajustes.get("espera_verificacion_s", 120),
                                 progreso=print)
    finally:
        almacen.cerrar()

    articulos_por = {(t, p.producto): consulta.articulos.get((t, buscado[p.producto]), [])
                     for p in productos for t in nombres}
    filas = filas_referencia(
        productos, nombres, articulos_por, pesos, reglas_vida,
        lambda cant, a, vida, pesos_, unidad: coste_semana(cant, a, vida, pesos_, unidad_lista=unidad),
        candidatos, vida_util_para, fallidas=consulta.fallidas,
        maximo=ajustes.get("maximo_candidatos"))
    escribir(filas, args.salida)
    for t in nombres:
        ok = sum(1 for f in filas if f["tienda"] == t and f["encontrado"] == "si")
        print(f"{t}: {ok}/{len(productos)} encontrados"
              + (f" (FALLIDA: {consulta.fallidas[t]})" if t in consulta.fallidas else ""))
    print(f"CSV: {args.salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
