"""Contador persistente de consumo por proveedor (PoC, no producción).

Fichero JSON local FUERA del repo con solo cifras. Si el fichero existe y está corrupto
se considera agotado (parar hasta que Alberto lo restablezca a mano); si no existe, se
parte de 0. La reserva se escribe de forma atómica ANTES de enviar la petición.
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from smart_shopping.integrations.contrato import ContadorConsultas, LimiteExcedido


class ContadorPersistente(ContadorConsultas):
    def __init__(self, ruta: Path, limite: int, unidad: str,
                 sublimites: dict[str, int] | None = None):
        super().__init__(limite, unidad)
        self.ruta = Path(ruta)
        self.sublimites = dict(sublimites or {})
        self._leer()

    def _leer(self) -> dict:
        if not self.ruta.exists():
            datos = {"consumido": 0, "por_grupo": {}}
        else:
            try:
                datos = json.loads(self.ruta.read_text(encoding="utf-8"))
                if not (isinstance(datos["consumido"], int) and datos["consumido"] >= 0
                        and isinstance(datos["por_grupo"], dict)):
                    raise ValueError
            except (ValueError, KeyError, OSError):
                raise LimiteExcedido(
                    f"contador corrupto: {self.ruta}; restablézcalo a mano para continuar"
                ) from None
        self.consumido = datos["consumido"]
        return datos

    def _escribir(self, datos: dict) -> None:
        datos = {"unidad": self.unidad, "limite_operativo": self.limite,
                 "consumido": datos["consumido"], "por_grupo": datos["por_grupo"],
                 "actualizado": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.ruta.with_suffix(".tmp")
        tmp.write_text(json.dumps(datos, indent=2), encoding="utf-8")
        os.replace(tmp, self.ruta)
        self.consumido = datos["consumido"]

    def reservar(self, coste: int = 1, grupo: str | None = None) -> None:
        if coste < 1:
            raise ValueError("el coste debe ser >= 1")
        datos = self._leer()
        if datos["consumido"] + coste > self.limite:
            raise LimiteExcedido(
                f"límite operativo de {self.limite} {self.unidad} alcanzado "
                f"({datos['consumido']} consumidas)")
        if grupo is not None and grupo in self.sublimites:
            usado = datos["por_grupo"].get(grupo, 0)
            if usado + coste > self.sublimites[grupo]:
                raise LimiteExcedido(
                    f"sublímite de {self.sublimites[grupo]} {self.unidad} para {grupo} "
                    f"alcanzado ({usado} consumidas)")
        datos["consumido"] += coste
        if grupo is not None:
            datos["por_grupo"][grupo] = datos["por_grupo"].get(grupo, 0) + coste
        self._escribir(datos)

    def corregir(self, reservado: int, real: int, grupo: str | None = None) -> None:
        """Cuadra el gasto con el coste real informado. Solo lo sube (criterio conservador)."""
        if real <= reservado:
            return
        datos = self._leer()
        extra = real - reservado
        datos["consumido"] += extra
        if grupo is not None:
            datos["por_grupo"][grupo] = datos["por_grupo"].get(grupo, 0) + extra
        self._escribir(datos)
