"""Reexportación: el modelo vive ahora en `smart_shopping.domain.modelo`."""

from smart_shopping.domain.modelo import Articulo, Cantidad, Ficha, ProductoLista, Unidad

__all__ = ["Articulo", "Cantidad", "Ficha", "ProductoLista", "Unidad"]
