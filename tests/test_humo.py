from comparador.rutas import dir_datos


def test_dir_datos_fuera_de_onedrive():
    ruta = dir_datos()
    assert ruta.exists()
    assert "onedrive" not in str(ruta).lower()
