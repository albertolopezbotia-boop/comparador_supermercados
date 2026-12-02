"""La salida por consola no debe fallar con codificaciones antiguas (cp1252, cp850)."""

import io
import sys

from comparador import proceso, semanal


def _consola(monkeypatch, codificacion):
    crudo = io.BytesIO()
    envoltorio = io.TextIOWrapper(crudo, encoding=codificacion, errors="strict")
    monkeypatch.setattr(sys, "stdout", envoltorio)
    monkeypatch.setattr(sys, "stderr", envoltorio)
    return envoltorio, crudo


def test_sin_preparar_cp1252_falla_con_el_menos_tipografico(monkeypatch):
    envoltorio, _ = _consola(monkeypatch, "cp1252")
    try:
        print("Tomate −12 %")
        envoltorio.flush()
        assert False, "cp1252 debería fallar con U+2212"
    except UnicodeEncodeError:
        pass


def test_consola_tolerante_no_lanza_con_cp1252_ni_cp850(monkeypatch):
    for codificacion in ("cp1252", "cp850"):
        envoltorio, crudo = _consola(monkeypatch, codificacion)
        proceso.consola_tolerante()
        print("Tomate −12 % → €")
        envoltorio.flush()
        assert crudo.getvalue()  # algo se ha escrito


def test_consola_tolerante_ignora_flujos_sin_reconfigure(monkeypatch):
    class Plano:
        def write(self, t):
            return len(t)
    monkeypatch.setattr(sys, "stdout", Plano())
    proceso.consola_tolerante()  # no lanza


def test_main_y_tarea_semanal_preparan_la_consola(monkeypatch):
    llamadas = []
    monkeypatch.setattr(proceso, "consola_tolerante", lambda: llamadas.append("p"))
    proceso.main(["--tiendas", "no_existe", "--sin-abrir"])
    semanal.main(["--tiendas", "no_existe"])
    assert llamadas.count("p") >= 2
