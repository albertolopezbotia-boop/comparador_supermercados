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
