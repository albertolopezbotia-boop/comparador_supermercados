"""Reexportación: la lógica de formatos vive ahora en `smart_shopping.domain.formatos`."""

from smart_shopping.domain.formatos import (
    interpretar_contenido,
    interpretar_formato,
    interpretar_precio,
    precio_base,
)

__all__ = ["interpretar_contenido", "interpretar_formato", "interpretar_precio", "precio_base"]
