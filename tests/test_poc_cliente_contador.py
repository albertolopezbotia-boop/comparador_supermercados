"""PoC Hito 0: cliente HTTP con transporte falso y contador persistente (sin red)."""

import json
import logging

import pytest

from smart_shopping.integrations.contrato import (
    LimiteExcedido, NoDisponible, RespuestaInvalida, TiempoAgotado,
)
from smart_shopping.integrations.poc.cliente_http import (
    ClienteHttp, Peticion, Respuesta, redactar_cabeceras,
)
from smart_shopping.integrations.poc.contador import ContadorPersistente

CLAVE = "clave-SECRETA-0123456789"


def _cliente(transporte, clave=CLAVE):
    return ClienteHttp("https://api.ejemplo.test", transporte, clave=clave)


def _ok(cuerpo=None):
    return lambda p: Respuesta(200, json.dumps(cuerpo or {"ok": True}).encode())


def test_la_clave_va_en_cabecera_y_no_en_la_url():
    vistas = []

    def transporte(p):
        vistas.append(p)
        return Respuesta(200, b"{}")

    _cliente(transporte).get_json("/v1/buscar", {"q": "leche", "postal_code": "08830"})
    p = vistas[0]
    assert p.cabeceras["x-api-key"] == CLAVE
    assert CLAVE not in p.url
    assert "postal_code=08830" in p.url


def test_clave_no_aparece_en_repr_de_cliente_ni_peticion():
    vistas = []
    c = _cliente(lambda p: vistas.append(p) or Respuesta(200, b"{}"))
    c.get_json("/x", {})
    assert CLAVE not in repr(c) and CLAVE not in str(c)
    assert CLAVE not in repr(vistas[0]) and CLAVE not in str(vistas[0])
    assert redactar_cabeceras({"x-api-key": CLAVE, "Accept": "a"}) == {
        "x-api-key": "***", "Accept": "a"}


@pytest.mark.parametrize("estado,error", [
    (401, NoDisponible), (403, NoDisponible), (429, LimiteExcedido),
    (500, NoDisponible), (503, NoDisponible)])
def test_errores_http_se_mapean_al_contrato(estado, error, caplog):
    caplog.set_level(logging.DEBUG)
    c = _cliente(lambda p: Respuesta(estado, f"error {CLAVE}".encode()))
    with pytest.raises(error) as ei:
        c.get_json("/x", {})
    assert CLAVE not in str(ei.value) and CLAVE not in repr(ei.value)
    assert CLAVE not in caplog.text


def test_timeout_se_mapea_a_tiempo_agotado():
    def transporte(p):
        raise TimeoutError(f"agotado {CLAVE}")

    with pytest.raises(TiempoAgotado) as ei:
        _cliente(transporte).get_json("/x", {})
    assert CLAVE not in str(ei.value)
    assert ei.value.__cause__ is None and ei.value.__suppress_context__


def test_excepcion_inesperada_del_transporte_no_filtra_la_clave():
    def transporte(p):
        raise RuntimeError(f"boom {CLAVE}")

    with pytest.raises(NoDisponible) as ei:
        _cliente(transporte).get_json("/x", {})
    assert CLAVE not in str(ei.value)
    assert ei.value.__cause__ is None


def test_json_invalido_es_respuesta_invalida():
    with pytest.raises(RespuestaInvalida):
        _cliente(lambda p: Respuesta(200, b"<html>")).get_json("/x", {})


def test_post_json_envia_cuerpo_y_sin_clave_si_no_hay():
    vistas = []
    c = ClienteHttp("https://api.ejemplo.test", lambda p: vistas.append(p) or Respuesta(200, b"{}"))
    c.post_json("/c", {"a": 1})
    assert vistas[0].metodo == "POST" and json.loads(vistas[0].cuerpo) == {"a": 1}
    assert "x-api-key" not in vistas[0].cabeceras


# --- contador ---

def test_contador_para_en_el_limite_sin_pasarse_por_uno(tmp_path):
    c = ContadorPersistente(tmp_path / "c.json", limite=5, unidad="creditos")
    c.reservar(3)
    c.reservar(2)
    with pytest.raises(LimiteExcedido):
        c.reservar(1)
    assert c.consumido == 5


def test_contador_no_reserva_si_el_coste_superaria_el_limite(tmp_path):
    c = ContadorPersistente(tmp_path / "c.json", limite=5, unidad="creditos")
    c.reservar(3)
    with pytest.raises(LimiteExcedido):
        c.reservar(3)
    c.reservar(2)  # sigue cabiendo lo que queda
    assert c.consumido == 5


def test_contador_persiste_entre_ejecuciones(tmp_path):
    ruta = tmp_path / "c.json"
    ContadorPersistente(ruta, limite=4, unidad="peticiones").reservar(3)
    otro = ContadorPersistente(ruta, limite=4, unidad="peticiones")
    otro.reservar(1)
    with pytest.raises(LimiteExcedido):
        ContadorPersistente(ruta, limite=4, unidad="peticiones").reservar(1)


def test_contador_sublimite_por_grupo(tmp_path):
    c = ContadorPersistente(tmp_path / "c.json", limite=80, unidad="creditos",
                            sublimites={"lidl": 10})
    c.reservar(10, grupo="lidl")
    with pytest.raises(LimiteExcedido):
        c.reservar(1, grupo="lidl")
    c.reservar(1, grupo="mercadona")


def test_contador_corrupto_se_considera_agotado(tmp_path):
    ruta = tmp_path / "c.json"
    ruta.write_text("{no es json", encoding="utf-8")
    with pytest.raises(LimiteExcedido):
        ContadorPersistente(ruta, limite=80, unidad="creditos").reservar(1)


def test_contador_corregir_sube_el_gasto_nunca_lo_baja(tmp_path):
    c = ContadorPersistente(tmp_path / "c.json", limite=80, unidad="creditos")
    c.reservar(1, grupo="alcampo")
    c.corregir(reservado=1, real=3, grupo="alcampo")
    assert c.consumido == 3
    c.corregir(reservado=3, real=1, grupo="alcampo")
    assert c.consumido == 3


def test_contador_solo_guarda_cifras(tmp_path):
    ruta = tmp_path / "c.json"
    ContadorPersistente(ruta, limite=80, unidad="creditos").reservar(2, grupo="lidl")
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    assert set(datos) == {"unidad", "limite_operativo", "consumido", "por_grupo", "actualizado"}
