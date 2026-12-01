from pathlib import Path

from tests.fixtures.limpiar import limpiar_html, valores_sin_limpiar

RAIZ = Path(__file__).parent / "fixtures"


def test_limpiar_html_redacta_claves_sensibles():
    s = ('{"cart_id":"abc-1","session_id":"xyz","ak.ak":"Zm9v+/=","ak.rid":"9ff0",'
         '"ak.t":"1796","ak.cport":62912,"otro":"visible"} Cookie: _abck=ABC123~0; bm_sz=Q1; x=1')
    r = limpiar_html(s)
    assert '"cart_id":"REDACTED"' in r and '"session_id":"REDACTED"' in r
    assert '"ak.ak":""' in r and '"ak.cport":""' in r and '"ak.t":""' in r
    assert "_abck=REDACTED" in r and "bm_sz=REDACTED" in r
    assert '"otro":"visible"' in r and "abc-1" not in r and "62912" not in r
    assert valores_sin_limpiar(r) == []


def test_ningun_fixture_conserva_identificadores():
    ficheros = [f for f in RAIZ.rglob("*") if f.is_file() and f.suffix in {".html", ".json"}]
    assert ficheros
    for f in ficheros:
        assert valores_sin_limpiar(f.read_text(encoding="utf-8")) == [], f


def test_recortar_html_conserva_solo_las_casillas_con_datos():
    import html as h
    import json as j

    from tests.fixtures.limpiar import PATRON_CASILLA, recortar_html

    def casilla(n):
        datos = {"fullTitle": f"P{n}", "hashParams": "x", "regionsV2": {"1": "a"}, "price": {"price": 1.5}}
        return ('<div class="odsc-tile" data-v-1="" data-grid-data="%s" data-type="sereca">'
                '<img src="grande.png"></div>' % h.escape(j.dumps(datos), quote=True))

    texto = ("<html><head><title>Resultados</title><style>.a{}</style></head><body><script>x()</script>"
             + casilla(1) + casilla(2) + "</body></html>")
    r = recortar_html(texto, [PATRON_CASILLA])
    assert "<style>" not in r and "<script>" not in r and "grande.png" not in r
    assert "<title>Resultados</title>" in r
    datos = [j.loads(h.unescape(m)) for m in __import__("re").findall(r'data-grid-data="([^"]*)"', r)]
    assert [d["fullTitle"] for d in datos] == ["P1", "P2"]
    assert all("hashParams" not in d and d["price"] == {"price": 1.5} for d in datos)
    assert "regionsV2" in datos[0] and "regionsV2" not in datos[1]


def test_podar_json_busqueda_quita_analitica():
    import json as j

    from tests.fixtures.limpiar import podar_json_busqueda

    crudo = j.dumps({"numFound": 1, "xPayload": {"a": 1}, "items": [
        {"code": "1", "tracking": {"p": 1}, "xPayload": {"s": "z"},
         "gridbox": {"data": {"fullTitle": "T", "searchHubClicks": "c", "price": {"price": 2}}}}]})
    r = j.loads(podar_json_busqueda(crudo))
    assert r == {"numFound": 1, "items": [{"code": "1", "gridbox": {"data": {"fullTitle": "T", "price": {"price": 2}}}}]}
