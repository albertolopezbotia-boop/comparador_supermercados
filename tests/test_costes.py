from pathlib import Path

import pytest

from comparador.costes import cargar_vida_util, coste_semana, vida_util_para
from comparador.modelo import Articulo, Cantidad
from comparador.ofertas import parsear_oferta

RAIZ = Path(__file__).resolve().parent.parent


def art(nombre="Producto", contenido=Cantidad(1000, "ml"), precio=2.75, al_peso=False,
        oferta=None, formato=""):
    return Articulo(
        tienda="dia", id_tienda="1", nombre=nombre, marca=None, formato=formato,
        contenido=contenido, al_peso=al_peso, precio=precio, precio_unidad_base=None,
        en_oferta=oferta is not None, texto_oferta=oferta, precio_socio=None,
        disponible=True, url="", categoria=None, ean=None, fecha="2026-12-01",
    )


def test_medio_litro_en_envase_de_un_litro():
    c = coste_semana(Cantidad(500, "ml"), art(), 2, {})
    assert (c.envases, c.importe, c.sobra) == (1, 2.75, Cantidad(500, "ml"))
    assert not c.revisar


def test_al_peso_redondea_a_centimos():
    a = art(contenido=None, precio=2.39, al_peso=True)
    c = coste_semana(Cantidad(1500, "g"), a, 1, {})
    assert c.importe == 3.59


def test_22_huevos_pack_de_12():
    a = art("Huevos", Cantidad(12, "ud"), 3.0)
    c = coste_semana(Cantidad(22, "ud"), a, 3, {})
    assert c.envases == 2 and c.importe == 6.0 and c.sobra == Cantidad(2, "ud")


def test_unidades_contra_pack_en_gramos_usa_numero_de_piezas():
    a = art("Yogur natural pack 4 x 125 g", Cantidad(500, "g"), 1.2)
    c = coste_semana(Cantidad(8, "ud"), a, 2, {})
    assert c.envases == 2 and not c.revisar


@pytest.mark.parametrize("nombre,piezas", [("Huevos 12 unidades", 12), ("Huevos docena", 12)])
def test_piezas_por_unidades_o_docena(nombre, piezas):
    a = art(nombre, Cantidad(700, "g"), 3.0)
    assert coste_semana(Cantidad(24, "ud"), a, 3, {}).envases == 24 // piezas


def test_bote_en_ud_contra_gramos_un_ud_es_un_envase():
    a = art("Garbanzos cocidos", Cantidad(400, "g"), 0.9)
    c = coste_semana(Cantidad(2, "ud"), a, 26, {}, unidad_lista="bote")
    assert c.envases == 2 and c.importe == 1.8 and not c.revisar and c.aviso is None


@pytest.mark.parametrize("palabra", ["ud", "pieza", "barra", ""])
def test_unidad_no_envase_contra_gramos_pide_revisar(palabra):
    a = art("Pan integral 400 g", Cantidad(400, "g"), 1.5)
    c = coste_semana(Cantidad(2, "ud"), a, 0, {}, unidad_lista=palabra)
    assert c.envases == 2 and c.revisar and c.aviso == "1 unidad = 1 envase, revisar"


@pytest.mark.parametrize("nombre", ["Cerveza 1,5 L x 6", "Agua pack 6 botellas"])
def test_piezas_en_formatos_con_multiplicador(nombre):
    a = art(nombre, Cantidad(9000, "ml"), 4.0)
    c = coste_semana(Cantidad(12, "ud"), a, 3, {}, unidad_lista="ud")
    assert c.envases == 2 and not c.revisar


def test_descuento_mayor_que_el_precio():
    a = art("Aceite", Cantidad(1000, "ml"), 0.8, oferta="Dto 1.00€ en la unidad")
    c = coste_semana(Cantidad(1000, "ml"), a, 26, {})
    assert c.importe == 0.0 and c.revisar and c.oferta_aplicada is None and c.aviso


def test_gramatica_de_semanas_y_sin_texto_de_compra_extra():
    a = art("Arroz", Cantidad(1000, "g"), 2.0, oferta="2x1")
    c = coste_semana(Cantidad(1000, "g"), a, 26, {})  # compra 2, dura 2 semanas
    assert "te duran 2 semanas" in c.aviso
    c = coste_semana(Cantidad(2000, "g"), a, 26, {})  # ya necesita 2: nada de más
    assert c.aviso == "2x1: ahorras 2,00 €"
    a = art("Arroz", Cantidad(1000, "g"), 2.0, oferta="Segunda Unidad 50%")
    c = coste_semana(Cantidad(500, "g"), a, 26, {})  # compra 2, dura 4 semanas
    assert "te duran 4 semanas" in c.aviso
    c = coste_semana(Cantidad(2000, "g"), art("Arroz", Cantidad(1000, "g"), 2.0, oferta="3x2"), 26, {})
    assert c.envases == 3 and "te dura" in c.aviso


def test_envase_no_interpretable_revisar():
    c = coste_semana(Cantidad(300, "g"), art(contenido=None), 1, {})
    assert c.envases == 1 and c.revisar and c.importe == 2.75


def test_unidades_distintas_sin_solucion_revisar():
    c = coste_semana(Cantidad(300, "g"), art(contenido=Cantidad(1000, "ml")), 1, {})
    assert c.envases == 1 and c.revisar


