"""Tarea semanal: mensaje del aviso, log con rotación, código de salida y aviso inyectable."""

import subprocess
from dataclasses import replace
from pathlib import Path

from comparador import proceso, semanal
from comparador.alertas import Alerta
from tests._informe_ejemplo import informe_ejemplo


def _alerta(tipo="bajada"):
    return Alerta("dia", "x", tipo, 1.0, 2.0, -50.0, False)


def test_mensaje_con_total_y_bajadas():
    informe = informe_ejemplo()
    informe.alertas = {("dia", "a"): [_alerta()], ("dia", "b"): [_alerta(), _alerta("minimo")]}
    titulo, texto = semanal.mensaje_aviso(informe)
    total = informe.cestas.combinada["saludable"].total
    assert "Comparador" in titulo
    assert f"{total:.2f}".replace(".", ",") in texto
    assert "2 bajadas" in texto


def test_mensaje_una_bajada_y_ninguna():
    informe = informe_ejemplo()
    informe.alertas = {("dia", "a"): [_alerta()]}
    assert "1 bajada" in semanal.mensaje_aviso(informe)[1]
    assert "bajadas" not in semanal.mensaje_aviso(informe)[1]
    informe.alertas = {}
    assert "Sin bajadas" in semanal.mensaje_aviso(informe)[1]


def test_rotacion_conserva_los_ultimos_12(tmp_path):
    for dia in range(1, 21):
        (tmp_path / f"semanal_2026-01-{dia:02d}.log").write_text("x")
    (tmp_path / "otro.txt").write_text("x")
    semanal.rotar_logs(tmp_path, 12)
    restantes = sorted(p.name for p in tmp_path.glob("semanal_*.log"))
    assert len(restantes) == 12
    assert restantes[0] == "semanal_2026-01-09.log"
    assert (tmp_path / "otro.txt").exists()


def _principal(codigo, informe=None):
    def principal(argv, al_terminar=None):
        print("linea del proceso")
        if informe is not None and al_terminar:
            al_terminar(informe, Path("salidas/comparador_2026-12-01.html"))
        return codigo
    return principal


def test_propaga_codigo_y_escribe_log(tmp_path, capsys):
    avisos = []
    codigo = semanal.ejecutar_semanal(
        [], notificador=lambda t, x: avisos.append((t, x)), principal=_principal(1, informe_ejemplo()),
        dir_logs=tmp_path, hoy="2026-12-06", abrir_pagina=lambda ruta: None)
    assert codigo == 1
    log = (tmp_path / "semanal_2026-12-06.log").read_text(encoding="utf-8")
    assert "linea del proceso" in log
    assert "linea del proceso" in capsys.readouterr().out
    assert len(avisos) == 1


def test_codigo_cero_y_sin_abrir_por_defecto(tmp_path):
    abiertas = []
    codigo = semanal.ejecutar_semanal(
        [], notificador=lambda t, x: None, principal=_principal(0, informe_ejemplo()),
        dir_logs=tmp_path, hoy="2026-12-06", abrir_pagina=abiertas.append)
    assert codigo == 0 and abiertas == []


def test_abrir_abre_la_pagina(tmp_path):
    abiertas = []
    semanal.ejecutar_semanal(
        ["--abrir"], notificador=lambda t, x: None, principal=_principal(0, informe_ejemplo()),
        dir_logs=tmp_path, hoy="2026-12-06", abrir_pagina=abiertas.append)
    assert len(abiertas) == 1 and abiertas[0].endswith(".html")


def test_fallo_del_aviso_solo_se_registra(tmp_path):
    def roto(titulo, texto):
        raise OSError("sin powershell")
    codigo = semanal.ejecutar_semanal(
        [], notificador=roto, principal=_principal(0, informe_ejemplo()),
        dir_logs=tmp_path, hoy="2026-12-06", abrir_pagina=lambda r: None)
    assert codigo == 0
    assert "sin powershell" in (tmp_path / "semanal_2026-12-06.log").read_text(encoding="utf-8")


