r"""PoC del Hito 0 para ReefAPI y Superfudis (código de PoC, no de producción).

Uso (ver docs/poc/guia_ejecucion.md):
    .venv\Scripts\python scripts\poc_proveedores.py --proveedor reefapi            # en seco
    .venv\Scripts\python scripts\poc_proveedores.py --proveedor reefapi --ejecutar
"""

import sys

from smart_shopping.integrations.poc.cli import principal

if __name__ == "__main__":
    sys.exit(principal())
