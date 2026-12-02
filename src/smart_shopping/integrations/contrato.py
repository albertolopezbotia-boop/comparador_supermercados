"""Contrato `GroceryProvider`: capacidades, errores, límites, timeout y caché."""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Protocol, runtime_checkable

from smart_shopping.integrations.dto import ProductoObservado


class Capacidad(Enum):
    BUSQUEDA = "busqueda"
    DETALLE = "detalle"
    EAN = "ean"
    PRECIO_POR_ZONA = "precio_por_zona"
    PROMOCIONES = "promociones"
    HISTORICO = "historico"  # reservada: aún sin operación en el contrato


class ErrorProveedor(Exception):
    """Base de los errores de un proveedor."""


class NoDisponible(ErrorProveedor):
    """El proveedor no responde o devuelve un error de servicio."""


class LimiteExcedido(ErrorProveedor):
    """Se alcanzó el límite operativo de consultas (o el del proveedor)."""


class TiempoAgotado(ErrorProveedor):
    """La consulta superó el timeout configurado."""


class NoSoportado(ErrorProveedor):
    """El proveedor no declara la capacidad necesaria."""


class RespuestaInvalida(ErrorProveedor):
    """La respuesta no se puede traducir a DTO válidos."""


@runtime_checkable
class GroceryProvider(Protocol):
    id_proveedor: str
    capacidades: frozenset[Capacidad]

    def buscar_productos(self, consulta: str, *, zona: str, tienda: str | None = None,
                         limite: int) -> list[ProductoObservado]: ...

    def obtener_producto(self, id_externo: str, *, zona: str,
                         tienda: str | None = None) -> ProductoObservado: ...


class ContadorConsultas:
    """Límite operativo: `reservar` lanza LimiteExcedido si el total superaría el límite."""

    def __init__(self, limite: int | None, unidad: str = "peticiones"):
        if limite is not None and limite < 0:
            raise ValueError("el límite no puede ser negativo")
        self.limite = limite
        self.unidad = unidad
        self.consumido = 0

    @property
    def restante(self) -> int | None:
        return None if self.limite is None else self.limite - self.consumido

    def reservar(self, coste: int = 1) -> None:
        if coste < 1:
            raise ValueError("el coste debe ser >= 1")
        if self.limite is not None and self.consumido + coste > self.limite:
            raise LimiteExcedido(
                f"límite operativo de {self.limite} {self.unidad} alcanzado "
                f"({self.consumido} consumidas)")
        self.consumido += coste


@dataclass
class PoliticaConsulta:
    timeout_s: float = 10.0
    contador: ContadorConsultas = field(default_factory=lambda: ContadorConsultas(None))

    def __post_init__(self):
        if self.timeout_s <= 0:
            raise ValueError("el timeout debe ser positivo")

    def reservar(self, coste: int = 1) -> None:
        self.contador.reservar(coste)


def clave_cache(id_proveedor: str, consulta: str, zona: str | None,
                tienda: str | None) -> tuple:
    return (id_proveedor, " ".join(consulta.lower().split()), zona, tienda)


class CacheProveedor:
    """Caché opcional con frescura por TTL. Los errores no se guardan."""

    def __init__(self, ttl: timedelta,
                 reloj: Callable[[], datetime] = lambda: datetime.now(timezone.utc)):
        if ttl <= timedelta(0):
            raise ValueError("el TTL debe ser positivo")
        self.ttl = ttl
        self._reloj = reloj
        self._datos: dict[tuple, tuple[datetime, object]] = {}

    def obtener_o_consultar(self, clave: tuple, consulta: Callable[[], object]):
        ahora = self._reloj()
        if (hit := self._datos.get(clave)) and ahora - hit[0] <= self.ttl:
            return hit[1]
        valor = consulta()
        self._datos[clave] = (self._reloj(), valor)
        return valor