def test_peso_medio_convierte_piezas_a_gramos():
    a = art("Plátano de Canarias", Cantidad(5, "ud"), 2.0)
    c = coste_semana(Cantidad(900, "g"), a, 1, {"plátano": 180})
    assert c.envases == 1 and not c.revisar


def test_3x2_en_arroz_se_aplica_con_aviso_de_duracion():
    a = art("Arroz integral", Cantidad(1000, "g"), 2.0, oferta="3x2")
    c = coste_semana(Cantidad(340, "g"), a, 26, {})
    assert c.envases == 3 and c.importe == 4.0
    assert c.oferta_aplicada == "3x2"
    assert "te duran 8,8 semanas" in c.aviso and "ahorras 2,00 €" in c.aviso


def test_segunda_unidad_en_arandanos_no_se_aplica():
    a = art("Arándanos", Cantidad(125, "g"), 2.95, oferta="Segunda Unidad 50%")
    c = coste_semana(Cantidad(125, "g"), a, 1, {})
    assert c.envases == 1 and c.importe == 2.95 and c.oferta_aplicada is None
    assert "no aplicada" in c.aviso


def test_oferta_ya_alcanzada_por_la_necesidad():
    a = art("Arándanos", Cantidad(125, "g"), 2.0, oferta="Segunda Unidad 50%")
    c = coste_semana(Cantidad(250, "g"), a, 1, {})
    assert c.envases == 2 and c.importe == 3.0 and c.oferta_aplicada


def test_descuento_directo_en_cada_unidad():
    a = art("Aceite", Cantidad(1000, "ml"), 5.0, oferta="Dto 1.00€ en la unidad")
    c = coste_semana(Cantidad(2000, "ml"), a, 26, {})
    assert c.importe == 8.0 and c.oferta_aplicada


@pytest.mark.parametrize("texto", ["-25% Bajada permanente", "Antes 2,95 €", "-4%"])
def test_oferta_informativa_no_se_vuelve_a_aplicar(texto):
    c = coste_semana(Cantidad(500, "ml"), art(oferta=texto), 2, {})
    assert c.importe == 2.75 and c.oferta_aplicada is None and c.aviso is None


def test_novedad_no_es_oferta():
    assert parsear_oferta("Novedad") is None
    c = coste_semana(Cantidad(500, "ml"), art(oferta="Novedad"), 2, {})
    assert c.aviso is None


def test_oferta_ininterpretable_da_aviso():
    c = coste_semana(Cantidad(500, "ml"), art(oferta="Lleva el tercero a mitad"), 2, {})
    assert c.importe == 2.75 and c.oferta_aplicada is None and "Lleva el tercero" in c.aviso


@pytest.mark.parametrize("texto,tipo,unidades,pago", [
    ("Segunda Unidad 50%", "multiunidad", 2, 1.5),
    ("Segunda Unidad 70%", "multiunidad", 2, 1.3),
    ("2ªu 50%,prod.-valor", "multiunidad", 2, 1.5),
    ("3x2", "multiunidad", 3, 2),
    ("2x1", "multiunidad", 2, 1),
])
def test_parsear_multiunidad(texto, tipo, unidades, pago):
    o = parsear_oferta(texto)
    assert (o.tipo, o.unidades) == (tipo, unidades) and o.pago == pytest.approx(pago)


@pytest.mark.parametrize("seccion,nombre,semanas", [
    ("Despensa", "Pasta fresca rellena", 1),
    ("Despensa", "Pasta seca", 26),
    ("Postres", "Arroz con leche", 2),
    ("Lácteos", "Yogur congelado", 12),
    ("Verdura y fruta", "Verdura congelada", 12),
    ("Leche, huevos y mantequilla", "Leche entera UHT", 12),
    ("Lácteos", "Leche entera UHT", 12),
    ("Lácteos", "Leche entera", 12),
    ("Lácteos", "Bebida de coco", 12),
    ("Lácteos", "Natillas de vainilla", 2),
    ("Carne, pescado y huevos", "Pechuga de pollo refrigerada", 1),
    ("Leche, huevos y mantequilla", "Mantequilla", 3),
])
@pytest.mark.prototipo  # lee config/vida_util.csv real
def test_vida_util_por_raiz_y_prioridad(seccion, nombre, semanas):
    tabla = cargar_vida_util(RAIZ / "config" / "vida_util.csv")
    assert vida_util_para(seccion, None, nombre, tabla) == semanas


@pytest.mark.prototipo  # lee config/vida_util.csv real
def test_vida_util_por_palabras():
    tabla = cargar_vida_util(RAIZ / "config" / "vida_util.csv")
    assert vida_util_para("Verdura y fruta", None, "Arándanos", tabla) == 1
    assert vida_util_para("Carne, pescado y huevos", None, "Huevos", tabla) == 3
    assert vida_util_para("Carne, pescado y huevos", None, "Salmón", tabla) == 0
    assert vida_util_para("Despensa", None, "Arroz integral", tabla) == 26
    assert vida_util_para("Lácteos", None, "Yogur natural", tabla) == 2
    assert vida_util_para("Otra", None, "Cosa", tabla) == 1