def test_sin_informe_no_hay_aviso_y_se_registra_la_excepcion(tmp_path):
    avisos = []
    codigo = semanal.ejecutar_semanal(
        [], notificador=lambda t, x: avisos.append(1), principal=_principal(1),
        dir_logs=tmp_path, hoy="2026-12-06", abrir_pagina=lambda r: None)
    assert codigo == 1 and avisos == []

    def explota(argv, al_terminar=None):
        raise RuntimeError("boom")
    codigo = semanal.ejecutar_semanal(
        [], notificador=lambda t, x: None, principal=explota,
        dir_logs=tmp_path, hoy="2026-12-07", abrir_pagina=lambda r: None)
    assert codigo == 1
    assert "boom" in (tmp_path / "semanal_2026-12-07.log").read_text(encoding="utf-8")


def test_toast_pasa_los_textos_por_entorno_no_por_el_script(monkeypatch):
    llamadas = []
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: llamadas.append((a, k))
                        or subprocess.CompletedProcess(a, 0, "", ""))
    hostil = "'; Remove-Item C:/ -Recurse; '"
    semanal.notificar_windows(hostil, "texto \"raro\" $(x)")
    (args,), kw = llamadas[0]
    assert hostil not in " ".join(args)
    assert "raro" not in " ".join(args)
    assert kw["env"]["COMPARADOR_TOAST_TITULO"] == hostil
    assert kw["env"]["COMPARADOR_TOAST_TEXTO"] == "texto \"raro\" $(x)"
    assert "Windows.UI.Notifications.ToastNotificationManager" in " ".join(args)


def test_aviso_con_codigo_1_no_muestra_total_antiguo():
    titulo, texto = semanal.mensaje_aviso(informe_ejemplo(), codigo=1)
    assert "ninguna tienda" in texto and "€" not in texto


def test_traceback_completo_en_el_log(tmp_path):
    def explota(argv, al_terminar=None):
        raise RuntimeError("boom")
    semanal.ejecutar_semanal([], notificador=lambda t, x: None, principal=explota,
                             dir_logs=tmp_path, hoy="2026-12-07")
    assert "Traceback" in (tmp_path / "semanal_2026-12-07.log").read_text(encoding="utf-8")


def test_fallo_de_rotacion_no_cambia_el_codigo(tmp_path, monkeypatch):
    def rota(*a, **k):
        raise OSError("bloqueado")
    monkeypatch.setattr(semanal, "rotar_logs", rota)
    codigo = semanal.ejecutar_semanal(
        [], notificador=lambda t, x: None, principal=_principal(0, informe_ejemplo()),
        dir_logs=tmp_path, hoy="2026-12-06", abrir_pagina=lambda r: None)
    assert codigo == 0


def test_log_inaccesible_no_cambia_el_codigo(tmp_path):
    fichero = tmp_path / "no_es_carpeta"
    fichero.write_text("x")
    codigo = semanal.ejecutar_semanal(
        [], notificador=lambda t, x: None, principal=_principal(0, informe_ejemplo()),
        dir_logs=fichero / "logs", hoy="2026-12-06", abrir_pagina=lambda r: None)
    assert codigo == 0


def test_mensaje_incluye_la_comparacion_con_la_semana_pasada():
    informe = informe_ejemplo()
    cesta = informe.cestas.combinada["saludable"]
    informe.historial_cestas = {
        "combinada:saludable": [("2026-11-24", round(cesta.total - 3.2, 2),
                                 ",".join(str(o.producto_id) for o in sorted(cesta.lineas, key=lambda o: o.producto_id)), True)]}
    texto = semanal.mensaje_aviso(informe)[1]
    assert "(+3,20 € que la semana pasada)" in texto
    assert texto.index("+3,20") < texto.index("bajada")


def test_mensaje_sin_historial_no_cambia():
    informe = informe_ejemplo()
    assert "que la semana" not in semanal.mensaje_aviso(informe)[1]
    informe.historial_cestas = {"combinada:saludable": [("2026-11-30", 1.0, "1", True)]}  # hace 1 día
    assert "que la semana" not in semanal.mensaje_aviso(informe)[1]


def test_mensaje_con_ejecucion_no_fiable_no_da_cifra():
    informe = informe_ejemplo()
    informe.historial_cestas = {"combinada:saludable": [("2026-11-24", 40.0, "1,2", True)]}
    informe.cestas_fiables = {"combinada:saludable": False}
    texto = semanal.mensaje_aviso(informe)[1]
    assert "(comparación no disponible: hoy faltan tiendas)" in texto
    assert "que la semana" not in texto
