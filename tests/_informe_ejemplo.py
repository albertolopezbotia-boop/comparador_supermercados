"""Informe de ejemplo compartido por los tests de la página y del CSV."""

from comparador.cestas import Opcion, construir_cestas
from comparador.costes import Coste
from comparador.modelo import Articulo, Cantidad, ProductoLista
from comparador.salud.valorar import Valoracion
from comparador.web.generar import Informe


def articulo(tienda, nombre, precio, *, marca="Marca", formato="500 g", contenido=Cantidad(500, "g"),
             oferta=None, socio=None, fecha="2026-12-01", url="https://ejemplo.es/p"):
    return Articulo(
        tienda=tienda, id_tienda=nombre, nombre=nombre, marca=marca, formato=formato,
        contenido=contenido, al_peso=False, precio=precio, precio_unidad_base=precio * 2,
        en_oferta=oferta is not None, texto_oferta=oferta, precio_socio=socio,
        disponible=True, url=url, categoria=None, ean=None, fecha=fecha)


def opcion(pid, tienda, nombre, precio, puntuacion, nivel, motivos, *, tipo="normal",
           envases=1, aviso=None, revisar=False, preparacion=None, **kw):
    return Opcion(pid, tienda, articulo(tienda, nombre, precio, **kw), tipo,
                  Coste(envases, precio * envases, Cantidad(160, "g"), None, aviso, revisar),
                  Valoracion(puntuacion, nivel, motivos), preparacion)


def informe_ejemplo(nombre_hostil="Arroz integral") -> Informe:
    productos = [
        ProductoLista(1, "Arroz integral", Cantidad(340, "g"), "Despensa", None, True, ""),
        ProductoLista(2, "Hummus", Cantidad(2, "ud"), "Despensa", None, True, ""),
        ProductoLista(3, "Yogur natural", Cantidad(8, "ud"), "Lácteos", None, True, ""),
        ProductoLista(4, "Rabanitos", Cantidad(1, "ud"), "Verdura", None, True, ""),
        ProductoLista(5, "Aceite de oliva", Cantidad(355, "ml"), "Despensa", None, False, ""),
    ]
    opciones = [
        opcion(1, "dia", nombre_hostil, 1.89, 10, "verde", ["Solo arroz integral."], formato="1 kg"),
        opcion(1, "condis", "Arroz Condis", 1.29, 10, "verde", ["Solo arroz integral."],
               fecha="2026-11-22"),
        opcion(2, "dia", "Hummus clásico", 2.90, 3, "rojo", ["Lleva conservante E-202."],
               envases=2, aviso="Oferta no interpretada", revisar=True, oferta="2a unidad"),
        opcion(2, "condis", "Hummus Condis", 3.78, 6, "ambar", ["Lleva aroma."], envases=2),
        opcion(3, "dia", "Leche + yogur", 1.15, 10, "verde", ["Solo leche."], tipo="casera",
               preparacion="Dejar reposar 8 h."),
        opcion(2, "lidl", "Hummus Lidl", 2.98, None, "sin_datos", [], envases=2, socio=1.29),
        opcion(1, "lidl", "Arroz Lidl", 1.10, 10, "verde", ["Solo arroz integral."]),
    ]
    cestas = construir_cestas(productos, opciones, {"lidl"})
    return Informe(
        fecha="2026-12-01", tiendas=["dia", "condis", "lidl"],
        fallidas={"condis": "no respondió"}, productos=productos[:4], opciones=opciones,
        cestas=cestas, no_encontrados=[4], basicos=[productos[4]],
        articulos_antiguos={("condis", "Arroz Condis"), ("dia", "Hummus clásico")})
