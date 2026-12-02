"""Reexportación: el modelo vive ahora en `nucleo.modelo`."""

from nucleo.modelo import Articulo, Cantidad, Ficha, ProductoLista, Unidad

__all__ = ["Articulo", "Cantidad", "Ficha", "ProductoLista", "Unidad"]
