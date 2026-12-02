"""Reexportación: la lógica de formatos vive ahora en `nucleo.formatos`."""

from nucleo.formatos import (
    interpretar_contenido,
    interpretar_formato,
    interpretar_precio,
    precio_base,
)

__all__ = ["interpretar_contenido", "interpretar_formato", "interpretar_precio", "precio_base"]
