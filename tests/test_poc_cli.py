"""CLI de la PoC (scripts/poc_proveedores.py): plan, modo en seco, clave, límites y resumen."""

import json
import logging
from pathlib import Path

import pytest

from smart_shopping.integrations.poc import cli
from smart_shopping.integrations.poc.cliente_http import Respuesta
from smart_shopping.integrations.poc.plan import (
    plan_reefapi, plan_superfudis, productos_referencia, resumen_plan,
)

CLAVE = "clave-SECRETA-0123456789"
RAIZ = Path(__file__).resolve().parents[1]
CSV = RAIZ / "docs" / "poc" / "lista_referencia.csv"


def _transporte_explota(p):
    raise AssertionError("no debe haber red")


def _ejecutar(args, tmp_path, transporte, entorno=None):
    entorno = {"LOCALAPPDATA": str(tmp_path / "local")} | (entorno or {})
    salida = []
    codigo = cli.principal(args, entorno=entorno, transporte=transporte,
                           dormir=lambda s: None, imprimir=salida.append)
    return codigo, "\n".join(salida)


def test_plan_reefapi_es_74_creditos_dentro_del_limite():
    prods = productos_referencia(CSV)
    assert len(prods) == 23
    r = resumen_plan(plan_reefapi(prods))
    assert r["peticiones"] == 23 + 1 + 5 + 10 + 3 + 10 + 2
    assert r["creditos_por_grupo"] == {"mercadona": 29, "alcampo": 33, "lidl": 12}
    assert r["creditos"] == 74


def test_plan_superfudis_son_3_peticiones():
    r = resumen_plan(plan_superfudis(productos_referencia(CSV)))
    assert r["peticiones"] == 3 and r["creditos"] == 3


def test_en_seco_es_el_modo_por_defecto_y_no_llama_ni_lee_la_clave(tmp_path):
    codigo, texto = _ejecutar(["--proveedor", "reefapi"], tmp_path, _transporte_explota)
    assert codigo == 0 and "en seco" in texto.lower() and "74" in texto
    assert not (tmp_path / "local").exists()


def test_en_seco_explicito_tampoco_llama(tmp_path):
    codigo, _ = _ejecutar(["--proveedor", "superfudis", "--en-seco"], tmp_path, _transporte_explota)
    assert codigo == 0


def test_ejecutar_y_en_seco_a_la_vez_es_error(tmp_path):
    codigo, _ = _ejecutar(["--proveedor", "reefapi", "--en-seco", "--ejecutar"],
                          tmp_path, _transporte_explota)
    assert codigo == 2


def test_sin_clave_no_ejecuta(tmp_path):
    codigo, texto = _ejecutar(["--proveedor", "reefapi", "--ejecutar"], tmp_path,
                              _transporte_explota)
    assert codigo == 2 and "REEFAPI_API_KEY" in texto


def test_superfudis_desactivado_por_defecto(tmp_path):
    codigo, texto = _ejecutar(["--proveedor", "superfudis", "--ejecutar"], tmp_path,
                              _transporte_explota)
    assert codigo == 2 and "--activar-superfudis" in texto


def test_limite_por_encima_del_operativo_se_rechaza(tmp_path):
    codigo, _ = _ejecutar(["--proveedor", "reefapi", "--limite", "81"], tmp_path,
                          _transporte_explota)
    assert codigo == 2


def test_salida_dentro_del_repo_se_rechaza(tmp_path):
    codigo, _ = _ejecutar(["--proveedor", "reefapi", "--salida", str(RAIZ / "r.json")],
                          tmp_path, _transporte_explota)
    assert codigo == 2


def _transporte_mercadona(llamadas):
    def t(p):
        llamadas.append(p)
        assert p.cabeceras["x-api-key"] == CLAVE and CLAVE not in p.url
        return Respuesta(200, json.dumps({
            "postal_code": "08830",
            "results": [{"id": "S-1", "name": "Sintético", "price": 1.0, "ean": "00000000"}],
            "meta": {"credits": {"charged": 1}}}).encode())
    return t


def test_ejecucion_limitada_escribe_resumen_sin_datos_de_producto(tmp_path, caplog):
    caplog.set_level(logging.DEBUG)
    llamadas = []
    salida = tmp_path / "res" / "resumen.json"
    codigo, texto = _ejecutar(
        ["--proveedor", "reefapi", "--ejecutar", "--tiendas", "mercadona", "--limite", "4",
         "--salida", str(salida)], tmp_path, _transporte_mercadona(llamadas),
        {"REEFAPI_API_KEY": CLAVE})
    assert codigo == 0
    assert len(llamadas) == 4  # 1 lookup + 3 búsquedas
    crudo = salida.read_text(encoding="utf-8")
    res = json.loads(crudo)
    assert res["consultas"] == 4 and res["creditos"] == 4
    assert res["por_tienda"]["mercadona"]["con_ean"] >= 1
    assert res["zona"]["respetada"]["mercadona"] is True
    assert res["detenido_por"] == "limite_ejecucion"
    for secreto in ("Sintético", "S-1", "00000000", CLAVE):
        assert secreto not in crudo and secreto not in texto
    assert CLAVE not in caplog.text
    contador = json.loads((tmp_path / "local" / "comparador_super" / "poc"
                           / "contador_reefapi.json").read_text(encoding="utf-8"))
    assert contador["consumido"] == 4


def test_contador_persistido_para_la_segunda_ejecucion(tmp_path):
    llamadas = []
    base = ["--proveedor", "reefapi", "--ejecutar", "--tiendas", "lidl",
            "--salida", str(tmp_path / "r.json")]
    env = {"REEFAPI_API_KEY": CLAVE}
    # Lidl tiene sublímite 10: la 1ª ejecución gasta 10 y la 2ª ya no puede enviar nada.
    _ejecutar(base, tmp_path, _transporte_mercadona(llamadas), env)
    n = len(llamadas)
    codigo, _ = _ejecutar(base, tmp_path, _transporte_mercadona(llamadas), env)
    assert len(llamadas) == n
    assert json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))["detenido_por"] == "limite_operativo"


def test_error_401_detiene_y_se_resume(tmp_path):
    llamadas = []

    def t(p):
        llamadas.append(p)
        return Respuesta(401, b"no")

    codigo, _ = _ejecutar(["--proveedor", "reefapi", "--ejecutar", "--tiendas", "mercadona",
                           "--salida", str(tmp_path / "r.json")], tmp_path, t,
                          {"REEFAPI_API_KEY": CLAVE})
    res = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert codigo == 1 and len(llamadas) == 1
    assert res["errores"] == {"NoDisponible": 1} and res["detenido_por"] == "error_fatal"


def test_pausa_entre_peticiones(tmp_path):
    pausas = []
    entorno = {"LOCALAPPDATA": str(tmp_path / "local"), "REEFAPI_API_KEY": CLAVE}
    cli.principal(["--proveedor", "reefapi", "--ejecutar", "--tiendas", "mercadona",
                   "--limite", "3", "--salida", str(tmp_path / "r.json")],
                  entorno=entorno, transporte=_transporte_mercadona([]),
                  dormir=pausas.append, imprimir=lambda s: None)
    assert len(pausas) == 2 and all(p >= 1 for p in pausas)


def test_superfudis_activado_respeta_pausa_de_25s(tmp_path):
    pausas, llamadas = [], []

    def t(p):
        llamadas.append(p)
        return Respuesta(200, json.dumps({"products": [
            {"id": "1", "name": "Sintético", "store": "dia", "price": 1}]}).encode())

    cli.principal(["--proveedor", "superfudis", "--ejecutar", "--activar-superfudis",
                   "--salida", str(tmp_path / "r.json")],
                  entorno={"LOCALAPPDATA": str(tmp_path / "local")}, transporte=t,
                  dormir=pausas.append, imprimir=lambda s: None)
    assert len(llamadas) == 3 and pausas == [25, 25]
    assert llamadas[0].metodo == "POST"
